from app.graph.resolve import build
from app.parsers.extract import parse

FILES = {
    "app/deps.py": "def get_user(): pass\nCurrentUser = Annotated[User, Depends(get_user)]\n",
    "app/crud.py": "def authenticate(): pass\n",
    "app/api.py": '''from app import crud
from app.deps import CurrentUser, get_user

@router.get("/x", dependencies=[Depends(get_user)])
def guarded(): crud.authenticate()

def me(user: CurrentUser): session.authenticate()
''',
}


def test_calls_dependencies_and_unknowns():
    edges = build({p: parse(p, c)[:2] for p, c in FILES.items()})
    got = {(e.type, e.source, e.target, e.confidence) for e in edges}
    assert ("calls", "guarded", "authenticate", "resolved") in got
    assert ("depends", "guarded", "get_user", "resolved") in got  # from the decorator
    assert ("depends", "me", "get_user", "resolved") in got  # through the alias
    assert ("calls", "me", "session.authenticate", "unresolved") in got  # never guessed
