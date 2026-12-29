from app.parsers.extract import parse

PY = '''from app import db

class Service(Base):
    @router.get("/x")
    async def get(self):
        return db.load()
'''
TSX = '''import { api } from "./api"

export const Page = () => {
  const load = async () => api.fetch()
  return <Button onClick={load} />
}
'''


def symbols(path, src):
    return [(s.kind, s.qualified_name, s.start_line, s.end_line) for s in parse(path, src)[0]]


def refs(path, src):
    return {(r.type, r.target, r.source) for r in parse(path, src)[1]}


def test_python():
    assert symbols("a.py", PY) == [("class", "Service", 3, 6), ("method", "Service.get", 4, 6)]
    assert {("extends", "Base", "Service"), ("call", "db.load", "Service.get"),
            ("import", "from app import db", "")} <= refs("a.py", PY)


def test_tsx():
    assert symbols("a.tsx", TSX) == [("function", "Page", 3, 6), ("function", "Page.load", 4, 4)]
    assert {("call", "api.fetch", "Page.load"), ("call", "Button", "Page")} <= refs("a.tsx", TSX)


def test_broken_code_is_flagged_not_fatal():
    found, _, had_errors = parse("a.py", "def ok():\n    pass\n\ndef (:\n")
    assert had_errors and found[0].name == "ok"
