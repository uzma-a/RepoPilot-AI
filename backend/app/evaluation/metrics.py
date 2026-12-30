import math

Span = tuple[str, int, int]  # path, start line, end line


def overlaps(a: Span, b: Span) -> bool:
    return a[0] == b[0] and a[1] <= b[2] and b[1] <= a[2]


def score(retrieved: list[Span], gold: list[Span], k: int) -> dict[str, float]:
    """A gold span counts once, so overlapping chunks cannot inflate recall or NDCG."""
    covered: set[int] = set()
    relevant, first, dcg = 0, 0, 0.0
    for rank, chunk in enumerate(retrieved[:k], start=1):
        hits = {i for i, g in enumerate(gold) if overlaps(chunk, g)}
        if hits:
            relevant += 1
            first = first or rank
        if hits - covered:
            dcg += 1 / math.log2(rank + 1)
        covered |= hits
    ideal = sum(1 / math.log2(r + 1) for r in range(1, min(len(gold), k) + 1))
    return {"recall": len(covered) / len(gold), "precision": relevant / k,
            "mrr": 1 / first if first else 0.0, "ndcg": dcg / ideal}
