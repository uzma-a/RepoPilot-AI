from app.indexing.chunking import MAX_CHARS, chunk_file
from app.parsers.extract import parse


def test_ast_chunks_follow_symbols_and_cover_every_line():
    src = "import os\n\nclass A:\n    x = 1\n\n    def f(self):\n        return 1\n\n" + "y = 2\n" * 600
    chunks = chunk_file("a.py", src, parse("a.py", src)[0])
    ast = [c for c in chunks if c.scheme == "ast"]
    assert ("A.f", 6, 7) in [(c.symbol, c.start_line, c.end_line) for c in ast]
    covered = {n for c in ast for n in range(c.start_line, c.end_line + 1)}
    assert {n for n, line in enumerate(src.split("\n"), 1) if line.strip()} <= covered
    assert all(len(c.text) <= MAX_CHARS + 20 for c in chunks)
