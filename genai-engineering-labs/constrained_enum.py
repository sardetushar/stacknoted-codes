"""Illustrate a finite grammar over characters using scripted scores."""
import json

CHOICES = tuple(json.dumps(value) for value in ("quote", "review"))


def allowed_next(prefix, choices):
    if prefix in choices:
        return ()
    return tuple(sorted({
        option[len(prefix)]
        for option in choices
        if option.startswith(prefix) and len(option) > len(prefix)
    }))


def decode(choices, scores):
    prefix = ""
    while prefix not in choices:
        allowed = allowed_next(prefix, choices)
        if not allowed:
            raise ValueError("No valid continuation")
        prefix += max(allowed, key=lambda char: scores.get(char, 0))
    return prefix


if __name__ == "__main__":
    for prefix in ("", '"', '"quo'):
        print(repr(prefix), "allows", allowed_next(prefix, CHOICES))
    value = decode(CHOICES, {"!": 100, "q": 1, "r": 2})
    print("conforms to grammar:", value in CHOICES)
    print("matches expected decision:", json.loads(value) == "quote")
