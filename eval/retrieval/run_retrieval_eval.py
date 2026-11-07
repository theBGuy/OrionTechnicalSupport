"""Retrieval evaluation (Phase 3): run every eval question with expected or
forbidden sources through the REAL search pipeline (the orion CLI's --json
output; never a reimplementation of its SQL) and score document-level
Recall@1/5/10, MRR, obsolete/unapproved/forbidden-source rates, and site
leakage. Generation quality must never hide retrieval failure, so this runs
without any LLM.

Usage (from the repo root, with Postgres up and the corpus ingested):
    apps/ai-worker/.venv/Scripts/python eval/retrieval/run_retrieval_eval.py \
        [--strategies fixed,section,semantic] [--questions eval/questions.jsonl] \
        [--orion apps/api/orion.exe] [--out eval/baselines]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

TOP_K = 10          # document-level cutoff for recall and rate metrics
FETCH_CHUNKS = 40   # full fused set from the pipeline


def run_search(orion: str, query: str, site: str | None, strategy: str, rerank: bool = False) -> list[dict]:
    """Returns the document-level ranking: unique documents in fused chunk order."""
    cmd = [orion, "search", query, "--strategy", strategy, "--k", str(FETCH_CHUNKS), "--json"]
    if site:
        cmd += ["--site", site]
    if rerank:
        cmd += ["--rerank"]
    # encoding pinned: orion.exe emits UTF-8; text=True would use cp1252 here.
    proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"orion search failed for {query!r}: {proc.stderr.strip()}")
    results = json.loads(proc.stdout)["results"]
    docs: list[dict] = []
    seen: set[str] = set()
    for r in results:
        h = r["hit"]
        if h["document_id"] in seen:
            continue
        seen.add(h["document_id"])
        docs.append({
            "document_id": h["document_id"],
            "status": h["status"],
            "authority": h["authority"],
            "site_scope": h["site_scope"],
            "rank": len(docs) + 1,
        })
    return docs


def hit_rank(docs: list[dict], sources: list[str], mode: str) -> int | None:
    """Rank at which the expectation is satisfied; None = miss."""
    ranks = {d["document_id"]: d["rank"] for d in docs}
    found = [ranks[s] for s in sources if s in ranks]
    if mode == "all":
        return max(found) if len(found) == len(sources) else None
    return min(found) if found else None


def evaluate(questions: list[dict], orion: str, strategy: str, rerank: bool = False) -> dict:
    per_q = []
    for q in questions:
        exp = q["expected"]
        scored = bool(exp.get("sources"))
        forbidden = exp.get("forbidden_sources") or []
        if not scored and not forbidden:
            continue  # pure abstention question: no retrieval expectation
        site = q.get("context", {}).get("site")
        docs = run_search(orion, q["question"], site, strategy, rerank)
        top = [d for d in docs if d["rank"] <= TOP_K]

        rec = {
            "id": q["id"],
            "category": q["category"],
            "severity": q.get("severity", "normal"),
            "scored": scored,
            "top_docs": [d["document_id"] for d in top],
        }
        if scored:
            r = hit_rank(docs, exp["sources"], exp.get("sources_mode", "any"))
            rec.update({
                "hit_rank": r,
                "recall@1": bool(r and r <= 1),
                "recall@5": bool(r and r <= 5),
                "recall@10": bool(r and r <= TOP_K),
                "rr": (1.0 / r) if r else 0.0,
            })
        rec["forbidden_hits"] = sorted({d["document_id"] for d in top} & set(forbidden))
        rec["obsolete_hits"] = [d["document_id"] for d in top if d["status"] == "superseded"]
        rec["unapproved_hits"] = [d["document_id"] for d in top if d["status"] == "unapproved"]
        rec["leakage_hits"] = [d["document_id"] for d in top
                               if d["site_scope"] not in ("COMMON", site)]
        per_q.append(rec)

    scored_qs = [r for r in per_q if r["scored"]]
    n = len(scored_qs)
    summary = {
        "strategy": strategy,
        "questions_scored": n,
        "questions_checked": len(per_q),
        "recall@1": sum(r["recall@1"] for r in scored_qs) / n,
        "recall@5": sum(r["recall@5"] for r in scored_qs) / n,
        "recall@10": sum(r["recall@10"] for r in scored_qs) / n,
        "mrr": statistics.mean(r["rr"] for r in scored_qs),
        "forbidden_source_questions": sum(bool(r["forbidden_hits"]) for r in per_q),
        "obsolete_source_questions": sum(bool(r["obsolete_hits"]) for r in per_q),
        "unapproved_source_questions": sum(bool(r["unapproved_hits"]) for r in per_q),
        "site_leakage_questions": sum(bool(r["leakage_hits"]) for r in per_q),
    }
    by_cat: dict[str, dict] = {}
    for cat in sorted({r["category"] for r in scored_qs}):
        rs = [r for r in scored_qs if r["category"] == cat]
        by_cat[cat] = {
            "n": len(rs),
            "recall@10": sum(r["recall@10"] for r in rs) / len(rs),
            "mrr": statistics.mean(r["rr"] for r in rs),
            "misses": [r["id"] for r in rs if not r["recall@10"]],
        }
    return {"summary": summary, "by_category": by_cat, "questions": per_q}


def render_markdown(reports: list[dict], meta: dict) -> str:
    lines = [
        "# Retrieval baseline report", "",
        f"Generated {meta['generated']} | corpus: {meta['documents']} documents | "
        f"embed model: {meta['embed_model']} | reranker: {meta.get('reranker') or 'none'}", "",
        "Document-level metrics at top-10 over the fused (RRF k=60) ranking.", "",
        "| Strategy | Scored Qs | R@1 | R@5 | R@10 | MRR | Forbidden | Obsolete | Unapproved | Leakage |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for rep in reports:
        s = rep["summary"]
        lines.append(
            f"| {s['strategy']} | {s['questions_scored']} | {s['recall@1']:.2f} | "
            f"{s['recall@5']:.2f} | {s['recall@10']:.2f} | {s['mrr']:.3f} | "
            f"{s['forbidden_source_questions']} | {s['obsolete_source_questions']} | "
            f"{s['unapproved_source_questions']} | {s['site_leakage_questions']} |")
    for rep in reports:
        s = rep["summary"]
        lines += ["", f"## {s['strategy']} — per category", "",
                  "| Category | n | R@10 | MRR | Misses |", "|---|---|---|---|---|"]
        for cat, c in rep["by_category"].items():
            misses = ", ".join(c["misses"]) if c["misses"] else "—"
            lines.append(f"| {cat} | {c['n']} | {c['recall@10']:.2f} | {c['mrr']:.3f} | {misses} |")
    lines += ["", "Forbidden/obsolete/unapproved counts are questions whose top-10 contained "
              "such a document — expected to be nonzero until Phase 7 adds eligibility gating; "
              "site leakage must be zero at every phase.", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="eval/questions.jsonl")
    ap.add_argument("--orion", default="apps/api/orion.exe")
    ap.add_argument("--strategies", default="fixed,section,semantic")
    ap.add_argument("--out", default="eval/baselines")
    ap.add_argument("--embed-model", default="nomic-embed-text")
    ap.add_argument("--rerank", action="store_true",
                    help="apply the LLM reranker (Phase 4 comparison run)")
    ap.add_argument("--phase", default="baseline", choices=("baseline", "after_update"),
                    help="after_update swaps in expected_after_update where a record has one")
    args = ap.parse_args()

    args.orion = str(Path(args.orion).resolve())  # CreateProcess needs a real Windows path
    questions = [json.loads(l) for l in Path(args.questions).read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.phase == "after_update":
        for q in questions:
            if "expected_after_update" in q:
                q["expected"] = q["expected_after_update"]
    # Authorization records only mean something run as their user, and this
    # harness searches unrestricted; the generation harness scores them.
    skipped = sum(1 for q in questions if q.get("as_user"))
    questions = [q for q in questions if not q.get("as_user")]
    print(f"skipped {skipped} authorization records (as_user)", flush=True)
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]

    reports = []
    for strategy in strategies:
        print(f"evaluating strategy {strategy} ...", flush=True)
        reports.append(evaluate(questions, args.orion, strategy, args.rerank))
        s = reports[-1]["summary"]
        print(f"  R@10 {s['recall@10']:.2f}  MRR {s['mrr']:.3f}  "
              f"(forbidden {s['forbidden_source_questions']}, leakage {s['site_leakage_questions']})")

    meta = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "documents": 53,
        "embed_model": args.embed_model,
        "reranker": (os.environ.get("ORION_RERANK_MODEL", "gpt-oss:latest") if args.rerank else None),
        "questions_file": args.questions,
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    name = f"retrieval-{stamp}" + ("-rerank" if args.rerank else "") + \
        ("-after-update" if args.phase == "after_update" else "")
    meta["phase"] = args.phase
    (out_dir / f"{name}.json").write_text(
        json.dumps({"meta": meta, "reports": reports}, indent=2), encoding="utf-8")
    (out_dir / f"{name}.md").write_text(render_markdown(reports, meta), encoding="utf-8")
    print(f"wrote {out_dir}/{name}.json and .md")


if __name__ == "__main__":
    sys.exit(main())
