import json
from pathlib import Path
from fastapi import APIRouter

router = APIRouter()
RESULTS = Path(__file__).parents[2] / "benchmarks/results"


@router.get("/evaluations")
def evaluations() -> list[dict]:
    """Only stored measurements are shown; nothing is computed or filled in here."""
    out = []
    for path in sorted(RESULTS.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError:
            continue
        if "results" in data:
            out.append({"name": path.stem, "k": data["k"], "dataset": data["dataset"],
                        "unverified": data["unverified"],
                        "results": {name: r["mean"] for name, r in data["results"].items()}})
    return out
