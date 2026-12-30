import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import async_playwright


def _import_graph_with_stub_llm():
    if "app.agent.graph" in sys.modules:
        return sys.modules["app.agent.graph"]
    had_llm = "app.agent.llm" in sys.modules
    prev_llm = sys.modules.get("app.agent.llm")
    stub_llm = types.ModuleType("app.agent.llm")
    stub_llm.llm = None
    sys.modules["app.agent.llm"] = stub_llm
    try:
        return importlib.import_module("app.agent.graph")
    finally:
        if had_llm:
            sys.modules["app.agent.llm"] = prev_llm
        else:
            sys.modules.pop("app.agent.llm", None)


class WorkExperienceFlowTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_work_experience_advances_directly_when_no_delete_experience_appears(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div class="exp-card">Senior Engineer at Acme</div>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
            <script>
              document.getElementById('next-btn').addEventListener('click', () => {
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
        }

        visited_nodes = []
        latest_values = {}
        async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
            for node_name, update in chunk.items():
                visited_nodes.append(node_name)
                if isinstance(update, dict):
                    latest_values.update(update)
            if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertFalse(latest_values["work_experience_attempted"])

    async def test_work_experience_deletes_stuck_entry_and_confirms_remove_then_advances(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div id="exp-1">
                  <span>Software Engineer</span>
                  <div id="exp-1-details" style="display:none">
                    <span>This field is required</span>
                    <button type="button" id="delete-exp-1">Delete experience</button>
                  </div>
                </div>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
            <script>
              let deleted = false;
              document.getElementById('next-btn').addEventListener('click', () => {
                if (!deleted) {
                  document.getElementById('exp-1-details').style.display = 'block';
                  return;
                }
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
              document.getElementById('delete-exp-1').addEventListener('click', () => {
                const modal = document.createElement('div');
                modal.setAttribute('role', 'dialog');
                modal.id = 'confirm-remove-modal';
                modal.innerHTML = '<h4>Remove from your application?</h4><button type="button" id="confirm-remove">Remove</button><button type="button">Cancel</button>';
                document.body.appendChild(modal);
                document.getElementById('confirm-remove').addEventListener('click', () => {
                  deleted = true;
                  document.getElementById('exp-1').remove();
                  modal.remove();
                });
              });
            </script>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
        }

        visited_nodes = []
        node_outputs = []
        latest_values = {}
        async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
            for node_name, update in chunk.items():
                visited_nodes.append(node_name)
                node_outputs.append((node_name, update))
                if isinstance(update, dict):
                    latest_values.update(update)
            if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        work_exp_statuses = [
            update["action_status"]
            for name, update in node_outputs
            if name == "handle_work_experience_node"
        ]
        self.assertEqual(work_exp_statuses, ["work_experience_verified", "work_experience_deleted"])
        self.assertEqual(await self.page.locator("#exp-1").count(), 0)
        self.assertEqual(await self.page.locator("#confirm-remove-modal").count(), 0)
        self.assertFalse(latest_values["work_experience_attempted"])

    async def test_work_experience_stuck_without_delete_button_pauses_for_human_input(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
        }

        visited_nodes = []
        with patch("builtins.input", return_value="q"):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name in chunk:
                    visited_nodes.append(node_name)

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "wait_for_human_input_node",
            ],
        )

    async def test_work_experience_questions_are_inspected_answered_and_filled(self):
        graph_module = _import_graph_with_stub_llm()
        generator = sys.modules["app.agent.node.generate_question_answers_node"]
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <div class="dpfkfm"><p>Work experience</p><div>
                  <div><p>Please enter your notice period in days*</p>
                    <input required="" id="_r_30_" aria-label="Please enter your notice period in days" type="text" value="">
                  </div>
                  <div><p>Current yearly salary (CTC) in INR, as a full amount. Example: 200000*</p>
                    <input required="" id="_r_31_" aria-label="Current yearly salary (CTC) in INR, as a full amount. Example: 200000" type="text" value="">
                  </div>
                  <div><p>Expected yearly salary (CTC) in INR, as a full amount. Example: 350000*</p>
                    <input required="" id="_r_32_" aria-label="Expected yearly salary (CTC) in INR, as a full amount. Example: 350000" type="text" value="">
                  </div>
                  <div><label for="_r_33_">Please select your total years of professional experience:*</label>
                    <select id="_r_33_" required=""><option value="" disabled="" selected="">Select an option</option><option value="4">4 years</option></select>
                  </div>
                  <div><label for="_r_35_">Please select your total additional months of experience:*</label>
                    <select id="_r_35_" required=""><option value="" disabled="" selected="">Select an option</option><option value="6">6 months</option></select>
                  </div>
                  <div>
                    <p>Select Your Preferred Work Location*</p>
                    <fieldset role="radiogroup">
                      <div><div><input id="_r_39_" aria-label="Select Your Preferred Work Location" type="radio" name="radio-group-_r_37_"><label for="_r_39_"></label></div><div><p>Bengaluru, Karnataka, India</p></div></div>
                      <div><div><input id="_r_3b_" aria-label="Select Your Preferred Work Location" type="radio" name="radio-group-_r_37_"><label for="_r_3b_"></label></div><div><p>Chennai, Tamil Nadu, India</p></div></div>
                    </fieldset>
                  </div>
                  <div><p>Please enter your LinkedIn profile URL*</p>
                    <input required="" id="_r_3e_" aria-label="Please enter your LinkedIn profile URL" type="text" value="">
                  </div>
                  <div><p>Please enter your online portfolio URL</p>
                    <input id="_r_3f_" aria-label="Please enter your online portfolio URL" type="text" value="">
                  </div>
                </div></div>
              </div>
              <footer><button type="button" id="next-btn">Next</button></footer>
            </div>
            <script>
              document.getElementById('next-btn').addEventListener('click', () => {
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="30"),
            generator.QuestionAnswer(text="1100000"),
            generator.QuestionAnswer(text="1600000"),
            generator.QuestionAnswer(selected_option_ids=["_r_33_:1"]),
            generator.QuestionAnswer(selected_option_ids=["_r_35_:1"]),
            generator.QuestionAnswer(selected_option_ids=["_r_39_"]),
            generator.QuestionAnswer(text="https://www.linkedin.com/in/candidate"),
            generator.QuestionAnswer(text=""),
        ])
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
            "answer_system_prompt": "Answer.",
            "resume_context": "Resume.",
            "application_answers": {},
        }

        visited_nodes = []
        latest_values = {}
        with patch.object(generator, "llm", fake_llm):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    visited_nodes.append(node_name)
                    if isinstance(update, dict):
                        latest_values.update(update)
                if visited_nodes[-1] == "handle_additional_questions_node":
                    self.assertEqual(await self.page.locator("#_r_30_").input_value(), "30")
                    self.assertEqual(await self.page.locator("#_r_31_").input_value(), "1100000")
                    self.assertEqual(await self.page.locator("#_r_32_").input_value(), "1600000")
                    self.assertEqual(await self.page.locator("#_r_33_").input_value(), "4")
                    self.assertEqual(await self.page.locator("#_r_35_").input_value(), "6")
                    self.assertTrue(await self.page.locator("#_r_39_").is_checked())
                    self.assertEqual(await self.page.locator("#_r_3e_").input_value(), "https://www.linkedin.com/in/candidate")
                if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                    break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertEqual(model.ainvoke.await_count, 8)

    async def test_work_experience_cards_followed_by_work_experience_questions_advances(self):
        graph_module = _import_graph_with_stub_llm()
        generator = sys.modules["app.agent.node.generate_question_answers_node"]
        questions_html = '''
            <div class="g1zkf6 g1zg40 g1zjlo g1zjl5 g1zjmm g1zjm3 g1zazb g1zg3w g1zia2 g1ziah g1zias g1zg6k g1zgj0 g1zkfn"><div class="g1zkf6 g1zazb g1zg3w g1zia2 g1ziah g1zias g1zg6k g1zf2o g1zgj0 g1ziar g1zkfn"><div class="g1zkf6 g1zg40 g1zjmk g1zjm1 g1zazb g1zg3w g1za3t g1zg8s g1zgj0 g1zibm g1zkfn" data-testid="lazy-column" data-component-type="LazyColumn"><div class="g1zkf6 g1zazb g1zg3w g1zia2 g1ziah g1zias g1zg7w g1zgj0 g1zkfn"><p class="g1zjsn g1zjye g1zjr1 g1zewo g1zjsl g1zj0x">Work experience</p><div class="g1zkf6 g1zazb g1zg3w g1zia2 g1ziah g1zias g1zg8c g1zgj0 g1zkfn"><div class="g1zkf6 g1zjl5 g1zazb g1zg3w g1zia2 g1ziah g1zias g1zg7w g1zgj0 g1zkfn"><p class="g1zjsn g1zjyi g1zjr1 g1zgj0 g1zewo g1zjsl g1zj0x">Please enter your notice period in days*</p><p class="g1zjsn g1zjyi g1zjr1 g1zgj0 g1zexu g1zjsl g1zj0x">Please enter your notice period in days. Example: 45</p><div class="g1zazb g1zg3w g1zkfn" componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455722"><div class="g1zibm g1zkfn"><input required="" id="_r_4u_" dir="auto" aria-describedby="_r_4u_-info" aria-label="Please enter your notice period in days" type="text" value=""></div><div data-testid="text-input-helper-text" id="_r_4u_-info"><p aria-live="polite" aria-atomic="true"><span aria-hidden="true">0/20</span><span>0 of 20 characters</span></p></div></div></div><div class="g1zkf6 g1zjl5"><p>Current yearly salary (CTC) in INR, as a full amount. Example: 200000*</p><p>Type the full yearly amount, not lakhs or thousands.</p><div componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455714"><div><input required="" id="_r_4v_" dir="auto" aria-describedby="_r_4v_-info" aria-label="Current yearly salary (CTC) in INR, as a full amount. Example: 200000" type="text" value=""></div><div data-testid="text-input-helper-text" id="_r_4v_-info"><p><span aria-hidden="true">0/20</span><span>0 of 20 characters</span></p></div></div></div><div class="g1zkf6 g1zjl5"><p>Expected yearly salary (CTC) in INR, as a full amount. Example: 350000*</p><p>Type the full yearly amount, not lakhs or thousands.</p><div componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455706"><div><input required="" id="_r_50_" dir="auto" aria-describedby="_r_50_-info" aria-label="Expected yearly salary (CTC) in INR, as a full amount. Example: 350000" type="text" value=""></div><div data-testid="text-input-helper-text" id="_r_50_-info"><p><span aria-hidden="true">0/20</span><span>0 of 20 characters</span></p></div></div></div><div componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455762"><label for="_r_51_"><div>Please select your total years of professional experience:*</div></label><div><select id="_r_51_" required=""><option value="" disabled="" selected="">Select an option</option><option value="0">0 year</option><option value="1">1 year</option><option value="2">2 years</option></select></div></div><div componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455746"><label for="_r_53_"><div>Please select your total additional months of experience:*</div></label><div><select id="_r_53_" required=""><option value="" disabled="" selected="">Select an option</option><option value="0">0 month</option><option value="1">1 month</option><option value="2">2 months</option><option value="3">3 months</option><option value="4">4 months</option><option value="5">5 months</option><option value="6">6 months</option></select></div></div><div class="g1zkf6 g1zjl5"><p>Please enter your LinkedIn profile URL*</p><p>Example: https://www.linkedin.com/in/your-name</p><div componentkey="easyApplyFieldFocus_ea_validation_p3_0_39874455754"><div><input required="" id="_r_55_" dir="auto" aria-describedby="_r_55_-info" aria-label="Please enter your LinkedIn profile URL" type="text" value=""></div></div></div></div></div></div></div></div>
        '''
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div class="exp-card">Software Engineer at Acme</div>
              </div>
              <footer><button type="button" id="next-btn">Next</button></footer>
            </div>
            <script>
              let step = 1;
              const questionsHtml = ''' + repr(questions_html) + ''';
              document.getElementById('next-btn').addEventListener('click', () => {
                if (step === 1) {
                  step = 2;
                  document.getElementById('step-content').innerHTML = questionsHtml;
                  return;
                }
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="45"),
            generator.QuestionAnswer(text="200000"),
            generator.QuestionAnswer(text="350000"),
            generator.QuestionAnswer(selected_option_ids=["_r_51_:2"]),
            generator.QuestionAnswer(selected_option_ids=["_r_53_:6"]),
            generator.QuestionAnswer(text="https://www.linkedin.com/in/candidate"),
        ])
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
            "answer_system_prompt": "Answer.",
            "resume_context": "Resume.",
            "application_answers": {},
        }

        visited_nodes = []
        latest_values = {}
        with patch.object(generator, "llm", fake_llm):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    visited_nodes.append(node_name)
                    if isinstance(update, dict):
                        latest_values.update(update)
                if visited_nodes[-1] == "handle_additional_questions_node":
                    self.assertEqual(await self.page.locator("#_r_4u_").input_value(), "45")
                    self.assertEqual(await self.page.locator("#_r_4v_").input_value(), "200000")
                    self.assertEqual(await self.page.locator("#_r_50_").input_value(), "350000")
                    self.assertEqual(await self.page.locator("#_r_51_").input_value(), "1")
                    self.assertEqual(await self.page.locator("#_r_53_").input_value(), "5")
                    self.assertEqual(await self.page.locator("#_r_55_").input_value(), "https://www.linkedin.com/in/candidate")
                if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                    break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertEqual(model.ainvoke.await_count, 6)
        self.assertFalse(latest_values["work_experience_attempted"])
        self.assertIsNone(latest_values["work_experience_questions_signature"])

    async def test_consecutive_work_experience_question_sections_advance_independently(self):
        graph_module = _import_graph_with_stub_llm()
        generator = sys.modules["app.agent.node.generate_question_answers_node"]
        step1_html = '''
            <div>
              <p>Work experience</p>
              <div componentkey="easyApplyFieldFocus_ea_validation_p3_0_1">
                <p>Notice period in days*</p>
                <input required id="_r_1_" aria-label="Notice period in days" type="text" value="">
              </div>
            </div>
        '''
        step2_html = '''
            <div>
              <p>Work experience</p>
              <div componentkey="easyApplyFieldFocus_ea_validation_p4_0_2">
                <p>Please enter your LinkedIn profile URL*</p>
                <input required id="_r_2_" aria-label="Please enter your LinkedIn profile URL" type="text" value="">
              </div>
            </div>
        '''
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">''' + step1_html + '''</div>
              <footer><button type="button" id="next-btn">Next</button></footer>
            </div>
            <script>
              let step = 1;
              const step2Html = ''' + repr(step2_html) + ''';
              document.getElementById('next-btn').addEventListener('click', () => {
                if (step === 1) {
                  step = 2;
                  document.getElementById('step-content').innerHTML = step2Html;
                  return;
                }
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        model = Mock()
        model.ainvoke = AsyncMock(side_effect=[
            generator.QuestionAnswer(text="30"),
            generator.QuestionAnswer(text="https://www.linkedin.com/in/candidate"),
        ])
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
            "answer_system_prompt": "Answer.",
            "resume_context": "Resume.",
            "application_answers": {},
        }

        visited_nodes = []
        latest_values = {}
        with patch.object(generator, "llm", fake_llm):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    visited_nodes.append(node_name)
                    if isinstance(update, dict):
                        latest_values.update(update)
                if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                    break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertEqual(model.ainvoke.await_count, 2)
        self.assertIsNone(latest_values["work_experience_questions_signature"])

    async def test_stuck_work_experience_questions_pauses_instead_of_looping(self):
        graph_module = _import_graph_with_stub_llm()
        generator = sys.modules["app.agent.node.generate_question_answers_node"]
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div componentkey="easyApplyFieldFocus_ea_validation_p3_0_1">
                  <p>Notice period in days*</p>
                  <input required id="_r_1_" aria-label="Notice period in days" type="text" value="">
                </div>
              </div>
              <footer><button type="button" id="next-btn">Next</button></footer>
            </div>
        ''')

        model = Mock()
        model.ainvoke = AsyncMock(return_value=generator.QuestionAnswer(text="30"))
        fake_llm = Mock()
        fake_llm.with_structured_output.return_value = model

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
            "answer_system_prompt": "Answer.",
            "resume_context": "Resume.",
            "application_answers": {},
        }

        visited_nodes = []
        with patch.object(generator, "llm", fake_llm), patch("builtins.input", return_value="q"):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name in chunk:
                    visited_nodes.append(node_name)

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "wait_for_human_input_node",
            ],
        )
        self.assertEqual(model.ainvoke.await_count, 1)


if __name__ == "__main__":
    unittest.main()
