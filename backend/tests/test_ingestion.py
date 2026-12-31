import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import get_engine
from app.ingestion import filters, git
from app.ingestion.urls import IngestError, parse_repo_url
from app.main import app
from app.worker import jobs

client = TestClient(app)


@pytest.fixture
def db():
    command.upgrade(Config("alembic.ini"), "head")
    with get_engine().begin() as c:
        c.execute(text("TRUNCATE repositories, users RESTART IDENTITY CASCADE"))


def make_repo(root):
    root.mkdir()
    (root / "app.py").write_text("def f(): pass\n")
    (root / ".env").write_text("PASSWORD=x\n")
    (root / "leak.py").write_text("KEY='AKIA" + "A" * 16 + "'\n")
    (root / "bin.py").write_bytes(b"\x00\x01")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "a.js").write_text("1")
    (root / "link.py").symlink_to("/etc/passwd")
    git.run_git("init", "-q", cwd=root)
    git.run_git("add", "-Af", cwd=root)


def test_filtering(tmp_path):
    make_repo(tmp_path / "r")
    files, stats = filters.collect_files(tmp_path / "r")
    assert [f["path"] for f in files] == ["app.py"]
    assert stats["skipped"] == {"secret": 2, "binary": 1, "vendored": 1, "link": 1}


@pytest.mark.parametrize("url", [
    "http://github.com/a/b", "https://github.com.evil.com/a/b", "https://user@github.com/a/b",
    "https://github.com/a/..", "https://github.com/a/b/tree/main", "file:///etc", "--upload-pack=x"])
def test_bad_urls(url):
    with pytest.raises(IngestError):
        parse_repo_url(url)


def fake_clone(owner, name, dest):
    make_repo(dest)
    return "a" * 40


def add():
    return client.post("/api/v1/repositories", json={"url": "https://github.com/O/R.git"}).json()


def test_job_flow_and_duplicates(db, monkeypatch):
    monkeypatch.setattr(git, "fetch_meta", lambda *a: {"default_branch": "main"})
    monkeypatch.setattr(git, "clone", fake_clone)
    first = add()
    assert add()["job_id"] == first["job_id"]  # already queued
    assert jobs.run_once() and not jobs.run_once()
    done = client.get(f"/api/v1/jobs/{first['job_id']}").json()
    assert done["status"] == "done"
    found = client.get(f"/api/v1/repositories/{first['repository_id']}/symbols?q=f").json()
    assert [(s["path"], s["qualified_name"]) for s in found] == [("app.py", "f")]
    url = f"/api/v1/repositories/{first['repository_id']}/search"
    hits = client.post(url, json={"query": "def f", "mode": "bm25"}).json()
    assert [h["path"] for h in hits] == ["app.py"]
    assert client.post(url, json={"query": "zebra", "mode": "bm25"}).json() == []
    assert client.post("/api/v1/repositories/999/search", json={"query": "def f"}).status_code == 409
    from app.retrieval import rerank
    monkeypatch.setattr(rerank, "score", lambda q, passages: [1.0] * len(passages))
    for body in ({"mode": "hybrid"}, {"mode": "hybrid", "rerank": True}, {"mode": "dense"}):
        got = client.post(url, json={"query": "def f", **body}).json()
        assert [h["path"] for h in got] == ["app.py"]
    from app.api.search import TEST_PATH
    assert TEST_PATH.search("backend/tests/a.py") and TEST_PATH.search("x/login.spec.ts")
    assert not TEST_PATH.search("backend/app/latest.py")
    assert client.post(url, json={"query": "def f", "include_tests": False}).json()
    from app.llm import provider
    monkeypatch.setattr(provider, "generate_json", lambda *a: ({"sufficient": True, "claims": [
        {"text": "f exists", "status": "confirmed", "evidence": ["E1"]}]}, {}))
    chat_url = f"/api/v1/repositories/{first['repository_id']}/chat"
    answer = client.post(chat_url, json={"question": "what is f"}).json()
    assert answer["sources"]["E1"]["url"].endswith(f"/blob/{'a' * 40}/app.py#L1-L1")
    report = client.post(f"/api/v1/repositories/{first['repository_id']}/impact", json={"symbol": "f"}).json()
    assert report["changed"] == [{"path": "app.py", "symbol": "f"}] and report["direct"] == []
    assert client.get("/api/v1/repositories").json()[0]["name"] == "o/r"
    assert client.post(url, json={"query": "def f", "graph": True}).json()
    second = add()  # same commit again
    jobs.run_once()
    assert client.get(f"/api/v1/jobs/{second['job_id']}").json()["snapshot_id"] == done["snapshot_id"]


def test_retries_then_fails(db, monkeypatch):
    def boom(*a):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(git, "fetch_meta", boom)
    monkeypatch.setattr(jobs.time, "sleep", lambda s: None)
    job = add()
    for _ in range(jobs.MAX_ATTEMPTS):
        assert jobs.run_once()
    got = client.get(f"/api/v1/jobs/{job['job_id']}").json()
    assert got["status"] == "failed" and "secret" not in got["error"]
    assert client.post(f"/api/v1/jobs/{job['job_id']}/retry").json()["status"] == "queued"
