# Offline installation

Installing the Orion support assistant on a host with **no Internet access**.
Everything needed is inside this artifact except the local model server (a
site prerequisite, below). Verify integrity first; nothing here downloads.

## Prerequisites on the target host

- Docker (or Podman with docker-compose compatibility)
- Go is NOT required (the CLI ships compiled); Python 3.10 IS required for
  the ingestion worker (the bundled wheels are built for CPython 3.10 on
  64-bit Windows)
- A reachable OpenAI-compatible model endpoint (Ollama or vLLM) already
  provisioned with the models named in `model-manifest.json`. Models are
  provisioned to that server through your site's artifact process; they are
  not part of this bundle.

## Steps

```bash
# 0. Verify the artifact
sha256sum -c SHA256SUMS --quiet && echo ok

# 1. Load the database image (no registry access needed)
docker load -i images/pgvector-0.8.7-pg18.tar

# 2. Start Postgres
docker compose -f docker-compose.yml up -d

# 3. Apply migrations
./bin/orion.exe migrate --dir migrations

# 4. Python worker environment, offline
python -m venv .venv
.venv/Scripts/pip install --no-index --find-links wheels -r ai-worker-requirements.txt

# 5. Point at the site's model endpoint and ingest the corpus
export ORION_AI_BASE_URL=http://<model-host>:11434/v1
.venv/Scripts/python ai-worker/orion_worker/ingest.py --corpus corpus/rendered --ai-base "$ORION_AI_BASE_URL"

# 6. Verify
./bin/orion.exe search "phones intermittently fail to register"
./bin/orion.exe ask "What TCP port is used for GX500 management?"

# 7. Web console (ships pre-built at apps/web/dist; served by the API process)
./bin/orion.exe serve        # from the artifact root; open http://<host>:8787
```

The console requires sign-in (accounts are seeded by migration 0004; manage
them with `./bin/orion.exe user add|list|disable|enable`). To reach it from
other machines, allow inbound TCP 8787 on the host firewall; everything —
UI, API, document originals — is served same-origin on that one port.

Configuration is environment-only: `ORION_DB_URL`, `ORION_AI_BASE_URL`,
`ORION_EMBED_MODEL`, `ORION_GEN_MODEL`, `ORION_RERANK_MODEL`, and
`ORION_CORPUS_DIR` (default `corpus/rendered`, relative to the working
directory), and `ORION_WEB_DIR` (default `apps/web/dist`). `orion.exe serve`
opens each document's original PDF, HTML, email, or YAML file from
`ORION_CORPUS_DIR` and mounts the built console from `ORION_WEB_DIR`, so run
it from the artifact root or set both variables to absolute paths.

> An artifact built before the mixed-format corpus (its `corpus/` holds `raw/`
> rather than `rendered/`, like the 2026-11-06 build) predates this pipeline;
> rebuild it with `sh deploy/offline/build.sh`.

## Python dependencies

`ai-worker-requirements.txt` resolves to the wheels in `wheels/` (listed in
`sbom/python-wheels.txt`). Beyond the database and HTTP clients, the worker
extracts text with PyMuPDF and runs OCR on scanned pages with
`rapidocr-onnxruntime`, which brings in onnxruntime, opencv-python, shapely,
pyclipper, Pillow, and numpy. The OCR models ship inside the rapidocr wheel,
so ingestion downloads nothing.

- **PyMuPDF is licensed AGPL-3.0** (or under a commercial Artifex license).
  That is fine for this local practice deployment; any redistribution of the
  artifact needs a license review first.
- **rapidocr-onnxruntime is pinned below 1.5**: the scanned-page extractor
  drives RapidOCR 1.4.x internals directly, so the pin holds it on that API.

## Reproducibility

`manifest.json` records the build time, source commit, and corpus file count;
`sbom/` lists Go modules, Python wheels, and container images; every answer's
audit row records corpus-derived evidence IDs plus embedding/generation model
and prompt version — together they tie any answer back to this artifact.

## Rollback

Corpus updates re-ingest atomically (single transaction). To roll back a
corpus update, restore the prior artifact's `corpus/` and re-run step 5.
