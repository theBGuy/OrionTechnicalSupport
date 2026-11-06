"""Ingest the corpus into Postgres: parse -> chunk (all strategies) -> embed
-> load, as one atomic transaction (the corpus swaps whole or not at all).

Run from the repo root:
    python -m orion_worker.ingest --corpus ../../corpus/raw   (from apps/ai-worker)
or  python apps/ai-worker/orion_worker/ingest.py              (defaults assume repo root)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from orion_worker.chunking import STRATEGIES, Chunk, chunk_document  # type: ignore
    from orion_worker.parse import Document, parse_corpus  # type: ignore
else:
    from .chunking import STRATEGIES, Chunk, chunk_document
    from .parse import Document, parse_corpus

import psycopg
import requests

EMBED_BATCH = 32


def embed_texts(base_url: str, model: str, texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), EMBED_BATCH):
        batch = texts[i:i + EMBED_BATCH]
        r = requests.post(
            f"{base_url}/embeddings",
            json={"model": model, "input": batch},
            timeout=300,
        )
        r.raise_for_status()
        data = r.json()["data"]
        if len(data) != len(batch):
            raise RuntimeError(f"embeddings: {len(data)} vectors for {len(batch)} inputs")
        by_index = sorted(data, key=lambda d: d["index"])
        out.extend(d["embedding"] for d in by_index)
    return out


def vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{v:.8g}" for v in vec) + "]"


def load(db_url: str, docs: list[Document], chunks_by_strategy: dict[str, list[Chunk]],
         embeddings: dict[tuple[str, str], str]) -> None:
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE corpus_chunks, corpus_sections, corpus_documents")
            cur.executemany(
                """INSERT INTO corpus_documents
                   (document_id, title, document_type, product, applicable_versions,
                    revision, effective_date, status, supersedes, superseded_by,
                    authority_level, site_scope, source_path, source_sha256)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(d.document_id, d.title, d.document_type, d.product, d.applicable_versions,
                  d.revision, d.effective_date, d.status, d.supersedes, d.superseded_by,
                  d.authority_level, d.site_scope, d.source_path, d.source_sha256)
                 for d in docs],
            )
            cur.executemany(
                """INSERT INTO corpus_sections (section_id, document_id, heading, level, position)
                   VALUES (%s,%s,%s,%s,%s)""",
                [(s.section_id, d.document_id, s.heading, s.level, s.position)
                 for d in docs for s in d.sections],
            )
            doc_by_id = {d.document_id: d for d in docs}
            rows = []
            for strategy, chunks in chunks_by_strategy.items():
                for c in chunks:
                    d = doc_by_id[c.document_id]
                    rows.append((
                        strategy, c.chunk_id, c.document_id, c.section_id,
                        d.product, d.applicable_versions, d.status, d.authority_level,
                        d.site_scope, c.header, c.content, c.token_count,
                        embeddings.get((strategy, c.chunk_id)),
                    ))
            cur.executemany(
                """INSERT INTO corpus_chunks
                   (strategy, chunk_id, document_id, section_id, product, versions,
                    document_status, authority, site_scope, header, content,
                    token_count, embedding)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                rows,
            )
        conn.commit()


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest the Orion corpus into Postgres.")
    ap.add_argument("--corpus", default="corpus/raw")
    ap.add_argument("--db", default=os.environ.get(
        "ORION_DB_URL", "postgres://orion:orion@localhost:5433/orion"))
    ap.add_argument("--ai-base", default=os.environ.get(
        "ORION_AI_BASE_URL", "http://192.168.1.168:11434/v1"))
    ap.add_argument("--model", default=os.environ.get("ORION_EMBED_MODEL", "nomic-embed-text"))
    ap.add_argument("--doc-prefix", default=os.environ.get(
        "ORION_EMBED_DOC_PREFIX", "search_document: "))
    ap.add_argument("--strategies", default=",".join(STRATEGIES))
    ap.add_argument("--skip-embed", action="store_true",
                    help="load without embeddings (lexical-only debugging)")
    args = ap.parse_args()

    corpus_dir = Path(args.corpus)
    if not corpus_dir.is_dir():
        sys.exit(f"corpus directory not found: {corpus_dir.resolve()}")
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]
    unknown = set(strategies) - set(STRATEGIES)
    if unknown:
        sys.exit(f"unknown strategies: {sorted(unknown)} (valid: {STRATEGIES})")

    t0 = time.time()
    docs = parse_corpus(corpus_dir)
    print(f"parsed {len(docs)} documents, {sum(len(d.sections) for d in docs)} sections")

    chunks_by_strategy: dict[str, list[Chunk]] = {}
    for strategy in strategies:
        chunks = [c for d in docs for c in chunk_document(d, strategy)]
        chunks_by_strategy[strategy] = chunks
        toks = [c.token_count for c in chunks]
        print(f"  {strategy:8s}: {len(chunks)} chunks "
              f"(tokens min {min(toks)} / median {sorted(toks)[len(toks)//2]} / max {max(toks)})")

    embeddings: dict[tuple[str, str], str] = {}
    if not args.skip_embed:
        te = time.time()
        for strategy, chunks in chunks_by_strategy.items():
            texts = [f"{args.doc_prefix}{c.header}\n{c.content}" for c in chunks]
            vecs = embed_texts(args.ai_base, args.model, texts)
            for c, v in zip(chunks, vecs):
                embeddings[(strategy, c.chunk_id)] = vector_literal(v)
        print(f"embedded {len(embeddings)} chunks with {args.model} "
              f"in {time.time() - te:.1f}s")

    load(args.db, docs, chunks_by_strategy, embeddings)
    print(f"loaded into {args.db.split('@')[-1]} in {time.time() - t0:.1f}s total")


if __name__ == "__main__":
    main()
