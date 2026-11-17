import json
from app.config.session_manager import browser_manager


async def handle_additional_questions_node(state):
    page = browser_manager.get_page(state.get("session_id", ""))
    questions = state.get("additional_questions", [])
    answers = state.get("generated_answers", [])
    if not questions or len(questions) != len(answers):
        raise RuntimeError("Generated answers do not match the inspected questions.")
    for question, answer in zip(questions, answers):
        if answer is None:
            continue
        controls = question["controls"]
        locators = [page.locator(f'[id={json.dumps(c["id"])}]') for c in controls]
        if any([await loc.is_checked() for c, loc in zip(controls, locators) if c["type"] in ("radio", "checkbox")]):
            continue
        chosen = answer["selected_option_ids"]
        choice_controls = [c for c in controls if c["type"] in ("radio", "checkbox")]
        if choice_controls:
            if not chosen or (choice_controls[0]["type"] == "radio" and len(chosen) != 1):
                raise RuntimeError(f"Invalid selection count for {question['question']}")
            for c, loc in zip(controls, locators):
                if c["id"] in chosen:
                    if c["disabled"] or not await loc.is_enabled():
                        raise RuntimeError("Selected option is disabled.")
                    await loc.check()
            continue
        for c, loc in zip(controls, locators):
            if c["disabled"] or (await loc.input_value()).strip():
                continue
            if c["tag"] == "select":
                matches = [o for o in c["options"] if o["id"] in chosen and not o["disabled"]]
                if not matches or (c["type"] != "select-multiple" and len(matches) != 1):
                    raise RuntimeError(f"Invalid dropdown selection for {question['question']}")
                await loc.select_option(value=[o["value"] for o in matches] if c["type"] == "select-multiple" else matches[0]["value"])
            elif c["type"] in ("text", "email", "tel", "number", "textarea", "url", "date"):
                if not answer["text"].strip():
                    raise RuntimeError(f"Empty answer for {question['question']}")
                await loc.fill(answer["text"])
            else:
                raise RuntimeError(f"Unsupported question input type: {c['type']}")
    return {"action_status": "questions_handled", "error": None}
