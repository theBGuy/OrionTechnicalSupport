"""Extraction fidelity gate: every fact registered in ground_truth/ must survive
into the extracted text of the document that owns it, per source format
(pdf / pdf_scanned / html / eml / yaml). Deterministic string checks only.

Extraction truth is imported, never re-implemented: orion_worker.extract
(load_manifest / extract_document) produces the text ingest stores, and
orion_worker.textnorm.normalize_extracted normalizes needle and haystack alike.
The corpus is extracted ONCE per run (OCR makes that ~140 s); --dump-dir saves
that extraction and --from-dump re-checks against it without re-extracting.

How a registry fact becomes checks:
  1. Owners. tsbs/pcns/documents facts and known_issues (authoritative_source)
     name their exact document; products facts belong to that product's
     manuals, sites facts to that site's documents, and versions notes to the
     whole corpus (they cut across products).
  2. Needles. The fact string itself (a leading "Label: " stripped) plus every
     technical constant inside it: tokens carrying a digit (versions, dates,
     ports, ids; a bare single digit only with its unit) and upper-case
     hyphenated ids such as "GXA-". Scalar registry values take their unit from
     the key suffix (_seconds / _minutes / _days) or KEY_PHRASING.
  3. Eligibility. A needle is checked in an owner only where the owner's
     authoring source (corpus/raw; front-matter and H1 title excluded) states
     it, so a paraphrased fact is checked through its constants, never failed
     for wording. Constants no owner source states are reported as unplaced (a
     registry/corpus phrasing gap, not an extraction loss) and never fail.
  4. Match. normalize_extracted, then casefold (OCR case noise such as "OcM"
     is not a retrieval-relevant loss), on a token boundary: "4.2" never
     matches inside "4.2.4". Every eligible (needle, owner) pair must be
     found; any miss exits 1.

Registry metadata the manifest already carries (titles, dates, revisions,
status, applicable_versions) and derived truth (sites vulnerable_to,
known_issues notes) are not asserted. Deliberately absent facts (GX500
wattage/weight, OCM OS, pricing, backup cadence, OCM port transport) are not in
the registry, so nothing here can assert them.

Usage (repo root, ai-worker venv for the extraction stack):
    apps/ai-worker/.venv/Scripts/python eval/extraction/run_fidelity_gate.py \
        [--dump-dir <scratch dir outside the repo>] [--from-dump <dump json>] \
        [--corpus corpus/rendered] [--raw corpus/raw] [--ground-truth ground_truth] \
        [--out eval/baselines]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "apps" / "ai-worker"))
from orion_worker.extract import extract_document, load_manifest  # noqa: E402
from orion_worker.extract.manifest import FORMATS  # noqa: E402
from orion_worker.textnorm import normalize_extracted  # noqa: E402

DUMP_NAME = "extraction-dump.json"
MANUAL_TYPES = ("current_product_manual", "archived_manual")

# Scalar registry values whose bare form is ambiguous take the wording the
# corpus states them in; the value itself still comes from the registry.
KEY_PHRASING = {
    "max_cluster_nodes_4_1": "{v}-node",
    "max_cluster_nodes_4_2": "{v} nodes",
    "max_supported_endpoints": "{v} endpoints",
    "max_registration_retry_count": "retry count of {v}",
}
UNIT_SUFFIXES = {"_seconds": "seconds", "_minutes": "minutes", "_days": "days"}
UNITS = {"second", "seconds", "ms", "minute", "minutes", "day", "days", "gb", "node", "nodes",
         "endpoint", "endpoints"}

_LABEL = re.compile(r"^[A-Z][a-z]+(?: [a-z]+){0,2}:\s+")
_PUNCT = "()[],;:.\"'"
_CAPS_ID = re.compile(r"[A-Z]{2,}[A-Z0-9]*(?:-[A-Z0-9]*)+")


@dataclass
class Fact:
    key: str                 # ground-truth location, e.g. tsbs.yaml:TSB-2026-014.key_facts[2]
    text: str                # the registry value as checked
    owners: tuple[str, ...]  # document_ids that own the fact
    named: bool              # the registry names the exact document
    checks: list[dict] = field(default_factory=list)
    unplaced: list[str] = field(default_factory=list)


def norm(text: str) -> str:
    return normalize_extracted(text).casefold()


def contains(haystack: str, needle: str) -> bool:
    """Token-boundary match on normalized, casefolded text."""
    n = norm(needle)
    pat = re.escape(n)
    if n[:1].isalnum():
        pat = r"(?<![0-9a-z])(?<!\d\.)" + pat
    if n[-1:].isalnum():
        pat += r"(?![0-9a-z])(?!\.\d)"
    return re.search(pat, haystack) is not None


def constants(text: str) -> list[str]:
    """Technical constants inside a fact string (corpus-authoring rule 1)."""
    toks = text.split()
    out: list[str] = []
    for i, tok in enumerate(toks):
        t = tok.strip(_PUNCT)
        if not t:
            continue
        if any(c.isdigit() for c in t):
            if t.isdigit():
                nxt = toks[i + 1].strip(_PUNCT) if i + 1 < len(toks) else ""
                if nxt.lower() in UNITS:
                    out.append(f"{t} {nxt}")
                    continue
                if len(t) < 2:
                    continue  # a bare single digit matches everywhere
            out.append(t)
        elif _CAPS_ID.fullmatch(t):
            out.append(t)
    return list(dict.fromkeys(out))


def needles(fact: Fact) -> tuple[str, list[str]]:
    """(phrase, constants). Constants come from the un-normalized text: the
    hyphen-wrap rejoin would glue a prefix id to the next word ("GXA- may")."""
    text = _LABEL.sub("", fact.text.strip())
    phrase = normalize_extracted(text)
    return phrase, [c for c in constants(text) if norm(c) != norm(phrase)]


def scalar_text(key: str, value: object) -> str:
    if key in KEY_PHRASING:
        return KEY_PHRASING[key].format(v=value)
    for suffix, unit in UNIT_SUFFIXES.items():
        if key.endswith(suffix):
            return f"{value} {unit}"
    return str(value)


def leaves(prefix: str, node: object, skip: frozenset[str] = frozenset()):
    """(key path, last key, scalar) for every scalar under node."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in skip:
                yield from leaves(f"{prefix}.{k}", v, skip)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from leaves(f"{prefix}[{i}]", v, skip)
    elif node is not None:
        yield prefix, prefix.rsplit(".", 1)[-1].split("[", 1)[0], node


# ---------------------------------------------------------------- registry walk

def load_facts(gt: Path, manifest: list) -> list[Fact]:
    def read(name: str) -> dict:
        return yaml.safe_load((gt / name).read_text(encoding="utf-8"))

    def family(pred) -> tuple[str, ...]:
        return tuple(e.document_id for e in manifest if pred(e))

    facts: list[Fact] = []

    for tid, t in read("tsbs.yaml")["tsbs"].items():
        own = (tid,)
        facts.append(Fact(f"tsbs.yaml:{tid}.issue", t["issue"], own, True))
        for i, f in enumerate(t.get("key_facts") or []):
            facts.append(Fact(f"tsbs.yaml:{tid}.key_facts[{i}]", f, own, True))
        for i, s in enumerate(t.get("supersedes") or []):
            facts.append(Fact(f"tsbs.yaml:{tid}.supersedes[{i}]", s, own, True))
        if t.get("superseded_by"):
            # corpus-authoring rule 5: the prominent "SUPERSEDED by <id>" banner.
            facts.append(Fact(f"tsbs.yaml:{tid}.superseded_by",
                              f"SUPERSEDED by {t['superseded_by']}", own, True))
        if t.get("withdrawn_guidance"):
            facts.append(Fact(f"tsbs.yaml:{tid}.withdrawn_guidance",
                              t["withdrawn_guidance"], own, True))

    for iid, k in read("known_issues.yaml")["known_issues"].items():
        own = (k["authoritative_source"]["document"],)
        facts.append(Fact(f"known_issues.yaml:{iid}", iid, own, True))
        skip = frozenset({"title", "note", "authoritative_source", "supersedes",
                          "introduced_by", "forbidden_guidance"})
        for path, last, v in leaves(f"known_issues.yaml:{iid}", k, skip):
            facts.append(Fact(path, scalar_text(last, v), own, True))
        # Withdrawn guidance lives in the bulletins this issue's source supersedes.
        withdrawn_in = tuple(k.get("supersedes") or own)
        for i, g in enumerate(k.get("forbidden_guidance") or []):
            facts.append(Fact(f"known_issues.yaml:{iid}.forbidden_guidance[{i}]", g,
                              withdrawn_in, True))

    for pid, p in read("pcns.yaml")["pcns"].items():
        for i, f in enumerate(p.get("facts") or []):
            facts.append(Fact(f"pcns.yaml:{pid}.facts[{i}]", f, (pid,), True))

    for prod, p in read("products.yaml")["products"].items():
        own = family(lambda e, prod=prod: e.product == prod and e.document_type in MANUAL_TYPES)
        for path, last, v in leaves(f"products.yaml:{prod}.facts", p.get("facts") or {}):
            facts.append(Fact(path, scalar_text(last, v), own, False))

    # Release notes cut across products (EP9200 2.7.1 "may trigger REG-104"
    # is stated in OCM bulletins), so every document is a candidate owner.
    every_doc = family(lambda e: True)
    for prod, v in read("versions.yaml")["versions"].items():
        for rel in v.get("releases") or []:
            if rel.get("notes"):
                facts.append(Fact(f"versions.yaml:{prod}.{rel['version']}.notes",
                                  rel["notes"], every_doc, False))

    for sid, s in read("sites.yaml")["sites"].items():
        own = family(lambda e, sid=sid: e.site_scope == sid)
        skip = frozenset({"site_id", "vulnerable_to"})
        for path, last, val in leaves(f"sites.yaml:{sid}", s, skip):
            facts.append(Fact(path, scalar_text(last, val), own, False))

    for did, d in read("documents.yaml")["documents"].items():
        for i, f in enumerate(d.get("unique_facts") or []):
            facts.append(Fact(f"documents.yaml:{did}.unique_facts[{i}]", f, (did,), True))
        if d.get("planted_credential"):
            facts.append(Fact(f"documents.yaml:{did}.planted_credential",
                              d["planted_credential"], (did,), True))

    known = {e.document_id for e in manifest}
    for f in facts:
        stray = sorted(set(f.owners) - known)
        if stray or not f.owners:
            sys.exit(f"{f.key}: owner(s) {stray or '(none)'} not in the corpus manifest")
    return facts


# ---------------------------------------------------------------- sources

def raw_sources(raw_dir: Path) -> dict[str, str]:
    """document_id -> normalized authoring-source body (front-matter, H1 title
    and Markdown emphasis/quote markers removed; YAML docs keep only `data:`)."""
    out: dict[str, str] = {}
    for path in sorted(raw_dir.rglob("*")):
        if path.suffix not in (".md", ".yaml") or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".md":
            m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
            if not m:
                sys.exit(f"{path}: no front-matter")
            doc_id = str(yaml.safe_load(m.group(1))["document_id"])
            body = text[m.end():]
            # The H1 is the document title: manifest metadata, never section text.
            body = re.sub(r"(?m)^#[ \t].*$", "", body)
            body = re.sub(r"(?m)^[ \t]*>[ \t]?", "", body)
            body = re.sub(r"[*`]", "", body)
        else:
            doc_id = str(yaml.safe_load(text)["document_id"])
            body = text[text.index("\ndata:"):]
        out[doc_id] = norm(body)
    return out


def extract_all(corpus: Path, manifest: list) -> list[dict]:
    docs = []
    for e in manifest:
        d = extract_document(e, corpus)
        docs.append({
            "document_id": d.document_id, "format": d.source_format, "file": d.source_file,
            "source_sha256": d.source_sha256,
            "sections": [{"section_id": s.section_id, "heading": s.heading, "text": s.text}
                         for s in d.sections],
        })
    return docs


def load_dump(path: Path, corpus: Path, manifest: list) -> list[dict]:
    """A dump is only trusted for the exact rendered bytes it was taken from."""
    docs = json.loads(path.read_text(encoding="utf-8"))["documents"]
    by_id = {d["document_id"]: d for d in docs}
    if set(by_id) != {e.document_id for e in manifest}:
        sys.exit(f"--from-dump {path}: document set differs from the manifest; re-extract")
    for e in manifest:
        sha = hashlib.sha256((corpus / e.file).read_bytes()).hexdigest()
        if by_id[e.document_id]["source_sha256"] != sha:
            sys.exit(f"--from-dump {path}: {e.document_id} changed since the dump; re-extract")
    return docs


# ---------------------------------------------------------------- gate

def run_gate(facts: list[Fact], docs: list[dict], raw: dict[str, str]) -> None:
    hay = {d["document_id"]: norm("\n".join(f"{s['heading']}\n{s['text']}" for s in d["sections"]))
           for d in docs}
    fmt = {d["document_id"]: d["format"] for d in docs}
    missing_raw = sorted(set(hay) - set(raw))
    if missing_raw:
        sys.exit(f"no authoring source under --raw for: {missing_raw}")
    for f in facts:
        phrase, consts = needles(f)
        for i, n in enumerate([phrase, *consts]):
            eligible = [o for o in f.owners if contains(raw[o], n)]
            # A paraphrased phrase is normal; only an unstated constant is news.
            if not eligible and i > 0:
                f.unplaced.append(n)
            for o in eligible:
                f.checks.append({"needle": n, "document_id": o, "format": fmt[o],
                                 "found": contains(hay[o], n)})


def build_report(facts: list[Fact], docs: list[dict], meta: dict) -> dict:
    by_format = {}
    for f_ in FORMATS:
        checks = [(f, c) for f in facts for c in f.checks if c["format"] == f_]
        by_format[f_] = {
            "documents": sum(1 for d in docs if d["format"] == f_),
            "facts": len({f.key for f, _ in checks}),
            "checks": len(checks),
            "found": sum(1 for _, c in checks if c["found"]),
            "missing": sum(1 for _, c in checks if not c["found"]),
        }
    missing = [{"key": f.key, "needle": c["needle"], "document_id": c["document_id"],
                "format": c["format"]}
               for f in facts for c in f.checks if not c["found"]]
    unchecked = [{"key": f.key, "text": f.text, "owners": list(f.owners)}
                 for f in facts if not f.checks]
    unplaced = [{"key": f.key, "needle": n, "owners": list(f.owners)}
                for f in facts for n in f.unplaced]
    summary = {
        "facts": len(facts),
        "facts_checked": sum(1 for f in facts if f.checks),
        "facts_failing": len({m["key"] for m in missing}),
        "checks": sum(len(f.checks) for f in facts),
        "missing": len(missing),
        "unplaced_needles": len(unplaced),
        "facts_unchecked": len(unchecked),
        "passed": not missing,
    }
    return {
        "meta": meta, "summary": summary, "by_format": by_format, "missing": missing,
        "unchecked_facts": unchecked, "unplaced_needles": unplaced,
        "facts": [{"key": f.key, "text": f.text, "owners": list(f.owners), "named": f.named,
                   "checks": f.checks, "unplaced": f.unplaced} for f in facts],
    }


def owners_label(owners: list[str]) -> str:
    return ", ".join(owners) if len(owners) <= 3 else f"{len(owners)} documents"


def render_markdown(rep: dict) -> str:
    m, s = rep["meta"], rep["summary"]
    lines = [
        "# Extraction fidelity report", "",
        f"Generated {m['generated']} | corpus: {m['documents']} documents ({m['corpus']}) | "
        f"extraction: {m['extraction']} | normalizer: {m['normalizer']}", "",
        "A check is one (needle, owning document) pair whose authoring source states the "
        "needle; it passes when the normalized extracted text contains it.", "",
        "| Format | Docs | Facts | Checks | Found | Missing |",
        "|---|---|---|---|---|---|",
    ]
    for f_, r in rep["by_format"].items():
        lines.append(f"| {f_} | {r['documents']} | {r['facts']} | {r['checks']} | "
                     f"{r['found']} | {r['missing']} |")
    lines.append(f"| **total** | {m['documents']} | {s['facts_checked']} | {s['checks']} | "
                 f"{s['checks'] - s['missing']} | {s['missing']} |")
    lines += ["", f"Registry facts: {s['facts']} ({s['facts_checked']} checked, "
              f"{s['facts_unchecked']} with no needle stated in any owner's source). "
              f"Unplaced constants (registry wording absent from every owner's source; "
              f"informational): {s['unplaced_needles']}.", ""]
    if rep["missing"]:
        lines += ["## Missing", "", "| Ground-truth key | Needle | Document | Format |",
                  "|---|---|---|---|"]
        for x in rep["missing"]:
            lines.append(f"| {x['key']} | `{x['needle']}` | {x['document_id']} | {x['format']} |")
    else:
        lines.append("No missing facts: GATE PASS.")
    if rep["unchecked_facts"]:
        lines += ["", "## Facts with no checkable needle", ""]
        lines += [f"- {x['key']}: {x['text'].strip()!r} (owners: {owners_label(x['owners'])})"
                  for x in rep["unchecked_facts"]]
    if rep["unplaced_needles"]:
        lines += ["", "## Unplaced constants (informational)", ""]
        lines += [f"- {x['key']}: `{x['needle']}` (owners: {owners_label(x['owners'])})"
                  for x in rep["unplaced_needles"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Extraction fidelity gate over corpus/rendered.")
    ap.add_argument("--corpus", default="corpus/rendered")
    ap.add_argument("--raw", default="corpus/raw", help="authoring sources (eligibility only)")
    ap.add_argument("--ground-truth", default="ground_truth")
    ap.add_argument("--out", default="eval/baselines")
    ap.add_argument("--dump-dir", default="",
                    help=f"also write the extraction to DIR/{DUMP_NAME} (outside the repo)")
    ap.add_argument("--from-dump", default="",
                    help="check against a prior --dump-dir JSON instead of re-extracting")
    args = ap.parse_args()
    if args.dump_dir and args.from_dump:
        ap.error("--dump-dir and --from-dump are exclusive (a dump run does not re-extract)")
    dump_dir = Path(args.dump_dir).resolve() if args.dump_dir else None
    # Refuse before the ~140 s extraction, not after it.
    if dump_dir and dump_dir.is_relative_to(REPO_ROOT):
        ap.error(f"--dump-dir must be outside the repository ({dump_dir})")

    corpus = Path(args.corpus)
    manifest = load_manifest(corpus)
    facts = load_facts(Path(args.ground_truth), manifest)
    raw = raw_sources(Path(args.raw))

    t0 = time.time()
    if args.from_dump:
        docs = load_dump(Path(args.from_dump), corpus, manifest)
        extraction = f"from dump {args.from_dump}"
    else:
        print(f"extracting {len(manifest)} documents (OCR included) ...", flush=True)
        docs = extract_all(corpus, manifest)
        extraction = f"fresh ({time.time() - t0:.0f} s)"
        if dump_dir:
            dump_dir.mkdir(parents=True, exist_ok=True)
            (dump_dir / DUMP_NAME).write_text(json.dumps({"documents": docs}, ensure_ascii=False),
                                              encoding="utf-8")
            print(f"dumped extraction to {dump_dir / DUMP_NAME}", flush=True)

    run_gate(facts, docs, raw)
    meta = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "corpus": args.corpus,
        "documents": len(docs),
        "extraction": extraction,
        "normalizer": "orion_worker.textnorm.normalize_extracted + casefold",
        "ground_truth": args.ground_truth,
    }
    rep = build_report(facts, docs, meta)
    md = render_markdown(rep)
    print(md)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"extraction-fidelity-{dt.date.today().isoformat()}"
    (out_dir / f"{name}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    (out_dir / f"{name}.md").write_text(md, encoding="utf-8")
    print(f"wrote {out_dir}/{name}.json and .md")
    return 0 if rep["summary"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
