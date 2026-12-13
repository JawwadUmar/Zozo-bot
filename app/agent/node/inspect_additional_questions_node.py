import logging

from app.config.session_manager import browser_manager
from app.config.selectors import APPLICATION_SECTION_CONTAINER, APPLICATION_CONTROLS, SECTION_HEADINGS

logger = logging.getLogger(__name__)


async def inspect_additional_questions_node(state):
    page = browser_manager.get_page(state.get("session_id", ""))
    header = page.get_by_text(SECTION_HEADINGS["additional_questions"], exact=True).first
    section = header.locator(APPLICATION_SECTION_CONTAINER)
    questions = await section.evaluate(r"""(root, selector) => {
        const controls = [...root.querySelectorAll(selector)];
        const groups = [];
        const labelledBy = el => (el.getAttribute('aria-labelledby') || '').split(/\s+/)
            .map(id => document.getElementById(id)?.innerText?.trim()).filter(Boolean).join(' ');
        const optionLabel = (el, fieldset) => {
            const label = el.labels?.[0]?.innerText?.trim();
            if (label) return label;
            // LinkedIn places the option text beside the input's empty label.
            for (let parent = el.parentElement; parent && parent !== fieldset; parent = parent.parentElement) {
                if (parent.querySelectorAll('input, select, textarea').length !== 1) break;
                const text = parent.querySelector('p')?.innerText?.trim();
                if (text) return text;
            }
            return el.value && el.value !== 'on' ? el.value : '';
        };
        for (const el of controls) {
            if (!el.getClientRects().length && !['radio','checkbox'].includes(el.type)) continue;
            const fieldset = el.closest('fieldset');
            let group = fieldset && groups.find(g => g.key === fieldset);
            if (!group) {
                const question = (fieldset && (fieldset.querySelector('legend')?.innerText?.trim() ||
                    labelledBy(fieldset) || fieldset.parentElement?.querySelector(':scope > p')?.innerText?.trim())) ||
                    labelledBy(el) || el.getAttribute('aria-label') || el.labels?.[0]?.innerText?.trim() || el.placeholder || '';
                group = {key: fieldset, question, controls: []};
                groups.push(group);
            }
            group.controls.push({id: el.id, tag: el.tagName.toLowerCase(), type: el.type, value: el.value, checked: el.checked || false, disabled: el.disabled || el.readOnly, required: el.required || group.question.trim().endsWith('*'), label: fieldset ? optionLabel(el, fieldset) : el.labels?.[0]?.innerText?.trim() || '', options: el.tagName === 'SELECT' ? [...el.options].map((o, i) => ({id: el.id + ':' + i, label: o.text.trim(), value: o.value, disabled: o.disabled || !o.value})) : []});
        }
        return groups.map(({question, controls}) => ({question, controls}));
    }""", APPLICATION_CONTROLS)
    if not questions or any(not c["id"] for q in questions for c in q["controls"]):
        raise RuntimeError("Could not identify all additional question controls safely.")
    if any(not q["question"] or any(c["type"] in ("radio", "checkbox") and not c["label"] for c in q["controls"]) for q in questions):
        raise RuntimeError("Could not identify an additional question or its option labels safely.")
    for index, question in enumerate(questions, start=1):
        logger.info("Additional question %d: %s", index, question["question"] or "(unlabelled)")
    return {"additional_questions": questions, "action_status": "questions_inspected", "error": None}
