import re
import networkx as nx

TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_|\.(spec|test)\.")
ROUTE = re.compile(r"""@\w+\.(get|post|put|patch|delete)\(\s*["']([^"']*)""")
PREFIX = re.compile(r"""APIRouter\([^)]*prefix\s*=\s*["']([^"']+)""")


def dependents(edges, targets: list[tuple[str, str]], depth: int) -> list[dict]:
    """Walks edges backwards from the changed symbols."""
    graph = nx.DiGraph()
    for e in edges:  # module-level statements do not propagate a change
        if e.type != "imports" and e.target_path and e.source:
            graph.add_edge((e.target_path, e.target), (e.path, e.source), confidence=e.confidence)
    seen, frontier, found = set(targets), list(targets), []
    for level in range(1, depth + 1):
        following = []
        for node in frontier:
            for user in sorted(graph.successors(node)) if node in graph else []:
                if user not in seen:
                    seen.add(user)
                    following.append(user)
                    found.append({"path": user[0], "symbol": user[1], "depth": level, "via": node[1],
                                  "confidence": graph[node][user]["confidence"]})
        frontier = following
    return found


def route_of(content: str, start_line: int) -> str | None:
    """Method and path declared on a FastAPI handler. App-level prefixes are not resolved."""
    header = []  # decorators, which may span several lines
    for line in content.split("\n")[start_line - 1:]:
        if re.match(r"\s*(async )?def |\s*class ", line):
            break
        header.append(line)
    else:
        return None
    if m := ROUTE.search("\n".join(header)):
        prefix = PREFIX.search(content)
        return f"{m[1].upper()} {(prefix[1] if prefix else '') + m[2]}"
    return None


def changed_lines(diff: str) -> dict[str, set[int]]:
    """Old-side line numbers touched by a unified diff (the indexed version is the old one)."""
    changes: dict[str, set[int]] = {}
    path, old, inside = None, 0, False
    for line in diff.splitlines():
        if line.startswith("diff "):
            inside = False
        elif not inside and line.startswith("--- "):
            path = line[4:].split("\t")[0].removeprefix("a/")
        elif m := re.match(r"@@ -(\d+)", line):
            old, inside = int(m[1]), True
        elif inside and path:
            if line.startswith(("-", "+")):
                changes.setdefault(path, set()).add(old)
            if not line.startswith(("+", "\\")):
                old += 1
    return changes
