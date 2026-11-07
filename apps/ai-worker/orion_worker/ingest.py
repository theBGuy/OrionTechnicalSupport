"""Ingest the corpus into Postgres: extract -> chunk (all strategies) -> embed
-> load, as one atomic transaction (the corpus swaps whole or not at all).

The rendered corpus (corpus/rendered + its manifest.yaml) is the only ingest
source; the markdown authoring sources are never read.

Run from the repo root:
    python apps/ai-worker/orion_worker/ingest.py              (defaults assume repo root)
or  python -m orion_worker.ingest --corpus ../../corpus/rendered   (from apps/ai-worker)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from orion_worker.chunking import STRATEGIES, Chunk, chunk_document  # type: ignore
    from orion_worker.extract import extract_document, load_manifest  # type: ignore
    from orion_worker.extract.manifest import MANIFEST_NAME  # type: ignore
    from orion_worker.parse import Document  # type: ignore
else:
    from .chunking import STRATEGIES, Chunk, chunk_document
    from .extract import extract_document, load_manifest
    from .extract.manifest import MANIFEST_NAME
    from .parse import Document

import psycopg
import requests

EMBED_BATCH = 32
REPO_ROOT = Path(__file__).resolve().parents[3]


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
                    authority_level, site_scope, source_path, source_sha256,
                    source_format, source_file)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(d.document_id, d.title, d.document_type, d.product, d.applicable_versions,
                  d.revision, d.effective_date, d.status, d.supersedes, d.superseded_by,
                  d.authority_level, d.site_scope, d.source_path, d.source_sha256,
                  d.source_format, d.source_file)
                 for d in docs],
            )
            cur.executemany(
                """INSERT INTO corpus_sections
                   (section_id, document_id, heading, level, position, page_start, page_end)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                [(s.section_id, d.document_id, s.heading, s.level, s.position,
                  s.page_start, s.page_end)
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
                        embeddings.get((strategy, c.chunk_id)), c.page_start, c.page_end,
                    ))
            cur.executemany(
                """INSERT INTO corpus_chunks
                   (strategy, chunk_id, document_id, section_id, product, versions,
                    document_status, authority, site_scope, header, content,
                    token_count, embedding, page_start, page_end)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector,%s,%s)""",
                rows,
            )
        conn.commit()


def extract_all(corpus_dir: Path) -> list[Document]:
    """Extract every manifest document, printing per-document section counts
    and per-format totals (OCR time shows up under pdf_scanned)."""
    entries = load_manifest(corpus_dir)
    docs: list[Document] = []
    secs_by_format: Counter[str] = Counter()
    for e in entries:
        t = time.time()
        doc = extract_document(e, corpus_dir)
        dt = time.time() - t
        secs_by_format[e.format] += dt
        docs.append(doc)
        print(f"  {doc.document_id:40s} {e.format:11s} {len(doc.sections):3d} sections"
              + (f"  ({dt:.1f}s)" if dt >= 1 else ""))
    counts = Counter(d.source_format for d in docs)
    print("documents by format: " + " / ".join(
        f"{f} {counts[f]} ({secs_by_format[f]:.1f}s)" for f in sorted(counts)))
    return docs


def dump_text(docs: list[Document], out_dir: Path) -> None:
    """One <document_id>.txt per document, for eyeballing extraction."""
    out = out_dir.resolve()
    if out.is_relative_to(REPO_ROOT):
        sys.exit(f"--dump-text: refusing to write inside the repository ({out})")
    out.mkdir(parents=True, exist_ok=True)
    for d in docs:
        parts = [f"# {d.title}  [{d.document_id}, {d.source_format}: {d.source_file}]"]
        for s in d.sections:
            pages = f" pages {s.page_start}-{s.page_end}" if s.page_start is not None else ""
            parts.append(f"{'#' * min(s.level + 1, 6)} {s.heading}  [{s.section_id}{pages}]\n\n{s.text}")
        (out / f"{d.document_id}.txt").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"dumped {len(docs)} documents to {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest the Orion corpus into Postgres.")
    ap.add_argument("--corpus", default="corpus/rendered",
                    help="rendered corpus dir holding manifest.yaml (default corpus/rendered)")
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
    ap.add_argument("--dump-text", metavar="DIR",
                    help="also write one <document_id>.txt per document to DIR (outside the repo)")
    args = ap.parse_args()

    corpus_dir = Path(args.corpus)
    if not corpus_dir.is_dir():
        sys.exit(f"corpus directory not found: {corpus_dir.resolve()}")
    if not (corpus_dir / MANIFEST_NAME).is_file():
        sys.exit(f"{corpus_dir.resolve()}: no {MANIFEST_NAME}. Ingest reads only the rendered "
                 f"corpus (corpus/rendered, produced by tools/corpus-render); markdown sources "
                 f"such as corpus/raw are not an ingest input.")
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]
    unknown = set(strategies) - set(STRATEGIES)
    if unknown:
        sys.exit(f"unknown strategies: {sorted(unknown)} (valid: {STRATEGIES})")

    t0 = time.time()
    docs = extract_all(corpus_dir)
    print(f"extracted {len(docs)} documents, {sum(len(d.sections) for d in docs)} sections "
          f"in {time.time() - t0:.1f}s")
    if args.dump_text:
        dump_text(docs, Path(args.dump_text))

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
