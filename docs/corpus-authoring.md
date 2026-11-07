# Corpus authoring contract

Rules for writing documents under `corpus/raw/`. Authoring stays Markdown —
but the RAG system never reads it: `tools/corpus-render` renders every
document into `corpus/rendered/` (born-digital PDFs, scanned PDFs, HTML,
.eml, YAML + manifest.yaml) and ingestion reads only that. After ANY edit
under `corpus/raw/`, re-render (`tools/corpus-render/README.md`), re-ingest,
and run the extraction-fidelity gate — a fact that doesn't survive rendering
+ extraction doesn't exist as far as the system is concerned.
`ground_truth/` is the evaluator's answer key. Corpus and registry must agree
exactly, so authoring is fact-registry-driven.

## Format

Documents are Markdown with YAML front-matter; the rendered formats and the
template each family uses are pinned in `tools/corpus-render/config.py`.
Front-matter carries the canonical document schema:

```markdown
---
document_id: TSB-2026-014
title: Intermittent Endpoint Registration Failure
document_type: technical_support_bulletin
product: OCM
applicable_versions: ["4.2.3"]
revision: "1"
effective_date: 2026-04-12
status: current            # current | superseded | archived | unapproved
supersedes: ["TSB-2025-022"]   # omit when empty
superseded_by: null
authority_level: 90
site_scope: COMMON         # COMMON | ALPHA | BRAVO | CHARLIE
---
```

Every front-matter value must match `ground_truth/documents.yaml` (manuals,
release notes, field notes), `ground_truth/tsbs.yaml` (TSBs),
`ground_truth/pcns.yaml` (PCNs), or `ground_truth/sites.yaml` (site docs).

## Fact discipline (the one rule that matters)

1. **Every technical constant comes from the ground truth registry**: ports,
   VLANs, subnets, intervals, limits, version numbers, dates, issue IDs,
   serial prefixes, package names, commands. If the registry does not contain
   a number, do not invent one.
2. **Color is allowed, constants are not.** You may invent menu paths, CLI
   output shapes, procedure step wording, section prose, warnings, and
   prerequisites — as long as they introduce no new numeric/network/version
   facts and contradict nothing in the registry.
3. **Facts live where the spec places them.** Some facts exist ONLY in release
   notes (e.g. "4.2.4 resolves REG-104 with EP9200 2.7.1 or later") — do not
   copy them into manuals. Manuals state defaults; TSBs state issues and
   resolutions; PCNs state hardware corrections.
4. **OMC is never the call-control service.** Call control is OCM, always.
5. Superseded documents must carry a prominent `STATUS: SUPERSEDED by <id>`
   banner in the body, and their replacement must explicitly withdraw the old
   guidance.
6. Cross-reference other documents by `document_id` (e.g. "See TSB-2026-014").

## Structure expectations

Manuals (~2,500–5,000 words): numbered chapters/sections with headings,
procedures (numbered steps), warnings/notes as blockquotes labeled
`**Warning:**` / `**Note:**`, at least one Markdown table, prerequisites
sections, and cross-references. TSBs/PCNs/release notes follow their standard
short forms (TSB: Summary / Affected Configuration / Symptom / Error /
Resolution / Workaround / References).

Section headings become `section_id`s at ingestion (slugified), so give every
section a stable, descriptive heading.
