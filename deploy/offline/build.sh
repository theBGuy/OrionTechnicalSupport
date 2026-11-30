#!/bin/sh
# Build the offline release artifact (spec §43 Phase 9 / §44): everything an
# air-gapped site needs to install and run the Orion support assistant.
# Build-time needs network (wheel download, docker pull); install time none.
#
# Usage (from repo root, Git Bash):  sh deploy/offline/build.sh [--no-images]
set -eu

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
STAMP="$(date +%Y-%m-%d)"
DIST="$ROOT/deploy/offline/dist/orion-support-offline-$STAMP"
PGIMAGE="pgvector/pgvector:0.8.7-pg18"
WITH_IMAGES=1
[ "${1:-}" = "--no-images" ] && WITH_IMAGES=0

rm -rf "$DIST"
mkdir -p "$DIST/bin" "$DIST/wheels" "$DIST/sbom" "$DIST/images"

echo "== application binary =="
# -trimpath keeps the build host's source paths out of the binary.
(cd "$ROOT/apps/api" && go build -trimpath -o "$DIST/bin/orion.exe" ./cmd/orion)

echo "== web console (built fresh; served by orion serve at /) =="
# Lands at apps/web/dist inside the artifact so ORION_WEB_DIR's default
# resolves from the artifact root, the same way corpus/rendered does for
# ORION_CORPUS_DIR.
(cd "$ROOT/apps/web" && npm run build >/dev/null 2>&1)
mkdir -p "$DIST/apps/web"
cp -r "$ROOT/apps/web/dist" "$DIST/apps/web/dist"
[ -f "$DIST/apps/web/dist/index.html" ] || { echo "error: web build produced no index.html" >&2; exit 1; }

echo "== application sources, migrations, corpus, compose =="
mkdir -p "$DIST/ai-worker"
cp -r "$ROOT/apps/ai-worker/orion_worker" "$DIST/ai-worker/orion_worker"
# Bytecode caches embed the build host's absolute source paths.
find "$DIST/ai-worker" -name __pycache__ -type d -prune -exec rm -rf {} +
cp "$ROOT/apps/ai-worker/requirements.txt" "$DIST/ai-worker-requirements.txt"
cp -r "$ROOT/migrations" "$DIST/migrations"
# The rendered corpus and its manifest.yaml are the only ingest input and what
# `orion serve` opens as originals; the corpus/raw sources they were rendered
# from are not shipped.
mkdir -p "$DIST/corpus"
cp -r "$ROOT/corpus/rendered" "$DIST/corpus/rendered"
cp -r "$ROOT/eval" "$DIST/eval"
cp "$ROOT/deploy/compose/docker-compose.yml" "$DIST/docker-compose.yml"
cp "$ROOT/deploy/offline/INSTALL.md" "$DIST/INSTALL.md"
# The evaluator's answer key must never ship.
if [ -n "$(find "$DIST" -name ground_truth)" ]; then
  echo "error: ground_truth/ found in the artifact" >&2
  exit 1
fi

echo "== python wheels: CPython 3.10, win_amd64 (installed offline with --no-index) =="
# Pinned to the install target rather than the build host's interpreter: numpy,
# onnxruntime, shapely, Pillow, and psycopg-binary ship per-CPython binaries.
python -m pip download -q --only-binary=:all: --platform win_amd64 \
  --python-version 3.10 --implementation cp \
  -r "$ROOT/apps/ai-worker/requirements.txt" -d "$DIST/wheels"

echo "== SBOM =="
# Both tools print absolute local paths: run go from bin/ with a relative name,
# and keep only the package id from npm ls's "<name>@<ver> <path>" header line.
(cd "$DIST/bin" && go version -m orion.exe > "$DIST/sbom/go-modules.txt")
ls "$DIST/wheels" > "$DIST/sbom/python-wheels.txt"
echo "$PGIMAGE" > "$DIST/sbom/container-images.txt"
# Runtime npm deps only; dev tooling (vite, biome, playwright) never ships.
(cd "$ROOT/apps/web" && npm ls --omit=dev --depth=0 2>/dev/null | sed '1s/ .*//' > "$DIST/sbom/web-packages.txt") || true

echo "== model manifest =="
cat > "$DIST/model-manifest.json" <<EOF
{
  "serving": "any OpenAI-compatible endpoint (Ollama or vLLM); set ORION_AI_BASE_URL",
  "models": [
    {"role": "embedding", "name": "nomic-embed-text", "dimensions": 768,
     "prefixes": {"document": "search_document: ", "query": "search_query: "},
     "note": "dimension is baked into migrations (vector(768)); changing models means re-embedding"},
    {"role": "generation", "name": "gpt-oss:latest", "env": "ORION_GEN_MODEL"},
    {"role": "rerank", "name": "gpt-oss:latest", "env": "ORION_RERANK_MODEL", "optional": true}
  ]
}
EOF

if [ "$WITH_IMAGES" = "1" ]; then
  echo "== docker image export ($PGIMAGE) =="
  docker image inspect "$PGIMAGE" >/dev/null 2>&1 || docker pull "$PGIMAGE"
  docker save -o "$DIST/images/pgvector-0.8.7-pg18.tar" "$PGIMAGE"
else
  echo "(images skipped: --no-images)"
  rmdir "$DIST/images"
fi

echo "== release manifest =="
GIT_COMMIT="$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
CORPUS_FILES="$(find "$DIST/corpus" -type f | wc -l | tr -d ' ')"
cat > "$DIST/manifest.json" <<EOF
{
  "name": "orion-support-offline",
  "built": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "git_commit": "$GIT_COMMIT",
  "corpus_files": $CORPUS_FILES,
  "components": ["bin/orion.exe", "apps/web/dist", "ai-worker", "migrations",
                 "corpus", "eval", "wheels", "docker-compose.yml", "sbom",
                 "model-manifest.json"]
}
EOF

echo "== checksums =="
(cd "$DIST" && find . -type f ! -name SHA256SUMS -print0 | sort -z \
  | xargs -0 sha256sum > SHA256SUMS)
(cd "$DIST" && sha256sum -c SHA256SUMS --quiet) && echo "checksums verified"

echo "artifact: $DIST"
du -sh "$DIST"
