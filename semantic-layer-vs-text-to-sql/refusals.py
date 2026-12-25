"""What if we ignored the model when it said no? Run every refused form anyway. python refusals.py [results.jsonl]"""
import sys
import tempfile
from collections import Counter

from report import load
from routes import LayerRoute, Metric
from score import score


def run_anyway(rows, layer):
    seen = Counter()
    for r in rows:
        if r["route"] == "semantic layer" and r["outcome"] == "declined":
            try:
                result = dict(error=None, answer=[str(v) for v in layer.run(Metric(**r["plan"]))])
            except Exception as error:
                result = dict(error=str(error), answer=None)
            seen[r["group"], score(result, r["expected"])] += 1
    return seen


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        for (group, outcome), n in sorted(run_anyway(load(*sys.argv[1:]), LayerRoute(work)).items()):
            print(f"{group:<12} refused, would have been {outcome:<6} {n}")
