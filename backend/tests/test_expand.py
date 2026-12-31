from app.graph.resolve import Edge
from app.retrieval.expand import neighbor_keys


def test_one_hop_both_directions_and_skips_unknowns():
    edges = [Edge("calls", "a.py", "caller", "b.py", "seed", "resolved", 1),
             Edge("calls", "b.py", "seed", "c.py", "callee", "resolved", 2),
             Edge("calls", "c.py", "callee", "d.py", "two_hops", "resolved", 3),
             Edge("calls", "b.py", "seed", None, "x.y", "unresolved", 4)]
    assert neighbor_keys(edges, {("b.py", "seed")}) == {("a.py", "caller"), ("c.py", "callee")}
