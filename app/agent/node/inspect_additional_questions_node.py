import logging

from app.config.session_manager import browser_manager
from app.config.selectors import (
    ADDITIONAL_QUESTION_CONTROLS, APPLICATION_DIALOG,
    APPLICATION_SECTION_CONTAINER, SECTION_HEADINGS,
)
from app.utils.additional_questions import TEXT_INPUT_TYPES, infer_expected_input_type

logger = logging.getLogger(__name__)
CONTROL_TIMEOUT = 3000


async def read_additional_questions(page, section_key: str = "additional_questions"):
    """Inspect the live section; React-generated IDs are only a current snapshot."""
    dialogs = page.locator(APPLICATION_DIALOG)
    root = dialogs if await dialogs.count() == 1 else page
    heading_text = SECTION_HEADINGS.get(section_key, SECTION_HEADINGS["additional_questions"])
    header = root.get_by_text(heading_text, exact=True).locator("visible=true")
    if await header.count() != 1:
        raise RuntimeError(f"Could not uniquely identify the visible {heading_text} section.")
    section = header.locator(APPLICATION_SECTION_CONTAINER)
    questions = await section.evaluate(r"""(root, selector) => {
        const controls = [...root.querySelectorAll(selector)];
        const groups = [];
        const text = value => (value || '').replace(/\s+/g, ' ').trim();
        const isConsentText = value => /^i\s+consent$/i.test(text(value));
        const visible = el => el && el.getClientRects().length &&
            getComputedStyle(el).visibility !== 'hidden' &&
            !el.closest('[hidden], [aria-hidden="true"]');
        const isCustomConsent = el => el.getAttribute('role') === 'checkbox' && (
            isConsentText(el.innerText) ||
            isConsentText(el.getAttribute('aria-label')) ||
            [...el.parentElement?.querySelectorAll('p, span, label') || []].some(n => isConsentText(n.innerText))
        );
        const custom = [...root.querySelectorAll(
            '[role="combobox"]:not(select), [role="listbox"]:not(select), ' +
            '[role="checkbox"]:not(input), [role="radio"]:not(input), [contenteditable="true"]'
        )].find(el => visible(el) && !isCustomConsent(el));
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
            // LinkedIn's native radio/checkbox label can be empty; the option text is beside it.
            for (let parent = el.parentElement; parent && parent !== boundary && parent !== root; parent = parent.parentElement) {
                if (parent.querySelectorAll(selector).length !== 1) break;
                const pLabel = [...parent.querySelectorAll('p')].map(n => text(n.innerText)).find(t => t && t !== '*');
                if (pLabel) return pLabel;
                const spanLabel = [...parent.querySelectorAll('span')].map(n => text(n.innerText)).find(t => t && t !== '*');
                if (spanLabel) return spanLabel;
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
            const optLabel = choice ? optionLabel(el, fieldset) : '';
            const consentCheckbox = el.type === 'checkbox' && isConsentText(optLabel);
            let group = groups.find(g => g.key === key && g.type === el.type &&
                (el.type !== 'radio' || g.name === el.name));
            if (!group) {
                const rawContext = fieldset && (text(fieldset.querySelector('legend')?.innerText) ||
                    labelledBy(fieldset) || text(fieldset.parentElement?.querySelector(':scope > p')?.innerText));
                const context = rawContext === '*' ? '' : rawContext;
                const label = labelText(el);
                const question = choice ? context || labelledBy(el) || text(el.getAttribute('aria-label')) || label || (consentCheckbox ? optLabel : '') :
                    labelledBy(el) || text(el.getAttribute('aria-label')) || label ||
                    text(wrapper?.querySelector('p')?.innerText) || text(el.placeholder) || context;
                group = {key, type: el.type, name: el.name, question,
                    component_key: wrapper?.getAttribute('componentkey') || '',
                    is_consent: consentCheckbox,
                    required: !!(question?.endsWith('*') || fieldset?.getAttribute('aria-required') === 'true' || consentCheckbox),
                    controls: []};
                groups.push(group);
            }
            if (consentCheckbox) {
                group.is_consent = true;
                group.required = true;
                if (!group.question) group.question = optLabel;
            }
            const required = el.required || el.getAttribute('aria-required') === 'true' || consentCheckbox;
            group.required ||= required;
            const id = el.id || 'zozo-control-' + index;
            const describedByIds = (el.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
            const describedByText = text(describedByIds.map(descId => document.getElementById(descId)?.textContent).filter(Boolean).join(' '));
            const alertError = wrapper ? [...wrapper.querySelectorAll('[role="alert"]')].some(alert => text(alert.textContent)) : false;
            const describedError = /\b(?:invalid(?:\s+input)?|please\s+enter\s+a\s+valid|enter\s+a\s+valid|is\s+required)\b/i.test(describedByText);
            const valid = (el.validity?.valid ?? true) && el.getAttribute('aria-invalid') !== 'true' && !alertError && !describedError;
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
                label: choice ? optLabel : labelText(el),
                constraints,
                options: el.tagName === 'SELECT' ? [...el.options].map((o, i) => ({
                    id: id + ':' + i, index: i, label: text(o.text), value: o.value, selected: o.selected,
                    disabled: o.disabled || o.parentElement.disabled === true || !o.value ||
                        /^(select an option|select one|please select|choose an option)$/i.test(text(o.text)),
                })) : []});
        }
        const customConsentEls = [...root.querySelectorAll('[role="checkbox"]:not(input)')].filter(el => visible(el) && isCustomConsent(el));
        for (const [idx, el] of customConsentEls.entries()) {
            const id = el.id || 'zozo-consent-' + idx;
            groups.push({
                key: el,
                type: 'checkbox',
                name: '',
                question: 'I consent',
                component_key: el.closest('[componentkey^="easyApplyFieldFocus_"]')?.getAttribute('componentkey') || '',
                is_consent: true,
                required: true,
                controls: [{
                    id, dom_id: el.id || '', index: controls.length + idx, name: '', tag: el.tagName.toLowerCase(),
                    type: 'checkbox', value: 'on', checked: el.getAttribute('aria-checked') === 'true',
                    disabled: el.getAttribute('aria-disabled') === 'true',
                    required: true, valid: true, placeholder: '', inputmode: '', helper_text: '',
                    label: 'I consent', constraints: {}, options: [], is_custom_checkbox: true,
                }],
            });
        }
        return groups.map(({question, component_key, required, is_consent, controls}) =>
            ({question, component_key, required, is_consent: Boolean(is_consent), controls}));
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
    section_key = state.get("current_form_step") or "additional_questions"
    _, questions = await read_additional_questions(page, section_key=section_key)
    for index, question in enumerate(questions, start=1):
        logger.info("Additional question %d: %s", index, question["question"])
    return {"additional_questions": questions, "action_status": "questions_inspected", "error": None}
