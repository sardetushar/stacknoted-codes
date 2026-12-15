from collections import Counter
from math import log
import re

manuals = {
    "belt": ("HX20", "E47 indicates belt tension out of range."),
    "thermal": ("HX20", "Overheat protection stops the drive at high temperature."),
    "cooling": ("HX20", "Cooling fans must remain clean."),
    "legacy": ("HX10", "E47 indicates a coolant sensor fault."),
}


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def bm25(query, docs, k1=1.2, b=0.75):
    counts = {name: Counter(tokens(text)) for name, text in docs.items()}
    mean_length = sum(sum(c.values()) for c in counts.values()) / len(counts)
    scores = Counter()
    for term in set(tokens(query)):
        df = sum(term in c for c in counts.values())
        weight = log(1 + (len(counts) - df + 0.5) / (df + 0.5))
        for name, terms in counts.items():
            tf = terms[term]
            if tf:
                length = sum(terms.values())
                norm = k1 * (1 - b + b * length / mean_length)
                scores[name] += weight * tf * (k1 + 1) / (tf + norm)
    return sorted(scores, key=lambda name: (-scores[name], name))


def fuse(*rankings, k=10):
    scores = Counter()
    for ranking in rankings:
        for rank, name in enumerate(ranking, start=1):
            scores[name] += 1 / (k + rank)
    return sorted(scores, key=lambda name: (-scores[name], name))


eligible = {name: text for name, (family, text) in manuals.items()
            if family == "HX20"}
cases = [
    ("E47", ["thermal", "legacy", "cooling", "belt"], "belt"),
    ("halts when warm", ["thermal", "cooling", "belt"], "thermal"),
]
for query, vector_fixture, gold in cases:
    lexical = bm25(query, eligible)
    dense = [name for name in vector_fixture if name in eligible]
    hybrid = fuse(lexical, dense)
    hit = gold in hybrid[:1]
    print(f"{query}: lexical={lexical[:1]}, dense={dense[:1]}, "
          f"hybrid={hybrid[:1]}, hit@1={hit}")
