"""python -m app.evaluation.answers REPOSITORY_ID : runs chat on the held-out questions.
Safe to rerun: finished questions are kept and only missing ones are asked."""
import csv
import json
import random
import sys
import time
from pathlib import Path
from fastapi import HTTPException
from app.api.chat import Question, chat
from app.evaluation.metrics import overlaps
from app.evaluation.run import DATASETS

OUT, CLAIMS = Path("/tmp/answers.json"), Path("/tmp/claims.csv")
SETS = ("template_test", "template_test2")
SAMPLE = 30


def summarize(rows: list[dict]) -> dict:
    answerable = [r for r in rows if r["gold"]]
    unanswerable = [r for r in rows if not r["gold"]]
    cited = [(r["sources"][i], r["gold"]) for r in answerable for c in r["claims"] for i in c["evidence"]]
    on_gold = sum(any(overlaps((s["path"], s["start_line"], s["end_line"]), (g["path"], g["start"], g["end"]))
                      for g in gold) for s, gold in cited)
    return {"questions": len(rows),
            "answered_when_answerable": f"{sum(r['answered'] for r in answerable)}/{len(answerable)}",
            "abstained_when_unanswerable": f"{sum(not r['answered'] for r in unanswerable)}/{len(unanswerable)}",
            "citations_on_gold_lines": f"{on_gold}/{len(cited)}",
            "claims_rejected_by_validator": sum(r["rejected_claims"] for r in rows),
            "mean_latency_s": round(sum(r["seconds"] for r in rows) / len(rows), 1) if rows else 0}


def main(repository_id: int) -> None:
    done = {r["id"]: r for r in json.loads(OUT.read_text())["rows"]} if OUT.exists() else {}
    questions = [q for name in SETS for q in json.loads((DATASETS / f"{name}.json").read_text())["questions"]]
    for q in questions:
        if q["id"] in done:
            continue
        start = time.perf_counter()
        try:
            answer = chat(repository_id, Question(question=q["question"]))
        except HTTPException as exc:
            print(q["id"], "FAILED:", exc.detail)
            time.sleep(20)
            continue
        for source in answer["sources"].values():
            source.pop("code")
        done[q["id"]] = {"id": q["id"], "question": q["question"], "gold": q["gold"],
                         "seconds": time.perf_counter() - start, **answer}
        rows = list(done.values())
        OUT.write_text(json.dumps({"summary": summarize(rows), "rows": rows}, indent=1))
        print(q["id"], "answered" if answer["answered"] else "abstained")
        time.sleep(5)  # stay under free rate limits
    if len(done) < len(questions):
        sys.exit(f"{len(questions) - len(done)} questions missing. Run the same command again")
    claims = [(r, c) for r in done.values() for c in r["claims"]]
    with CLAIMS.open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["id", "question", "claim", "status", "cited_code", "supported"])
        for r, c in random.Random(7).sample(claims, min(SAMPLE, len(claims))):
            out.writerow([r["id"], r["question"], c["text"], c["status"],
                          " ".join(r["sources"][i]["url"] for i in c["evidence"]), ""])
    print(json.dumps(summarize(list(done.values())), indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]))
