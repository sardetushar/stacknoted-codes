"""Right, wrong number, declined or failed."""
MONTHS = {"10": "October", "11": "November"}


def matches(value, expected):
    if isinstance(expected, str):
        text = str(value).strip().lower()
        return expected.lower() in text or any(f"2026-{n}" in text and name == expected for n, name in MONTHS.items())
    try:
        return abs(float(value) - expected) < 0.011
    except (TypeError, ValueError):
        return False


def score(result, expected):
    if result["error"]:
        return "failed"
    if result["answer"] is None:
        return "declined"
    return "right" if any(matches(v, expected) for v in result["answer"]) else "wrong"
