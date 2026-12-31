from app.graph.impact import changed_lines, dependents, route_of
from app.graph.resolve import Edge


def test_walks_back_through_levels_and_ignores_cycles():
    edges = [Edge("calls", "a.py", "b", "a.py", "a", "resolved", 1),
             Edge("calls", "a.py", "c", "a.py", "b", "resolved", 2),
             Edge("calls", "a.py", "a", "a.py", "c", "resolved", 3)]
    got = dependents(edges, [("a.py", "a")], depth=5)
    assert [(u["symbol"], u["depth"]) for u in got] == [("b", 1), ("c", 2)]


def test_route_and_diff():
    src = 'router = APIRouter(prefix="/users")\n@router.get("/me")\ndef me():\n    pass\n'
    assert route_of(src, 2) == "GET /users/me"
    multi = '@router.get(\n    "/x",\n)\ndef x():\n    pass\n'
    assert route_of(multi, 1) == "GET /x"
    diff = "--- a/x.py\n+++ b/x.py\n@@ -4,3 +4,3 @@\n keep\n-old\n+new\n keep\n"
    assert changed_lines(diff) == {"x.py": {5, 6}}
