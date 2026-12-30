import re
from functools import lru_cache
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeChunk, SourceFile
from app.db.session import get_engine

# Question words that say nothing about which code is wanted
STOPWORDS = frozenset("a an and are as at be by do does for from how i in is it of on or that the "
                      "this to what when where which who why with".split())
_WORD = re.compile(r"[A-Za-z0-9_]+")
_PART = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|_|$)|[A-Z]?[a-z]+|\d+|[A-Z]+")


def tokenize(text: str) -> list[str]:
    """validate_user / validateUser -> the full name plus 'validate' and 'user'."""
    tokens = []
    for word in _WORD.findall(text):
        parts = [p.lower() for p in _PART.findall(word)]
        tokens.append(word.lower())
        if len(parts) > 1:
            tokens += parts
    return tokens


@lru_cache(maxsize=4)  # snapshots never change, so a built index stays valid
def build(snapshot_id: int, scheme: str):
    with Session(get_engine()) as db:
        rows = db.execute(select(CodeChunk, SourceFile.path, SourceFile.content)
                          .join(SourceFile, SourceFile.id == CodeChunk.file_id)
                          .where(SourceFile.snapshot_id == snapshot_id, CodeChunk.scheme == scheme)
                          .order_by(CodeChunk.id)).all()
    ids, docs = [], []
    for chunk, path, content in rows:
        body = "\n".join(content.split("\n")[chunk.start_line - 1:chunk.end_line])
        # The baseline gets no path or symbol name, matching what its embeddings see
        header = f"{path} {chunk.symbol} " if scheme == "ast" else ""
        ids.append(chunk.id)
        docs.append(tokenize(header + body))
    return (ids, [set(d) for d in docs], BM25Okapi(docs)) if docs else None


def search(query: str, snapshot_id: int, scheme: str, limit: int) -> list[tuple[int, float]]:
    built, terms = build(snapshot_id, scheme), [t for t in tokenize(query) if t not in STOPWORDS]
    if not built or not terms:
        return []
    ids, vocab, index = built
    scored = [(i, float(s)) for i, s, words in zip(ids, index.get_scores(terms), vocab) if words & set(terms)]
    return sorted(scored, key=lambda x: (-x[1], x[0]))[:limit]
