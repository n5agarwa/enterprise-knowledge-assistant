"""Offline retrieval hit@k benchmark against the seeded local knowledge base."""
import argparse
import json
from pathlib import Path

from app.db import Database
from app.retrieval import Retriever


def evaluate(db_file: str, tenant: str, fixture: str) -> dict:
    cases = json.loads(Path(fixture).read_text(encoding="utf-8"))
    retriever = Retriever(Database(db_file))
    hits = []
    for case in cases:
        sources = retriever.search(tenant, case["question"], top_k=4)
        matched = any(s["filename"] == case["expected_source"] for s in sources)
        hits.append({"question": case["question"], "hit": matched,
                     "retrieved": [s["filename"] for s in sources]})
    return {"metric": "retrieval_hit_at_4", "score": sum(x["hit"] for x in hits) / len(hits)
            if hits else 0.0, "cases": hits}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="data/assistant.db")
    parser.add_argument("--tenant", default="local-demo")
    parser.add_argument("--cases", default="sample_data/evaluation.json")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.db, args.tenant, args.cases), indent=2))
