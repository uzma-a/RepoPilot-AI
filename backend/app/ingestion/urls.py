import re


class IngestError(Exception):
    """Permanent failure with a message that is safe to show the user."""


_URL = re.compile(r"https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?")


def parse_repo_url(url: str) -> tuple[str, str]:
    m = _URL.fullmatch(url.strip())
    if not m or m[2] in {".", ".."}:
        raise IngestError("Use a URL like https://github.com/owner/repository")
    return m[1].lower(), m[2].lower()
