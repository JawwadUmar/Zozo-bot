import json
import logging
import re

from app.agent.node.inspect_additional_questions_node import CONTROL_TIMEOUT, read_additional_questions
from app.config.selectors import ADDITIONAL_QUESTION_CONTROLS
from app.config.session_manager import browser_manager
from app.utils.additional_questions import (
    TEXT_INPUT_TYPES,
    infer_expected_input_type,
    question_is_answered,
    validate_text_answer,
)

logger = logging.getLogger(__name__)


def _text(value):
    return " ".join(value.split())


def _match_question(original, questions):
    matches = [q for q in questions if _text(q["question"]) == _text(original["question"])
               and {c["type"] for c in q["controls"]} == {c["type"] for c in original["controls"]}]
    if original.get("component_key"):
        matches = [q for q in matches if q.get("component_key") == original["component_key"]]
    if len(matches) != 1:
        raise RuntimeError(f"Question changed or is ambiguous; inspect again: {original['question']}")
    return matches[0]


def _match_control(original, question):
    matches = [c for c in question["controls"] if c["tag"] == original["tag"] and c["type"] == original["type"]
               and _text(c["label"]) == _text(original["label"])]
    if original["type"] in ("radio", "checkbox"):
        matches = [c for c in matches if c["value"] == original["value"]]
    if len(matches) > 1 and original.get("dom_id", original["id"]):
        identified = [c for c in matches if c["id"] == original["id"]]
        if identified:
            matches = identified
    if len(matches) != 1:
        raise RuntimeError(f"Option changed or is ambiguous; inspect again: {question['question']}")
    return matches[0]


async def _resolve_control(page, question, original, section_key="additional_questions"):
    section, questions = await read_additional_questions(page, section_key=section_key)
    current = _match_control(original, _match_question(question, questions))
    if current["dom_id"]:
        locator = section.locator(f'[id={json.dumps(current["dom_id"], ensure_ascii=False)}]')
    else:
        locator = section.locator(ADDITIONAL_QUESTION_CONTROLS).nth(current["index"])
    if await locator.count() != 1:
        raise RuntimeError(f"Could not uniquely locate a control for: {question['question']}")
    return section, current, locator


async def _set_choice(page, question, original, checked, section_key="additional_questions"):
    section, current, locator = await _resolve_control(page, question, original, section_key=section_key)
    if current["checked"] == checked:
        return
    if current["disabled"]:
        raise RuntimeError(f"Selected option is disabled: {question['question']}")
    # Prefer the associated visible label, including LinkedIn's empty styled labels.
    labels = (section.locator(f'label[for={json.dumps(current["dom_id"], ensure_ascii=False)}]')
              if current["dom_id"] else locator.locator("xpath=ancestor::label[1]"))
    labels = labels.locator("visible=true")
    has_label = await locator.evaluate("""el => [...el.labels || []].some(label =>
        label.getClientRects().length && getComputedStyle(label).visibility !== 'hidden')""", timeout=CONTROL_TIMEOUT)
    if has_label and await labels.count() == 1:
        await labels.click(timeout=CONTROL_TIMEOUT)
    else:
        # set_checked() verifies the old DOM node after clicking; React may already
        # have replaced it. We know a toggle is needed and verify the new node below.
        await locator.click(timeout=CONTROL_TIMEOUT)
    logger.info("Clicked %s option '%s' for '%s'", current["type"], current["label"], question["question"])
    # Clicking can remount the input, so verify using a fresh semantic lookup.
    _, current, _ = await _resolve_control(page, question, original, section_key=section_key)
    if current["checked"] != checked:
        raise RuntimeError(f"Could not select an answer for: {question['question']}")


def _chosen_ids(answer, question):
    chosen = answer.get("selected_option_ids", [])
    if (not isinstance(chosen, list) or any(not isinstance(i, str) for i in chosen)
            or len(chosen) != len(set(chosen))):
        raise RuntimeError(f"Invalid option IDs for: {question['question']}")
    return chosen


def _is_consent_question(question):
    if question.get("is_consent"):
        return True
    controls = [c for c in question.get("controls", []) if not c.get("disabled")]
    return (
        len(controls) == 1
        and controls[0].get("type") == "checkbox"
        and bool(re.fullmatch(r"i\s+consent", (controls[0].get("label") or "").strip(), re.IGNORECASE))
    )


async def _check_consent(page, question, section_key="additional_questions"):
    section, questions = await read_additional_questions(page, section_key=section_key)
    current = _match_question(question, questions)
    if question_is_answered(current):
        return True
    consent_text = section.get_by_text("I consent", exact=True).locator("visible=true").first
    if not await consent_text.count():
        consent_text = page.get_by_text("I consent", exact=True).locator("visible=true").first
    if await consent_text.count():
        await consent_text.click(timeout=CONTROL_TIMEOUT)
        logger.info("Clicked 'I consent' text")
        _, questions = await read_additional_questions(page, section_key=section_key)
        current = _match_question(question, questions)
        if question_is_answered(current):
            return True
    if any(c.get("is_custom_checkbox") for c in current["controls"]):
        custom_box = section.locator("[role='checkbox']").locator("visible=true").first
        if await custom_box.count():
            await custom_box.click(timeout=CONTROL_TIMEOUT)
            logger.info("Clicked custom 'I consent' checkbox")
            _, questions = await read_additional_questions(page, section_key=section_key)
            current = _match_question(question, questions)
        if not question_is_answered(current):
            raise RuntimeError(f"Could not select consent checkbox for: {question['question']}")
        return True
    return False


async def _fill_question(page, question, answer, section_key="additional_questions"):
    _, questions = await read_additional_questions(page, section_key=section_key)
    current = _match_question(question, questions)
    if question_is_answered(current):
        return
    if answer is None:
        raise RuntimeError(f"Previously filled question is now empty; inspect again: {question['question']}")
    chosen = _chosen_ids(answer, question)
    if _is_consent_question(question) and chosen and await _check_consent(page, question, section_key=section_key):
        return
    controls = question["controls"]
    if controls[0]["type"] in ("radio", "checkbox"):
        radio = controls[0]["type"] == "radio"
        if ((radio and len(chosen) != 1) or (current["required"] and not chosen)
                or not set(chosen).issubset({c["id"] for c in controls if not c["disabled"]})):
            raise RuntimeError(f"Invalid selection for: {question['question']}")
        if any(c["required"] and not c["disabled"] and c["id"] not in chosen for c in controls) and not radio:
            raise RuntimeError(f"Required checkbox was not selected: {question['question']}")
        # Apply the complete checkbox selection, including an intentional empty set.
        for control in controls:
            if not control["disabled"] and (not radio or control["id"] in chosen):
                await _set_choice(page, question, control, control["id"] in chosen, section_key=section_key)
        return

    for control in controls:
        _, live, locator = await _resolve_control(page, question, control, section_key=section_key)
        if live["disabled"] or question_is_answered({"controls": [live]}):
            continue
        if live["tag"] == "select":
            options = [o for o in control["options"] if o["id"] in chosen and not o["disabled"]]
            if (len(options) != len(chosen) or (live["type"] != "select-multiple" and len(options) != 1)
                    or (current["required"] and not options)):
                raise RuntimeError(f"Invalid dropdown selection for: {question['question']}")
            indices = []
            for option in options:
                matches = [o for o in live["options"] if o["value"] == option["value"]
                           and _text(o["label"]) == _text(option["label"]) and not o["disabled"]]
                if len(matches) != 1:
                    raise RuntimeError(f"Dropdown option changed; inspect again: {question['question']}")
                indices.append(matches[0]["index"])
            await locator.select_option(index=indices, timeout=CONTROL_TIMEOUT)
            logger.info("Selected dropdown option(s) %s for '%s'", [o["label"] for o in options], question["question"])
            _, live, _ = await _resolve_control(page, question, control, section_key=section_key)
            if {o["index"] for o in live["options"] if o["selected"]} != set(indices):
                raise RuntimeError(f"Could not select dropdown answer for: {question['question']}")
        elif live["type"] in TEXT_INPUT_TYPES:
            text = answer.get("text", "")
            if not isinstance(text, str) or chosen or (not text.strip() and current["required"]):
                raise RuntimeError(f"Invalid text answer for: {question['question']}")
            expected_type = live.get("expected_type") or infer_expected_input_type(question["question"], live)
            ok, reason = validate_text_answer(expected_type, text, required=current["required"])
            if not ok:
                raise RuntimeError(f"Invalid {expected_type} answer for '{question['question']}': {reason}")
            await locator.fill(text, timeout=CONTROL_TIMEOUT)
            logger.info("Filled %s answer for '%s'", expected_type, question["question"])
            _, live, _ = await _resolve_control(page, question, control, section_key=section_key)
            if live["value"] != text or not live["valid"]:
                raise RuntimeError(f"Answer does not meet the field's constraints: {question['question']}")
        else:
            raise RuntimeError(f"Unsupported question input type '{live['type']}': {question['question']}")


async def handle_additional_questions_node(state):
    logger.info("Handling Additional Questions")
    page = browser_manager.get_page(state.get("session_id", ""))
    section_key = state.get("current_form_step") or "additional_questions"
    questions = state.get("additional_questions", [])
    answers = state.get("generated_answers", [])
    if not questions or len(questions) != len(answers):
        raise RuntimeError("Generated answers do not match the inspected questions.")
    for question, answer in zip(questions, answers):
        try:
            await _fill_question(page, question, answer, section_key=section_key)
        except Exception as exc:
            raise RuntimeError(f"Could not answer '{question['question']}': {exc}") from exc
    _, current_questions = await read_additional_questions(page, section_key=section_key)
    for question in current_questions:
        if question["required"] and not question_is_answered(question):
            raise RuntimeError(f"Required question still needs an answer; inspect again: {question['question']}")
    return {"action_status": "questions_handled", "error": None}
