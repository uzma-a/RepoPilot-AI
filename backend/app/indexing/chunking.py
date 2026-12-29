import hashlib
from dataclasses import dataclass
from app.parsers.extract import Symbol

MAX_CHARS = 1500  # stays within the embedding model's 512-token window
OVERLAP = 5


@dataclass(frozen=True)
class Chunk:
    scheme: str
    start_line: int
    end_line: int
    symbol: str
    text: str  # what gets embedded

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def windows(lines: list[str], start: int, end: int, overlap: int = 0):
    """Split 1-based [start, end] on line boundaries into size-limited ranges."""
    while start <= end:
        stop, size = start, len(lines[start - 1])
        while stop < end and size + len(lines[stop]) + 1 <= MAX_CHARS:
            size += len(lines[stop]) + 1
            stop += 1
        yield start, stop
        if stop == end:
            return
        start = max(stop + 1 - overlap, start + 1)


def chunk_file(path: str, content: str, symbols: list[Symbol]) -> list[Chunk]:
    lines = content.split("\n")
    if lines and not lines[-1]:
        lines.pop()
    out: list[Chunk] = []

    def add(scheme: str, start: int, end: int, name: str, overlap: int = 0) -> None:
        for a, b in windows(lines, start, end, overlap):
            body = "\n".join(lines[a - 1:b])[:MAX_CHARS]
            if body.strip():
                header = f"{path}\n{name}\n" if scheme == "ast" else ""
                out.append(Chunk(scheme, a, b, name, header + body))

    if not lines:
        return out
    add("fixed", 1, len(lines), "", OVERLAP)
    cursor = 1
    # Classes are not units: their methods are, and the rest becomes gap chunks
    for s in sorted((s for s in symbols if s.kind != "class"), key=lambda s: (s.start_line, -s.end_line)):
        if s.start_line < cursor:  # nested in, or sharing a line with, the previous unit
            continue
        if s.start_line > cursor:
            add("ast", cursor, s.start_line - 1, "")
        add("ast", s.start_line, min(s.end_line, len(lines)), s.qualified_name)
        cursor = s.end_line + 1
    if cursor <= len(lines):
        add("ast", cursor, len(lines), "")
    return out
