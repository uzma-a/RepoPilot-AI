"""python -m app.evaluation.run REPOSITORY_ID [DATASET] : compares retrieval strategies."""
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.search import Query, search
from app.db.models import Snapshot
from app.db.session import get_engine
from app.evaluation.metrics import score

DATASETS = Path(__file__).parents[2] / "benchmarks/datasets"
CONFIGS = {"baseline_fixed_dense": {"scheme": "fixed", "mode": "dense"},
           "ast_dense": {"mode": "dense"}, "ast_bm25": {"mode": "bm25"},
           "hybrid": {"mode": "hybrid"}, "hybrid_rerank": {"mode": "hybrid", "rerank": True},
           "dense_rerank": {"mode": "dense", "rerank": True},
           "dense_notests": {"mode": "dense", "include_tests": False},
           "bm25_notests": {"mode": "bm25", "include_tests": False},
           "hybrid_notests": {"mode": "hybrid", "include_tests": False},
           "dense_rerank_notests": {"mode": "dense", "rerank": True, "include_tests": False},
           "graph_rerank_notests": {"mode": "dense", "rerank": True, "include_tests": False, "graph": True}}
K = 5


def main(repository_id: int, dataset: str = "template_dev") -> None:
    data = json.loads((DATASETS / f"{dataset}.json").read_text())
    with Session(get_engine()) as db:
        commit = db.scalar(select(Snapshot.commit_sha).filter_by(repository_id=repository_id)
                           .order_by(Snapshot.id.desc()).limit(1))
    if commit != data["commit"]:
        sys.exit(f"Indexed commit {commit} differs from the dataset's {data['commit']}: line numbers would be wrong")
    questions = [q for q in data["questions"] if q["gold"]]
    unverified = sum(not q["verified"] for q in questions)
    report = {"dataset": data["version"], "commit": commit, "k": K, "unverified": unverified,
              "run_at": datetime.now(UTC).isoformat(), "results": {}}
    for name, config in CONFIGS.items():
        search(repository_id, Query(query="warm up", limit=K, **config))  # exclude model loading
        rows = []
        for q in questions:
            start = time.perf_counter()
            hits = search(repository_id, Query(query=q["question"], limit=K, **config))
            elapsed = (time.perf_counter() - start) * 1000
            metrics = score([(h.path, h.start_line, h.end_line) for h in hits],
                            [(g["path"], g["start"], g["end"]) for g in q["gold"]], K)
            rows.append({"id": q["id"], **metrics, "latency_ms": elapsed})
        mean = {m: sum(r[m] for r in rows) / len(rows) for m in rows[0] if m != "id"}
        report["results"][name] = {"mean": mean, "questions": rows}
        print(f"{name:22}" + "  ".join(f"{m}={v:.3f}" if m != "latency_ms" else f"{m}={v:.0f}"
                                       for m, v in mean.items()))
    Path("/tmp/eval.json").write_text(json.dumps(report, indent=1))
    if unverified:
        print(f"PROVISIONAL: {unverified} of {len(questions)} gold answers are not verified")


if __name__ == "__main__":
    main(int(sys.argv[1]), *sys.argv[2:3])
