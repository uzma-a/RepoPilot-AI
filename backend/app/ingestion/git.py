import os
import subprocess
from pathlib import Path
import httpx
from app.core.config import get_settings
from app.ingestion.urls import IngestError


def fetch_meta(owner: str, name: str) -> dict:
    token = get_settings().github_token
    r = httpx.get(f"https://api.github.com/repos/{owner}/{name}", timeout=15, follow_redirects=True,
                  headers={"Authorization": f"Bearer {token}"} if token else {})
    if r.status_code == 404:
        raise IngestError("Repository not found, or it is private")
    r.raise_for_status()  # rate limits and server errors are retried
    data = r.json()
    if data["private"]:
        raise IngestError("Private repositories are not supported")
    if data["size"] > get_settings().max_repo_kb:
        raise IngestError("Repository exceeds the size limit")
    return {"default_branch": data["default_branch"]}


def run_git(*args: str, cwd: Path | None = None) -> str:
    env = {"PATH": os.environ["PATH"], "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, timeout=180,
                          capture_output=True, text=True, errors="replace").stdout


def clone(owner: str, name: str, dest: Path) -> str:
    """Shallow clone without submodules or hooks. Returns the commit SHA."""
    run_git("-c", f"core.hooksPath={os.devnull}", "-c", "protocol.allow=never",
            "-c", "protocol.https.allow=always", "clone", "--depth", "1", "--no-tags",
            "--", f"https://github.com/{owner}/{name}.git", str(dest))
    return run_git("rev-parse", "HEAD", cwd=dest).strip()
