import logging

from app.config.session_manager import browser_manager
from app.config.selectors import (
    ADDITIONAL_QUESTION_CONTROLS, APPLICATION_DIALOG,
    APPLICATION_SECTION_CONTAINER, SECTION_HEADINGS,
)
from app.utils.additional_questions import TEXT_INPUT_TYPES, infer_expected_input_type

logger = logging.getLogger(__name__)
CONTROL_TIMEOUT = 3000


async def read_additional_questions(page):
    """Inspect the live section; React-generated IDs are only a current snapshot."""
    dialogs = page.locator(APPLICATION_DIALOG)
    root = dialogs if await dialogs.count() == 1 else page
    header = root.get_by_text(SECTION_HEADINGS["additional_questions"], exact=True).locator("visible=true")
    if await header.count() != 1:
        raise RuntimeError("Could not uniquely identify the visible Additional Questions section.")
    section = header.locator(APPLICATION_SECTION_CONTAINER)
    questions = await section.evaluate(r"""(root, selector) => {
        const controls = [...root.querySelectorAll(selector)];
        const groups = [];
        const text = value => (value || '').replace(/\s+/g, ' ').trim();
        const visible = el => el && el.getClientRects().length &&
            getComputedStyle(el).visibility !== 'hidden' &&
            !el.closest('[hidden], [aria-hidden="true"]');
        const custom = [...root.querySelectorAll(
            '[role="combobox"]:not(select), [role="listbox"]:not(select), ' +
            '[role="checkbox"]:not(input), [role="radio"]:not(input), [contenteditable="true"]'
        )].find(visible);
        if (custom) throw new Error('Unsupported custom question control: ' +
            (custom.getAttribute('aria-label') || custom.getAttribute('role') || custom.tagName));
        const labels = el => [...root.querySelectorAll('label')].filter(label =>
            label.control === el || (el.id && label.htmlFor === el.id) || label.contains(el));
        const labelText = el => text(labels(el).map(label => {
            const copy = label.cloneNode(true);
            copy.querySelectorAll('input, select, textarea').forEach(control => control.remove());
            return copy.textContent;
        }).join(' '));
        const labelledBy = el => text((el.getAttribute('aria-labelledby') || '').split(/\s+/)
            .map(id => document.getElementById(id)?.textContent).filter(Boolean).join(' '));
        const optionLabel = (el, boundary) => {
            const label = labelText(el);
            if (label) return label;
            // LinkedIn's native radio label is empty; the option text is beside it.
            for (let parent = el.parentElement; parent && parent !== boundary; parent = parent.parentElement) {
                if (parent.querySelectorAll(selector).length !== 1) break;
                const label = text(parent.querySelector('p')?.innerText);
                if (label) return label;
            }
            return labelledBy(el) || (el.type === 'checkbox' ? text(el.getAttribute('aria-label')) : '') ||
                (el.value !== 'on' ? text(el.value) : '');
        };
        for (const [index, el] of controls.entries()) {
            const choice = ['radio', 'checkbox'].includes(el.type);
            const fieldset = el.closest('fieldset, [role="radiogroup"], [role="group"]');
            if (!visible(el) && !(choice && (labels(el).some(visible) ||
                visible(el.parentElement) && (!fieldset || visible(fieldset))))) continue;
            const wrapper = el.closest('[componentkey^="easyApplyFieldFocus_"]');
            // Separate text fields even inside a shared fieldset. Group named radios
            // without fieldsets, but keep unrelated standalone checkboxes separate.
            const key = choice ? fieldset || (el.type === 'radio' && el.name ? el.name : el) : el;
            let group = groups.find(g => g.key === key && g.type === el.type &&
                (el.type !== 'radio' || g.name === el.name));
            if (!group) {
                const context = fieldset && (text(fieldset.querySelector('legend')?.innerText) ||
                    labelledBy(fieldset) || text(fieldset.parentElement?.querySelector(':scope > p')?.innerText));
                const label = labelText(el);
                const question = choice ? context || labelledBy(el) || text(el.getAttribute('aria-label')) || label :
                    labelledBy(el) || text(el.getAttribute('aria-label')) || label ||
                    text(wrapper?.querySelector('p')?.innerText) || text(el.placeholder) || context;
                group = {key, type: el.type, name: el.name, question,
                    component_key: wrapper?.getAttribute('componentkey') || '',
                    required: !!(question?.endsWith('*') || fieldset?.getAttribute('aria-required') === 'true'),
                    controls: []};
                groups.push(group);
            }
            const required = el.required || el.getAttribute('aria-required') === 'true';
            group.required ||= required;
            const id = el.id || 'zozo-control-' + index;
            const describedByIds = (el.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
            const describedByText = text(describedByIds.map(descId => document.getElementById(descId)?.textContent).filter(Boolean).join(' '));
            const errorPattern = /\b(?:invalid(?:\s+input)?|please\s+enter\s+a\s+valid|enter\s+a\s+valid|enter\s+a\s+whole\s+number|is\s+required)\b/i;
            const alertError = wrapper ? [...wrapper.querySelectorAll('[role="alert"]')].some(alert => text(alert.textContent)) : false;
            const helperEls = wrapper ? [...wrapper.querySelectorAll('[data-testid="text-input-helper-text"], .artdeco-inline-feedback, .fb-dash-form-element__error-field')] : [];
            const helperError = helperEls.some(node => errorPattern.test(text(node.textContent)));
            const describedError = errorPattern.test(describedByText);
            const valid = (el.validity?.valid ?? true) && el.getAttribute('aria-invalid') !== 'true' && !alertError && !helperError && !describedError;
            const constraints = Object.fromEntries(['min', 'max', 'step', 'pattern', 'maxlength'].filter(a => el.hasAttribute(a))
                .map(a => [a, el.getAttribute(a)]));
            const charLimit = describedByText.match(/\b\d+\s+of\s+(\d+)\s+characters?\b/i);
            if (!constraints.maxlength && charLimit) constraints.maxlength = charLimit[1];
            group.controls.push({id, dom_id: el.id, index, name: el.name || '', tag: el.tagName.toLowerCase(),
                type: el.type, value: el.value, checked: el.checked || false,
                disabled: el.matches(':disabled') || el.readOnly || el.getAttribute('aria-disabled') === 'true',
                required, valid,
                placeholder: el.getAttribute('placeholder') || '',
                inputmode: el.getAttribute('inputmode') || '',
                helper_text: describedByText,
                label: choice ? optionLabel(el, fieldset) : labelText(el),
                constraints,
                options: el.tagName === 'SELECT' ? [...el.options].map((o, i) => ({
                    id: id + ':' + i, index: i, label: text(o.text), value: o.value, selected: o.selected,
                    disabled: o.disabled || o.parentElement.disabled === true || !o.value ||
                        /^(select an option|select one|please select|choose an option)$/i.test(text(o.text)),
                })) : []});
        }
        return groups.map(({question, component_key, required, controls}) =>
            ({question, component_key, required, controls}));
    }""", ADDITIONAL_QUESTION_CONTROLS, timeout=CONTROL_TIMEOUT)
    if not questions or any(not q["question"] or any(c["type"] in ("radio", "checkbox") and not c["label"]
            for c in q["controls"]) for q in questions):
        raise RuntimeError("Could not identify an additional question or its option labels safely.")
    for question in questions:
        for control in question["controls"]:
            if control["type"] in TEXT_INPUT_TYPES:
                control["expected_type"] = infer_expected_input_type(question["question"], control)
    return section, questions


async def inspect_additional_questions_node(state):
    page = browser_manager.get_page(state.get("session_id", ""))
    _, questions = await read_additional_questions(page)
    for index, question in enumerate(questions, start=1):
        logger.info("Additional question %d: %s", index, question["question"])
    return {"additional_questions": questions, "action_status": "questions_inspected", "error": None}
