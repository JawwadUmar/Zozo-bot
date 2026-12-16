"""Shared rules for deciding whether an inspected question needs an answer."""

import re

TEXT_INPUT_TYPES = {
    "text", "search", "email", "tel", "number", "textarea", "url", "password",
    "date", "datetime-local", "time", "month", "week",
}

_STRICT_HTML_INPUT_TYPES = {
    "email", "tel", "url", "password", "date", "datetime-local", "time", "month", "week",
}

_PLACEHOLDER_ANSWERS = {
    "unknown", "n/a", "na", "not applicable", "none", "nil",
    "prefer not to say", "decline", "not specified", "unspecified",
}

_OPEN_ENDED_RE = re.compile(
    r"\b(?:describe|explain|tell\s+us|elaborate|summarize|summary|cover\s+letter|"
    r"why\s+do\s+you|why\s+are\s+you|what\s+motivates|linkedin|github|portfolio|website)\b"
)
_DECIMAL_ALLOWED_RE = re.compile(
    r"\b(?:decimal|float|gpa|cgpa|ctc|lpa|salary|compensation|hourly\s*rate|"
    r"package|percentage)\b|e\.g\.\s*\d+\.\d+"
)
_INTEGER_CUE_RE = re.compile(
    r"(?:^\s*experience\b|"
    r"\b(?:whole\s+number|integer(?:\s+only)?|"
    r"how\s+many\s+years|years\s+of\b[\w\s,/+-]*\bexperience|total\s+years|"
    r"(?:total|relevant|overall|work|engineering|industry)\s+experience|"
    r"number\s+of\s+(?:years|months|days|weeks)|how\s+many\s+(?:months|days|weeks)|"
    r"enter\s+0\s+if|"
    r"scale\s+of\s+1\s*(?:to|-)\s*\d+|rate\s+(?:yourself|your\s+[\w\s]+)\s*(?:\(|from\s+)?1\s*(?:to|-)\s*\d+)\b)"
)
_NOTICE_INT_RE = re.compile(r"\bnotice\s+period\b")
_NUMBER_CUE_RE = re.compile(
    r"\b(?:enter\s+numbers?\s+only|numbers?\s+only|numeric(?:\s+only)?|digits?\s+only|"
    r"ctc|lpa|salary|compensation|package|hourly\s*rate|cgpa|gpa)\b|e\.g\.\s*\d+(?:\.\d+)?"
)


def infer_expected_input_type(question_text, control):
    """Infer the expected input format for a form control from attributes and question text."""
    tag = (control.get("tag") or "").lower()
    raw_type = (control.get("type") or "text").lower()
    if tag == "select" or raw_type in ("radio", "checkbox"):
        return raw_type
    if raw_type in _STRICT_HTML_INPUT_TYPES:
        return raw_type

    constraints = control.get("constraints") or {}
    inputmode = (control.get("inputmode") or "").strip().lower()
    pattern = (constraints.get("pattern") or "").strip()
    step = (constraints.get("step") or "").strip().lower()
    combined = " ".join(
        part for part in (question_text, control.get("label", ""), control.get("placeholder", "")) if part
    ).lower()

    if raw_type == "textarea" and not _NUMBER_CUE_RE.search(combined):
        return "textarea"

    if not _OPEN_ENDED_RE.search(combined):
        allows_decimal = bool(_DECIMAL_ALLOWED_RE.search(combined)) or step == "any" or "." in step
        if not allows_decimal and (
            _INTEGER_CUE_RE.search(combined)
            or _NOTICE_INT_RE.search(combined)
            or inputmode == "numeric"
            or pattern in (r"\d+", r"[0-9]+", r"[0-9]*", r"^\d+$")
        ):
            return "integer"
        if raw_type == "number" or inputmode == "decimal" or _NUMBER_CUE_RE.search(combined):
            return "number"

    return raw_type


def is_placeholder_answer(text):
    """Return True when text is an evasive placeholder like 'unknown' or 'N/A'."""
    if not isinstance(text, str):
        return False
    normalized = re.sub(r"[\s._-]+", " ", text.strip().lower())
    return normalized in _PLACEHOLDER_ANSWERS


def validate_text_answer(expected_type, text, required=True):
    """Validate a generated or supplied text answer against expected_type."""
    if not isinstance(text, str):
        return False, "Answer must be a string."
    stripped = text.strip()
    if not stripped:
        if required:
            return False, "Required text answer cannot be empty."
        return True, None
    if is_placeholder_answer(stripped):
        return False, f"Placeholder answer '{stripped}' is not allowed; provide a concrete value."
    if expected_type == "integer":
        if not re.fullmatch(r"\d+", stripped):
            return False, "Expected a whole integer (digits only, e.g. '2', '0', '30') without decimals or units."
    elif expected_type == "number":
        if not re.fullmatch(r"\d+(?:\.\d+)?", stripped):
            return False, "Expected a numeric value (e.g. '6.5' or '8') without currency symbols, commas, units, or words."
    return True, None


def generate_retry_candidates(value, expected_type=None):
    """Build ordered fallback values using alternate data types when a form rejects value."""
    if not isinstance(value, str):
        return []
    original = value.strip()
    if not original:
        return []

    candidates = []

    def add(candidate):
        if candidate and candidate != original and candidate not in candidates:
            candidates.append(candidate)

    cleaned = re.sub(r"[,$₹€£]", "", original)
    num_match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if num_match:
        num_str = num_match.group(0)
        if "." in num_str:
            num_val = float(num_str)
            int_round = str(round(num_val))
            int_trunc = str(int(num_val))
            if expected_type == "integer":
                add(int_round)
                add(int_trunc)
                add(num_str)
            else:
                add(num_str)
                add(int_round)
                add(int_trunc)
        else:
            add(num_str)
            if expected_type != "integer" and num_str == "0":
                add("1")
    elif original.lower() in {"immediate", "immediately", "asap", "ready", "now", "none"}:
        add("0")
        add("30")
    elif original.lower() in {"yes", "true"}:
        add("1")
    elif original.lower() in {"no", "false"}:
        add("0")

    return candidates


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
