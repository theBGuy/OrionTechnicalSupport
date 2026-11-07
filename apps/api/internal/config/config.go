// Package config resolves runtime configuration from environment variables
// with local-dev defaults. Nothing here may point at ground_truth/ — the RAG
// system never reads the evaluator's answer key.
package config

import "os"

type Config struct {
	// DatabaseURL points at the pgvector Postgres from deploy/compose.
	DatabaseURL string
	// AIBaseURL is an OpenAI-compatible endpoint (Ollama's /v1 today; vLLM
	// exposes the same surface, which is what keeps the vendor swappable).
	AIBaseURL  string
	EmbedModel string
	// EmbedQueryPrefix/EmbedDocPrefix are the task prefixes the embedding
	// model expects (nomic-embed-text degrades without them).
	EmbedQueryPrefix string
	EmbedDocPrefix   string
	// RerankModel and GenModel are chat models on the same endpoint.
	RerankModel string
	GenModel    string
	// CorpusDir holds the rendered originals that documents.source_file is
	// relative to; a relative value resolves against the server's working dir.
	CorpusDir string
	// WebDir is the built console that serve mounts at /; empty or missing
	// (never built) means API-only.
	WebDir string
}

func FromEnv() Config {
	return Config{
		DatabaseURL:      getenv("ORION_DB_URL", "postgres://orion:orion@localhost:5433/orion"),
		AIBaseURL:        getenv("ORION_AI_BASE_URL", "http://192.168.1.168:11434/v1"),
		EmbedModel:       getenv("ORION_EMBED_MODEL", "nomic-embed-text"),
		EmbedQueryPrefix: getenv("ORION_EMBED_QUERY_PREFIX", "search_query: "),
		EmbedDocPrefix:   getenv("ORION_EMBED_DOC_PREFIX", "search_document: "),
		RerankModel:      getenv("ORION_RERANK_MODEL", "gpt-oss:latest"),
		GenModel:         getenv("ORION_GEN_MODEL", "gpt-oss:latest"), // the baselined model (eval/baselines)
		CorpusDir:        getenv("ORION_CORPUS_DIR", "corpus/rendered"),
		WebDir:           getenv("ORION_WEB_DIR", "apps/web/dist"),
	}
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
