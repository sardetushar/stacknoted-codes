"""Rerank a supplied shortlist using scripted query-passage scores."""

FUSED = ["cooling", "thermal", "belt"]
PAIR_SCORES = {"cooling": 0.42, "thermal": 0.87, "belt": 0.10}


def rerank(candidates, scores, depth):
    if type(depth) is not int or depth < 1:
        raise ValueError("Candidate depth must be a positive integer")
    return sorted(candidates[:depth], key=scores.__getitem__, reverse=True)


if __name__ == "__main__":
    for depth in (1, 2):
        result = rerank(FUSED, PAIR_SCORES, depth)
        print(f"depth {depth}: {result}, hit@1={'thermal' in result[:1]}")
