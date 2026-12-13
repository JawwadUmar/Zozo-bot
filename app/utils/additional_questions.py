"""Shared rules for deciding whether an inspected question needs an answer."""

TEXT_INPUT_TYPES = {
    "text", "search", "email", "tel", "number", "textarea", "url", "password",
    "date", "datetime-local", "time", "month", "week",
}


def question_is_answered(question):
    controls = [c for c in question["controls"] if not c["disabled"]]
    if not controls:
        return True
    if controls[0]["type"] == "radio":
        return any(c["checked"] for c in controls)
    if controls[0]["type"] == "checkbox":
        return (any(c["checked"] for c in controls)
                and all(c["checked"] for c in controls if c["required"]))
    for control in controls:
        if not control.get("valid", True):
            return False
        if control["tag"] == "select":
            selected = [o for o in control["options"] if o.get("selected")]
            if not selected or any(o["disabled"] for o in selected):
                return False
        elif not control["value"].strip():
            return False
    return True
