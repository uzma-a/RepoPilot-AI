"""Links references to symbols using imports and scope only. No type inference, nothing executed."""
import posixpath
import re
from dataclasses import dataclass

JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")


@dataclass(frozen=True)
class Edge:
    type: str  # calls | depends | extends | imports
    path: str
    source: str  # qualified name, "" at module level
    target_path: str | None
    target: str
    confidence: str  # resolved | inferred | unresolved
    line: int


def build(files: dict[str, tuple[list, list]]) -> list[Edge]:
    """files maps path -> (symbols, references)."""
    defined = {p: {s.qualified_name for s in symbols} for p, (symbols, _) in files.items()}
    short_names = {s.name for symbols, _ in files.values() for s in symbols}

    def py_module(module: str, importer: str) -> str | None:
        if module.startswith("."):
            dots = len(module) - len(module.lstrip("."))
            base = importer.split("/")[:-dots]
            module = ".".join(base + [m for m in module[dots:].split(".") if m])
        stem = module.replace(".", "/")
        found = [p for p in files for end in (f"{stem}.py", f"{stem}/__init__.py")
                 if p == end or p.endswith("/" + end)]
        if not found:
            return None
        shared = {p: len(posixpath.commonprefix([p, importer])) for p in found}
        best = [p for p in found if shared[p] == max(shared.values())]
        return best[0] if len(best) == 1 else None

    def js_module(spec: str, importer: str) -> str | None:
        if spec.startswith("."):
            stem = posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec))
        elif spec.startswith("@/") and "src/" in importer:  # conventional alias, a guess
            stem = importer[: importer.index("src/") + 4] + spec[2:]
        else:
            return None
        options = [stem] + [stem + e for e in JS_EXT] + [f"{stem}/index{e}" for e in JS_EXT]
        return next((o for o in options if o in files), None)

    # path -> local name -> (file, name inside it or None for a whole module)
    imported: dict[str, dict[str, tuple[str | None, str | None]]] = {}
    exports: dict[str, list[tuple[str, str]]] = {}
    for path, (_, refs) in files.items():
        names = imported[path] = {}
        for ref in (r for r in refs if r.type == "import"):
            text = ref.target
            if path.endswith(".py"):
                if m := re.match(r"from (\S+) import \(?([^)]*)\)?", text):
                    for item in filter(None, (i.strip() for i in m[2].split(","))):
                        name, _, alias = item.partition(" as ")
                        sub = py_module(f"{m[1].rstrip('.')}.{name}" if m[1].strip(".") else m[1] + name, path)
                        names[alias or name] = (sub, None) if sub else (py_module(m[1], path), name)
                elif m := re.match(r"import (\S+)(?: as (\w+))?", text):
                    names[m[2] or m[1]] = (py_module(m[1], path), None)
            elif m := re.search(r"""(?:from\s+)?["']([^"']+)["']""", text):
                target = js_module(m[1], path)
                clause = text[: m.start()].removeprefix("import ").removeprefix("type ")
                if text.startswith("export"):
                    if target:
                        exports.setdefault(path, []).append((target, clause))
                    continue
                if braces := re.search(r"\{(.*)\}", clause):
                    for item in filter(None, (i.strip().removeprefix("type ") for i in braces[1].split(","))):
                        name, _, alias = item.partition(" as ")
                        names[alias or name] = (target, name)
                    clause = clause.replace(braces[0], "")
                if m2 := re.match(r"\s*\*\s+as\s+(\w+)", clause):
                    names[m2[1]] = (target, None)
                elif m2 := re.match(r"\s*([A-Za-z_$][\w$]*)", clause):
                    names[m2[1]] = (target, m2[1])  # default import, assumed to share its name

    def locate(path: str | None, name: str, depth: int = 0) -> str | None:
        """File that defines name, following re-exports."""
        if path is None or depth > 4:
            return None
        if name in defined[path]:
            return path
        if name in imported[path] and imported[path][name][1]:
            return locate(imported[path][name][0], imported[path][name][1], depth + 1)
        return next((f for t, _ in exports.get(path, []) if (f := locate(t, name, depth + 1))), None)

    def resolve(path: str, source: str, target: str) -> tuple[str, str] | None:
        head, _, rest = target.partition(".")
        if head in {"self", "cls", "this"} and rest and "." in source:
            name = f"{source.rsplit('.', 1)[0]}.{rest}"
            return (path, name) if name in defined[path] else None
        for name in ([f"{source}.{target}"] if source else []) + [target]:
            if name in defined[path]:
                return path, name
        for local, (file, original) in imported[path].items():
            if file and (target == local or target.startswith(local + ".")):
                tail = target[len(local) + 1:]
                name = ".".join(filter(None, [original, tail]))
                if name and (found := locate(file, name)):
                    return found, name
        return None

    # FastAPI aliases such as CurrentUser = Annotated[User, Depends(get_current_user)]
    aliases: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for path, (_, refs) in files.items():
        for ref in refs:
            if ref.type == "depends" and ref.source and ref.source not in defined[path]:
                if hit := resolve(path, "", ref.target):
                    aliases.setdefault((path, ref.source), []).append(hit)

    edges: dict[Edge, None] = {}
    for path, (_, refs) in files.items():
        for ref in refs:
            source = ref.source if ref.source in defined[path] else ""
            if ref.type == "annotation":
                origin = (path, ref.target) if (path, ref.target) in aliases else imported[path].get(ref.target)
                for file, name in aliases.get(origin, []):
                    edges[Edge("depends", path, source, file, name, "resolved", ref.line)] = None
            elif ref.type in {"call", "depends", "extends"}:
                kind = "calls" if ref.type == "call" else ref.type
                if hit := resolve(path, source, ref.target):
                    guessed = hit[0] != path and not path.endswith(".py")
                    edges[Edge(kind, path, source, *hit, "inferred" if guessed else "resolved", ref.line)] = None
                elif ref.target.rsplit(".", 1)[-1] in short_names:  # may be ours; say we don't know
                    edges[Edge(kind, path, source, None, ref.target, "unresolved", ref.line)] = None
        for local, (file, original) in imported[path].items():
            if original and (found := locate(file, original)):
                edges[Edge("imports", path, "", found, original, "resolved", 0)] = None
    return list(edges)
