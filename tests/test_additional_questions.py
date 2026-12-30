import asyncio
import importlib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import Error as PlaywrightError, async_playwright

from app.agent.node.handle_additional_questions_node import handle_additional_questions_node
from app.agent.node.inspect_additional_questions_node import inspect_additional_questions_node
from app.utils.additional_questions import question_is_answered


def answer(*ids, text=""):
    return {"text": text, "selected_option_ids": list(ids)}


class AdditionalQuestionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch()
        self.page = await self.browser.new_page()
        self.page_patch = patch("app.config.session_manager.browser_manager.get_page", return_value=self.page)
        self.page_patch.start()

    async def asyncTearDown(self):
        self.page_patch.stop()
        await self.browser.close()
        await self.playwright.stop()

    async def inspect(self, html):
        await self.page.set_content(f"<div><p>Additional Questions</p>{html}</div>")
        return (await inspect_additional_questions_node({}))["additional_questions"]

    async def handle(self, questions, answers):
        return await handle_additional_questions_node({"additional_questions": questions, "generated_answers": answers})

    async def test_sample_with_stale_ids_and_remounts_during_selection(self):
        sample = Path(__file__).with_name("fixtures").joinpath("additional_question_section.html").read_text(encoding="utf-8")
        # Reproduce the reported old radio ID before React replaces it.
        sample = sample.replace("_r_9d_", "_r_8n_")
        await self.page.set_content('<input id="outside" type="checkbox">' + sample)
        await self.page.locator("select").evaluate_all("els => els.forEach(el => el.selectedIndex = 0)")
        questions = (await inspect_additional_questions_node({}))["additional_questions"]
        self.assertEqual(len(questions), 9)
        self.assertEqual([c["label"] for c in questions[2]["controls"]], ["Yes", "No"])
        answers = []
        for question in questions:
            control = question["controls"][0]
            if question_is_answered(question):
                answers.append(None)
            elif control["tag"] == "select":
                answers.append(answer(control["options"][2]["id"]))
            else:
                answers.append(answer(control["id"]))
        await self.page.evaluate("""() => {
            let revision = 0;
            const remount = () => {
                revision++;
                document.querySelectorAll('div input, div select').forEach(el => {
                    const oldId = el.id;
                    const replacement = el.cloneNode(true);
                    replacement.id = oldId + '-' + revision;
                    replacement.value = el.value;
                    if (el.type === 'radio') replacement.checked = el.checked;
                    el.replaceWith(replacement);
                    document.querySelectorAll('label').forEach(label => {
                        if (label.htmlFor === oldId) label.htmlFor = replacement.id;
                    });
                });
            };
            remount();
            document.addEventListener('change', remount);
        }""")
        result = await asyncio.wait_for(self.handle(questions, answers), timeout=10)
        self.assertEqual(result["action_status"], "questions_handled")
        self.assertFalse(await self.page.locator("#outside").is_checked())
        self.assertEqual(await self.page.locator('input[type="radio"]:checked').count(), 3)
        self.assertEqual(await self.page.locator('input[type="text"]').input_value(), "LinkedIn profile not provided")
        selects = self.page.locator("select")
        for index, question in enumerate(q for q in questions if q["controls"][0]["tag"] == "select"):
            self.assertEqual(await selects.nth(index).input_value(), question["controls"][0]["options"][2]["value"])
        # Reusing the old snapshot preserves the answers already filled.
        await self.handle(questions, answers)

    async def test_hidden_radios_use_visible_empty_labels(self):
        questions = await self.inspect('''
            <fieldset><legend>Relocate?*</legend>
              <div><input style="display:none" id="yes" name="relocate" type="radio"><label style="display:block;width:20px;height:20px" for="yes"></label><p>Yes</p></div>
              <div><input style="display:none" id="no" name="relocate" type="radio"><label style="display:block;width:20px;height:20px" for="no"></label><p>No</p></div>
            </fieldset>''')
        await self.handle(questions, [answer("no")])
        self.assertTrue(await self.page.locator("#no").is_checked())

    async def test_required_and_optional_standalone_checkboxes(self):
        questions = await self.inspect('''
            <label><input id="terms" type="checkbox" required>Accept terms</label>
            <label><input id="news" type="checkbox">Subscribe</label>''')
        await self.handle(questions, [answer("terms"), answer()])
        self.assertTrue(await self.page.locator("#terms").is_checked())
        self.assertFalse(await self.page.locator("#news").is_checked())

    async def test_partial_checkbox_group_applies_complete_selection(self):
        questions = await self.inspect('''
            <fieldset><legend>Certifications*</legend>
              <label><input id="a" type="checkbox" checked>Optional</label>
              <label><input id="b" type="checkbox" required>Required</label>
              <label><input id="c" type="checkbox" disabled>Unavailable</label>
            </fieldset>''')
        self.assertFalse(question_is_answered(questions[0]))
        await self.handle(questions, [answer("b")])
        self.assertFalse(await self.page.locator("#a").is_checked())
        self.assertTrue(await self.page.locator("#b").is_checked())
        self.assertFalse(await self.page.locator("#c").is_checked())

    async def test_dropdown_placeholders_and_changed_option_indices(self):
        questions = await self.inspect('''
            <label for="city">City</label><select id="city" required>
              <option value="placeholder" selected>Select an option</option>
              <option value="b">Bangalore</option><option value="p">Pune</option>
              <optgroup label="Unavailable" disabled><option value="x">Other</option></optgroup>
            </select>''')
        self.assertFalse(question_is_answered(questions[0]))
        self.assertTrue(questions[0]["controls"][0]["options"][3]["disabled"])
        await self.page.locator("#city").evaluate("el => el.prepend(el.options[2])")
        await self.handle(questions, [answer("city:2")])
        self.assertEqual(await self.page.locator("#city").input_value(), "p")

    async def test_multiple_select_and_optional_empty_selection(self):
        questions = await self.inspect('''
            <label for="skills">Skills</label><select id="skills" multiple required>
              <option value="py">Python</option><option value="js">JavaScript</option>
            </select>
            <label for="optional">Other skills</label><select id="optional" multiple>
              <option value="go">Go</option>
            </select>''')
        await self.handle(questions, [answer("skills:0", "skills:1"), answer()])
        self.assertEqual(await self.page.locator("#skills option:checked").count(), 2)
        self.assertEqual(await self.page.locator("#optional option:checked").count(), 0)

    async def test_text_input_types_and_shared_fieldset(self):
        values = {
            "text": "Alex", "search": "Python", "email": "alex@example.com", "tel": "+12025550100",
            "number": "3", "url": "https://example.com", "password": "example",
            "date": "2026-12-20", "datetime-local": "2026-12-20T09:30", "time": "09:30",
            "month": "2026-12", "week": "2026-W51", "textarea": "First line\nSecond line",
        }
        fields = []
        for kind in values:
            control = f'<textarea id="{kind}" required></textarea>' if kind == "textarea" else f'<input id="{kind}" type="{kind}" required>'
            fields.append(f'<label for="{kind}">{kind}</label>{control}')
        questions = await self.inspect("<fieldset><legend>Details</legend>" + "".join(fields) + "</fieldset>")
        self.assertEqual(len(questions), len(values))
        await self.handle(questions, [answer(text=values[q["question"]]) for q in questions])
        for kind, value in values.items():
            self.assertEqual(await self.page.locator(f"#{kind}").input_value(), value)

    async def test_idless_controls_and_radios_without_fieldset(self):
        questions = await self.inspect('''
            <label>Name<input required></label>
            <label>Skills<select multiple required><option value="py">Python</option></select></label>
            <label>Accept terms<input type="checkbox" required></label>
            <input type="radio" name="remote" id="remote-y" aria-label="Remote?" value="Yes"><label for="remote-y">Yes</label>
            <input type="radio" name="remote" id="remote-n" aria-label="Remote?" value="No"><label for="remote-n">No</label>''')
        self.assertEqual(len(questions), 4)
        await self.handle(questions, [answer(text="Alex"), answer(questions[1]["controls"][0]["options"][0]["id"]),
                                     answer(questions[2]["controls"][0]["id"]), answer("remote-y")])
        self.assertTrue(await self.page.locator('input[type="checkbox"]').is_checked())
        self.assertTrue(await self.page.locator("#remote-y").is_checked())

    async def test_scope_and_prefilled_disabled_readonly_controls(self):
        await self.page.set_content('''
            <input id="name" value="outside">
            <div hidden><p>Additional Questions</p><input aria-label="Hidden" required></div>
            <div role="dialog"><div><p>Additional Questions</p>
              <label for="name">Name</label><input id="name" value="Existing" required>
              <label for="read">Read only</label><input id="read" readonly>
              <fieldset disabled><legend>Disabled</legend><input id="disabled" aria-label="Disabled input" required></fieldset>
              <fieldset hidden><legend>Invisible choices</legend><label><input id="hidden-choice" type="radio">Yes</label></fieldset>
              <input type="hidden"><input type="submit" value="Continue"><button>Next</button>
            </div></div>''')
        questions = (await inspect_additional_questions_node({}))["additional_questions"]
        self.assertEqual(len(questions), 3)
        await self.handle(questions, [None] * 3)
        self.assertEqual(await self.page.locator('[role="dialog"] #name').input_value(), "Existing")
        self.assertEqual(await self.page.locator("body > #name").input_value(), "outside")

    async def test_duplicate_question_text_uses_component_key(self):
        questions = await self.inspect('''
            <div componentkey="easyApplyFieldFocus_one"><input id="one" aria-label="Experience" required></div>
            <div componentkey="easyApplyFieldFocus_two"><input id="two" aria-label="Experience" required></div>''')
        await self.handle(questions, [answer(text="3"), answer(text="4")])
        self.assertEqual(await self.page.locator("#one").input_value(), "3")
        self.assertEqual(await self.page.locator("#two").input_value(), "4")

    async def test_removed_duplicate_question_does_not_target_the_other_question(self):
        questions = await self.inspect('''
            <div componentkey="easyApplyFieldFocus_one"><input id="one" aria-label="Experience" required></div>
            <div componentkey="easyApplyFieldFocus_two"><input id="two" aria-label="Experience" required></div>''')
        await self.page.locator("#one").evaluate("el => el.parentElement.remove()")
        with self.assertRaisesRegex(RuntimeError, "Question changed"):
            await self.handle(questions, [answer(text="3"), answer(text="4")])
        self.assertEqual(await self.page.locator("#two").input_value(), "")

    async def test_invalid_answers_are_rejected(self):
        cases = [
            ('<label><input id="r" type="radio" name="r" required>Yes</label>', answer(), "Invalid selection"),
            ('<fieldset><legend>Choose*</legend><label><input id="r" type="radio" name="r">Yes</label><label><input id="s" type="radio" name="r">No</label></fieldset>', answer("r", "s"), "Invalid selection"),
            ('<fieldset><legend>Choose*</legend><label><input id="a" type="checkbox">A</label><label><input id="b" type="checkbox" disabled>B</label></fieldset>', answer("b"), "Invalid selection"),
            ('<label><input id="c" type="checkbox" required>Terms</label>', answer(), "Invalid selection"),
            ('<label>Name<input required></label>', answer(text=""), "Invalid text"),
            ('<label>Experience<input type="number" min="2" max="5" required></label>', answer(text="1"), "constraints"),
            ('<label>Email<input type="email" required></label>', answer(text="invalid"), "constraints"),
            ('<label>Upload<input type="file" required></label>', answer(text="resume.pdf"), "Unsupported question input type"),
            ('<label>City<select id="city" required><option value="" selected>Choose</option><option value="p">Pune</option></select></label>', answer("missing"), "Invalid dropdown"),
            ('<label><input id="c" type="checkbox">News</label>', answer("c", "c"), "Invalid option IDs"),
        ]
        for html, response, message in cases:
            with self.subTest(message=message, html=html):
                questions = await self.inspect(html)
                with self.assertRaisesRegex(RuntimeError, message):
                    await self.handle(questions, [response])

    async def test_changed_or_missing_questions_fail_without_waiting_for_old_id(self):
        questions = await self.inspect('<label for="old">Experience</label><input id="old" required>')
        await self.page.locator("#old").evaluate("el => el.setAttribute('aria-label', 'Different question')")
        with self.assertRaisesRegex(RuntimeError, "Question changed"):
            await asyncio.wait_for(self.handle(questions, [answer(text="3")]), timeout=2)

    async def test_custom_widgets_are_reported_instead_of_silently_ignored(self):
        with self.assertRaisesRegex(PlaywrightError, "Unsupported custom question control: City"):
            await self.inspect('''<label>Name<input required></label>
                <button role="combobox" aria-label="City">Select a city</button>''')

    async def test_previously_answered_question_becoming_empty_requires_reinspection(self):
        questions = await self.inspect('<label>Name<input id="name" value="Existing" required></label>')
        await self.page.locator("#name").fill("")
        with self.assertRaisesRegex(RuntimeError, "Previously filled question is now empty"):
            await self.handle(questions, [None])

    async def test_new_required_question_is_not_silently_skipped(self):
        questions = await self.inspect('<label>Name<input required></label>')
        await self.page.locator("input").evaluate("el => el.addEventListener('input', () => el.parentElement.insertAdjacentHTML('afterend', '<label>New question<input required></label>'), {once:true})")
        with self.assertRaisesRegex(RuntimeError, "Required question still needs an answer"):
            await self.handle(questions, [answer(text="Alex")])

    async def test_generator_handles_partial_choices_and_nonempty_placeholders(self):
        # No real API client or credentials are needed for these browser tests.
        with patch.dict("sys.modules", {"app.agent.llm": SimpleNamespace(llm=None)}):
            generator = importlib.import_module("app.agent.node.generate_question_answers_node")
        questions = await self.inspect('''
            <label>Name<input value="Existing" required></label>
            <label>City<select id="city"><option value="placeholder" selected>Select an option</option><option value="p">Pune</option></select></label>
            <fieldset><legend>Checks*</legend><label><input id="a" type="checkbox" checked>Optional</label><label><input id="b" type="checkbox" required>Required</label></fieldset>
            <label><input type="checkbox" id="news">News</label>''')
        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[generator.QuestionAnswer(selected_option_ids=["city:1"]),
                                               generator.QuestionAnswer(selected_option_ids=["b"]), generator.QuestionAnswer()])
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model
        with patch.object(generator, "llm", fake_llm):
            result = await generator.generate_question_answers_node({"additional_questions": questions, "answer_system_prompt": "Answer using the resume."})
        self.assertEqual(model.ainvoke.await_count, 3)
        self.assertIsNone(result["generated_answers"][0])
        await self.handle(questions, result["generated_answers"])

    async def test_data_html_infers_expected_types_and_flags_invalid_unknown_values(self):
        html_path = Path(__file__).resolve().parent.parent / "data" / "additional_question_section.html"
        questions = await self.inspect(html_path.read_text(encoding="utf-8"))
        self.assertEqual(len(questions), 4)
        self.assertEqual(
            [q["controls"][0]["expected_type"] for q in questions],
            ["integer", "number", "number", "integer"],
        )
        self.assertEqual([q["controls"][0]["valid"] for q in questions], [True, False, False, True])
        self.assertEqual([question_is_answered(q) for q in questions], [True, False, False, True])
        self.assertEqual(questions[0]["controls"][0]["constraints"].get("maxlength"), "20")

    async def test_numeric_and_integer_validation_rejects_unknown_and_wrong_formats(self):
        questions = await self.inspect('''
            <label for="exp">How many years of Engineering experience do you currently have?*</label>
            <input id="exp" type="text" required>
            <label for="ctc">What is your current CTC (in LPA)? Enter numbers only, e.g. 6.5*</label>
            <input id="ctc" type="text" required>
            <label for="notice">What is your notice period (in days)? Enter 0 if you can join immediately*</label>
            <input id="notice" type="text" required>
            <label for="why">Why do you want to work here?*</label>
            <input id="why" type="text" required>''')
        self.assertEqual(
            [q["controls"][0]["expected_type"] for q in questions],
            ["integer", "number", "integer", "text"],
        )
        with self.assertRaisesRegex(RuntimeError, "Invalid integer answer"):
            await self.handle([questions[0]], [answer(text="2.5")])
        with self.assertRaisesRegex(RuntimeError, "Invalid integer answer"):
            await self.handle([questions[0]], [answer(text="2 years")])
        with self.assertRaisesRegex(RuntimeError, "Invalid number answer"):
            await self.handle([questions[1]], [answer(text="unknown")])
        with self.assertRaisesRegex(RuntimeError, "Invalid number answer"):
            await self.handle([questions[1]], [answer(text="6.5 LPA")])
        with self.assertRaisesRegex(RuntimeError, "Invalid text answer"):
            await self.handle([questions[3]], [answer(text="unknown")])
        await self.handle(questions, [answer(text="2"), answer(text="6.5"), answer(text="30"), answer(text="Great engineering team")])
        self.assertEqual(await self.page.locator("#exp").input_value(), "2")
        self.assertEqual(await self.page.locator("#ctc").input_value(), "6.5")
        self.assertEqual(await self.page.locator("#notice").input_value(), "30")

    async def test_generator_retries_and_rejects_placeholder_or_non_integer_answers(self):
        with patch.dict("sys.modules", {"app.agent.llm": SimpleNamespace(llm=None)}):
            generator = importlib.import_module("app.agent.node.generate_question_answers_node")
        questions = await self.inspect('''
            <label for="exp">How many years of Engineering experience do you currently have?*</label>
            <input id="exp" type="text" required>
            <label for="ctc">What is your current CTC (in LPA)? Enter numbers only, e.g. 6.5*</label>
            <input id="ctc" type="text" required>''')
        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="2.5"),
            generator.QuestionAnswer(text="2"),
            generator.QuestionAnswer(text="unknown"),
            generator.QuestionAnswer(text="6.5"),
        ])
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model
        with patch.object(generator, "llm", fake_llm):
            result = await generator.generate_question_answers_node({
                "additional_questions": questions,
                "answer_system_prompt": Path(__file__).resolve().parent.parent.joinpath("data", "system_prompt.md").read_text(encoding="utf-8"),
            })
        self.assertEqual(model.ainvoke.await_count, 4)
        self.assertEqual([a["text"] for a in result["generated_answers"]], ["2", "6.5"])
        await self.handle(questions, result["generated_answers"])
        self.assertEqual(await self.page.locator("#exp").input_value(), "2")
        self.assertEqual(await self.page.locator("#ctc").input_value(), "6.5")

        bad_model = Mock()
        bad_model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="unknown"),
            generator.QuestionAnswer(text="unknown"),
        ])
        fake_llm.with_structured_output.return_value = bad_model
        with patch.object(generator, "llm", fake_llm):
            with self.assertRaisesRegex(RuntimeError, "invalid answer"):
                await generator.generate_question_answers_node({
                    "additional_questions": [questions[0]],
                    "answer_system_prompt": "Answer.",
                })

    async def test_consent_checkbox_with_empty_label_and_text_click_skips_llm(self):
        with patch.dict("sys.modules", {"app.agent.llm": SimpleNamespace(llm=None)}):
            generator = importlib.import_module("app.agent.node.generate_question_answers_node")
        await self.page.set_content('''
            <div role="dialog">
              <p>Additional Questions</p>
              <p>Here you can find details of our privacy notice.</p>
              <div>
                <p>I allow PhonePe to collect, use, store, and process my information.</p>
                <p>*</p>
                <div id="consent-row">
                  <input id="consent-cb" type="checkbox">
                  <label for="consent-cb"></label>
                  <p id="consent-text">I consent</p>
                </div>
              </div>
              <footer><button type="button">Review</button></footer>
            </div>
            <script>
              document.getElementById('consent-text').addEventListener('click', () => {
                document.getElementById('consent-cb').checked = true;
              });
            </script>
        ''')
        questions = (await inspect_additional_questions_node({}))["additional_questions"]
        self.assertEqual(len(questions), 1)
        self.assertTrue(questions[0]["is_consent"])
        self.assertTrue(questions[0]["required"])
        self.assertEqual(questions[0]["controls"][0]["label"], "I consent")

        with patch.object(generator, "llm", None):
            generated = await generator.generate_question_answers_node({
                "additional_questions": questions,
                "answer_system_prompt": "Answer.",
            })
        self.assertEqual(generated["generated_answers"], [{"text": "", "selected_option_ids": ["consent-cb"]}])

        await self.handle(questions, generated["generated_answers"])
        self.assertTrue(await self.page.locator("#consent-cb").is_checked())

    async def test_consent_custom_role_checkbox_is_checked_via_text_click(self):
        with patch.dict("sys.modules", {"app.agent.llm": SimpleNamespace(llm=None)}):
            generator = importlib.import_module("app.agent.node.generate_question_answers_node")
        await self.page.set_content('''
            <div role="dialog">
              <p>Additional Questions</p>
              <p>Here you can find details of our privacy notice.</p>
              <div>
                <div id="consent-role" role="checkbox" aria-checked="false" tabindex="0"></div>
                <span id="consent-text">I consent</span>
              </div>
              <footer><button type="button">Review</button></footer>
            </div>
            <script>
              const toggle = () => {
                const box = document.getElementById('consent-role');
                box.setAttribute('aria-checked', box.getAttribute('aria-checked') === 'true' ? 'false' : 'true');
              };
              document.getElementById('consent-text').addEventListener('click', toggle);
              document.getElementById('consent-role').addEventListener('click', toggle);
            </script>
        ''')
        questions = (await inspect_additional_questions_node({}))["additional_questions"]
        self.assertEqual(len(questions), 1)
        self.assertTrue(questions[0]["is_consent"])
        with patch.object(generator, "llm", None):
            generated = await generator.generate_question_answers_node({
                "additional_questions": questions,
                "answer_system_prompt": "Answer.",
            })
        await self.handle(questions, generated["generated_answers"])
        self.assertEqual(await self.page.locator("#consent-role").get_attribute("aria-checked"), "true")

    async def test_generator_uses_json_schema_without_tool_choice_and_falls_back(self):
        with patch.dict("sys.modules", {"app.agent.llm": SimpleNamespace(llm=None)}):
            generator = importlib.import_module("app.agent.node.generate_question_answers_node")
        from langchain_groq import ChatGroq

        groq_llm = ChatGroq(model="openai/gpt-oss-120b", groq_api_key="test")
        structured = generator._build_structured_model(groq_llm)
        bound_kwargs = structured.first.kwargs
        self.assertEqual(bound_kwargs["response_format"]["type"], "json_schema")
        self.assertNotIn("tool_choice", bound_kwargs)
        self.assertNotIn("tools", bound_kwargs)

        questions = await self.inspect('<label for="ctc">Expected CTC</label><input id="ctc" type="text" required>')
        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="18 LPA"),
            generator.QuestionAnswer(text="18"),
        ])
        fake_llm = Mock()
        fake_llm.with_structured_output.side_effect = [TypeError("unsupported method"), model]
        with patch.object(generator, "llm", fake_llm):
            result = await generator.generate_question_answers_node({
                "additional_questions": questions,
                "answer_system_prompt": "Answer.",
            })
        self.assertEqual(fake_llm.with_structured_output.call_count, 2)
        self.assertEqual(result["generated_answers"][0]["text"], "18")

    async def test_abbreviated_it_exp_and_ectc_infer_numeric_types_and_reject_units(self):
        await self.page.set_content('''
            <div role="dialog">
              <p>Additional Questions</p>
              <div>
                <p>What's your total IT Exp*</p>
                <input required id="_r_2i_" aria-label="What's your total IT Exp" type="text" value="">
              </div>
              <div>
                <p>What's your CTC*</p>
                <input required id="_r_2j_" aria-label="What's your CTC" type="text" value="">
              </div>
              <div>
                <p>What's your ECTC*</p>
                <input required id="_r_2k_" aria-label="What's your ECTC" type="text" value="">
              </div>
            </div>
        ''')
        questions = (await inspect_additional_questions_node({}))["additional_questions"]
        self.assertEqual(
            [q["controls"][0]["expected_type"] for q in questions],
            ["integer", "number", "number"],
        )
        with self.assertRaisesRegex(RuntimeError, "Invalid integer answer"):
            await self.handle([questions[0]], [answer(text="3.8 years")])
        with self.assertRaisesRegex(RuntimeError, "Invalid number answer"):
            await self.handle([questions[2]], [answer(text="15 LPA")])
        await self.handle(questions, [answer(text="4"), answer(text="10"), answer(text="15")])
        self.assertEqual(await self.page.locator("#_r_2i_").input_value(), "4")
        self.assertEqual(await self.page.locator("#_r_2j_").input_value(), "10")
        self.assertEqual(await self.page.locator("#_r_2k_").input_value(), "15")


if __name__ == "__main__":
    unittest.main()
