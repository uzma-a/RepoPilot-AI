from app.evaluation.metrics import score


def test_duplicate_chunks_do_not_inflate_recall_or_ndcg():
    gold = [("a.py", 10, 20), ("b.py", 1, 5)]
    got = score([("x.py", 1, 9), ("a.py", 1, 10), ("a.py", 15, 30)], gold, k=3)
    assert got["recall"] == 0.5 and got["mrr"] == 0.5 and got["precision"] == 2 / 3
    assert 0 < got["ndcg"] < 0.5


def test_perfect_ranking():
    assert score([("a.py", 1, 2)], [("a.py", 2, 3)], k=1) == {"recall": 1, "precision": 1, "mrr": 1, "ndcg": 1}
