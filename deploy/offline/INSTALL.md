# Offline installation

Installing the Orion support assistant on a host with **no Internet access**.
Everything needed is inside this artifact except the local model server (a
site prerequisite, below). Verify integrity first; nothing here downloads.

## Prerequisites on the target host

- Docker (or Podman with docker-compose compatibility)
- Go is NOT required (the CLI ships compiled); Python 3.10+ IS required for
  the ingestion worker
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
.venv/Scripts/python ai-worker/orion_worker/ingest.py --corpus corpus/raw --ai-base "$ORION_AI_BASE_URL"

# 6. Verify
./bin/orion.exe search "phones intermittently fail to register"
./bin/orion.exe ask "What TCP port is used for GX500 management?"
```

Configuration is environment-only: `ORION_DB_URL`, `ORION_AI_BASE_URL`,
`ORION_EMBED_MODEL`, `ORION_GEN_MODEL`, `ORION_RERANK_MODEL`.

## Reproducibility

`manifest.json` records the build time, source commit, and corpus file count;
`sbom/` lists Go modules, Python wheels, and container images; every answer's
audit row records corpus-derived evidence IDs plus embedding/generation model
and prompt version — together they tie any answer back to this artifact.

## Rollback

Corpus updates re-ingest atomically (single transaction). To roll back a
corpus update, restore the prior artifact's `corpus/` and re-run step 5.
