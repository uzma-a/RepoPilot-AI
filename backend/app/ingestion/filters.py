import hashlib
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from app.ingestion.git import run_git
from app.ingestion.urls import IngestError

LANGUAGES = {".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
             ".cjs": "javascript", ".ts": "typescript", ".tsx": "typescript"}
SKIP_DIRS = {"node_modules", "vendor", "dist", "build", ".next", "coverage", "__pycache__",
             ".venv", "venv", ".git"}
SECRET_NAME = re.compile(r"^(\.env.*|id_rsa.*|.*\.(pem|key|p12|pfx)|credentials.*|secrets?\..*)$", re.I)
SECRET_TEXT = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36}"
                         r"|\bAIza[0-9A-Za-z_-]{35}|\bsk-[A-Za-z0-9_-]{32,}")
MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_BYTES = 500_000, 5_000, 30_000_000


def collect_files(root: Path) -> tuple[list[dict], dict]:
    files, skipped, total = [], Counter(), 0
    for entry in run_git("ls-files", "-s", "-z", cwd=root).split("\0"):
        if not entry:
            continue
        meta, rel = entry.split("\t", 1)
        path, full = PurePosixPath(rel), root / rel
        if not meta.startswith("100"):  # symlinks (120000) and submodules (160000)
            skipped["link"] += 1
        elif SKIP_DIRS & set(path.parts[:-1]):
            skipped["vendored"] += 1
        elif SECRET_NAME.match(path.name):
            skipped["secret"] += 1
        elif path.suffix.lower() not in LANGUAGES or path.name.endswith(".min.js"):
            skipped["unsupported"] += 1
        elif not full.resolve().is_relative_to(root.resolve()):
            skipped["link"] += 1
        elif full.stat().st_size > MAX_FILE_BYTES:
            skipped["too_large"] += 1
        else:
            raw = full.read_bytes()
            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                content = "\0"
            if "\0" in content:
                skipped["binary"] += 1
            elif SECRET_TEXT.search(content):
                skipped["secret"] += 1
            else:
                total += len(raw)
                files.append({"path": rel, "language": LANGUAGES[path.suffix.lower()], "size": len(raw),
                              "content": content, "content_hash": hashlib.sha256(raw).hexdigest()})
                if len(files) > MAX_FILES or total > MAX_TOTAL_BYTES:
                    raise IngestError("Repository has too much source code to index")
    stats = {"files": len(files), "bytes": total, "skipped": dict(skipped),
             "languages": dict(Counter(f["language"] for f in files))}
    return files, stats
