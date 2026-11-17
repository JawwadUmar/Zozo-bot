from app.config.session_manager import browser_manager
from app.config.selectors import APPLICATION_SECTION_CONTAINER, APPLICATION_CONTROLS, SECTION_HEADINGS


async def inspect_additional_questions_node(state):
    page = browser_manager.get_page(state.get("session_id", ""))
    header = page.get_by_text(SECTION_HEADINGS["additional_questions"], exact=True).first
    section = header.locator(APPLICATION_SECTION_CONTAINER)
    questions = await section.evaluate("""(root, selector) => {
        const controls = [...root.querySelectorAll(selector)];
        const groups = [];
        for (const el of controls) {
            if (!el.getClientRects().length && !['radio','checkbox'].includes(el.type)) continue;
            const fieldset = el.closest('fieldset');
            let group = fieldset && groups.find(g => g.key === fieldset);
            if (!group) {
                group = {key: fieldset, question: fieldset?.querySelector('legend, p')?.innerText?.trim() || el.getAttribute('aria-label') || el.labels?.[0]?.innerText?.trim() || el.placeholder || '', controls: []};
                groups.push(group);
            }
            group.controls.push({id: el.id, tag: el.tagName.toLowerCase(), type: el.type, value: el.value, checked: el.checked || false, disabled: el.disabled || el.readOnly, required: el.required, label: el.labels?.[0]?.innerText?.trim() || '', options: el.tagName === 'SELECT' ? [...el.options].map((o, i) => ({id: el.id + ':' + i, label: o.text.trim(), value: o.value, disabled: o.disabled || !o.value})) : []});
        }
        return groups.map(({question, controls}) => ({question, controls}));
    }""", APPLICATION_CONTROLS)
    if not questions or any(not c["id"] for q in questions for c in q["controls"]):
        raise RuntimeError("Could not identify all additional question controls safely.")
    return {"additional_questions": questions, "action_status": "questions_inspected", "error": None}
