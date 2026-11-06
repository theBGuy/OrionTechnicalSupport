// Package store owns every SQL statement. Site scoping is enforced HERE, in
// the WHERE clause, before anything reaches ranking or (later) the LLM:
// authorization fields are filters, never model-visible metadata.
package store

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/jackc/pgx/v5/pgxpool"
)

type Store struct {
	Pool *pgxpool.Pool
}

func Open(ctx context.Context, dbURL string) (*Store, error) {
	pool, err := pgxpool.New(ctx, dbURL)
	if err != nil {
		return nil, err
	}
	if err := pool.Ping(ctx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping %s: %w", dbURL, err)
	}
	return &Store{Pool: pool}, nil
}

func (s *Store) Close() { s.Pool.Close() }

// Migrate applies migrations/*.sql in filename order, tracking them in
// schema_migrations. Each migration runs in its own transaction.
func (s *Store) Migrate(ctx context.Context, dir string) ([]string, error) {
	if _, err := s.Pool.Exec(ctx,
		`CREATE TABLE IF NOT EXISTS schema_migrations (
			version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())`); err != nil {
		return nil, err
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	var files []string
	for _, e := range entries {
		if !e.IsDir() && strings.HasSuffix(e.Name(), ".sql") {
			files = append(files, e.Name())
		}
	}
	sort.Strings(files)
	var applied []string
	for _, f := range files {
		var exists bool
		if err := s.Pool.QueryRow(ctx,
			`SELECT EXISTS(SELECT 1 FROM schema_migrations WHERE version=$1)`, f).Scan(&exists); err != nil {
			return applied, err
		}
		if exists {
			continue
		}
		sqlBytes, err := os.ReadFile(filepath.Join(dir, f))
		if err != nil {
			return applied, err
		}
		tx, err := s.Pool.Begin(ctx)
		if err != nil {
			return applied, err
		}
		if _, err := tx.Exec(ctx, string(sqlBytes)); err != nil {
			_ = tx.Rollback(ctx)
			return applied, fmt.Errorf("apply %s: %w", f, err)
		}
		if _, err := tx.Exec(ctx, `INSERT INTO schema_migrations(version) VALUES($1)`, f); err != nil {
			_ = tx.Rollback(ctx)
			return applied, err
		}
		if err := tx.Commit(ctx); err != nil {
			return applied, err
		}
		applied = append(applied, f)
	}
	return applied, nil
}

// Hit is one retrieval result from either search arm.
type Hit struct {
	ChunkID    string  `json:"chunk_id"`
	DocumentID string  `json:"document_id"`
	SectionID  string  `json:"section_id,omitempty"`
	Title      string  `json:"title"`
	Authority  int     `json:"authority"`
	Status     string  `json:"status"`
	SiteScope  string  `json:"site_scope"`
	Score      float64 `json:"score"`
	Snippet    string  `json:"snippet"`
}

// siteFilter: COMMON documents are always eligible; a site's own documents
// only when the caller is scoped to that site. An empty site means COMMON only.
const siteFilter = `(c.site_scope = 'COMMON' OR c.site_scope = $3)`

func (s *Store) LexicalSearch(ctx context.Context, query, strategy, site string, limit int) ([]Hit, error) {
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''), d.title,
		       c.authority, c.document_status, c.site_scope,
		       ts_rank_cd(c.tsv, q)::float8 AS score,
		       left(c.content, 240)
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id),
		     websearch_to_tsquery('english', $1) q
		WHERE c.strategy = $2 AND `+siteFilter+` AND c.tsv @@ q
		ORDER BY score DESC, c.chunk_id
		LIMIT $4`, query, strategy, site, limit)
	if err != nil {
		return nil, err
	}
	return scanHits(rows)
}

func (s *Store) VectorSearch(ctx context.Context, embedding []float32, strategy, site string, limit int) ([]Hit, error) {
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''), d.title,
		       c.authority, c.document_status, c.site_scope,
		       (1 - (c.embedding <=> $1::vector))::float8 AS score,
		       left(c.content, 240)
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id)
		WHERE c.strategy = $2 AND `+siteFilter+` AND c.embedding IS NOT NULL
		ORDER BY c.embedding <=> $1::vector, c.chunk_id
		LIMIT $4`, vectorLiteral(embedding), strategy, site, limit)
	if err != nil {
		return nil, err
	}
	return scanHits(rows)
}

// IdentifierSearch matches artifact identifiers (TSB/PCN numbers, unit names,
// error IDs) literally against chunk content and document IDs. Document-ID
// matches rank first, then higher-authority content mentions.
func (s *Store) IdentifierSearch(ctx context.Context, idents []string, strategy, site string, limit int) ([]Hit, error) {
	if len(idents) == 0 {
		return nil, nil
	}
	patterns := make([]string, len(idents))
	lowered := make([]string, len(idents))
	for i, id := range idents {
		patterns[i] = "%" + strings.ToLower(id) + "%"
		lowered[i] = strings.ToLower(id)
	}
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''), d.title,
		       c.authority, c.document_status, c.site_scope,
		       (CASE WHEN lower(c.document_id) = ANY($5) THEN 2.0 ELSE 1.0 END)::float8 AS score,
		       left(c.content, 240)
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id)
		WHERE c.strategy = $1 AND (c.site_scope = 'COMMON' OR c.site_scope = $2)
		  AND (lower(c.content) LIKE ANY($4) OR lower(c.document_id) = ANY($5))
		ORDER BY score DESC, c.authority DESC, c.chunk_id
		LIMIT $3`, strategy, site, limit, patterns, lowered)
	if err != nil {
		return nil, err
	}
	return scanHits(rows)
}

func scanHits(rows interface {
	Next() bool
	Scan(dest ...any) error
	Close()
	Err() error
}) ([]Hit, error) {
	defer rows.Close()
	var hits []Hit
	for rows.Next() {
		var h Hit
		if err := rows.Scan(&h.ChunkID, &h.DocumentID, &h.SectionID, &h.Title,
			&h.Authority, &h.Status, &h.SiteScope, &h.Score, &h.Snippet); err != nil {
			return nil, err
		}
		hits = append(hits, h)
	}
	return hits, rows.Err()
}

// vectorLiteral renders a pgvector input literal; pgx passes it as text and
// the query casts it, which avoids a dependency on pgvector-go.
func vectorLiteral(v []float32) string {
	var b strings.Builder
	b.WriteByte('[')
	for i, f := range v {
		if i > 0 {
			b.WriteByte(',')
		}
		fmt.Fprintf(&b, "%g", f)
	}
	b.WriteByte(']')
	return b.String()
}

type AuditRecord struct {
	Site          string
	Question      string
	Strategy      string
	LexicalIDs    []string
	VectorIDs     []string
	IdentifierIDs []string
	FusedIDs      []string
	EmbedModel    string
	LatencyMS     map[string]int64
}

func (s *Store) InsertAudit(ctx context.Context, a AuditRecord) error {
	lat := "{"
	first := true
	for k, v := range a.LatencyMS {
		if !first {
			lat += ","
		}
		lat += fmt.Sprintf("%q:%d", k, v)
		first = false
	}
	lat += "}"
	_, err := s.Pool.Exec(ctx, `
		INSERT INTO audit_queries (site, question, strategy, lexical_ids, vector_ids, identifier_ids, fused_ids, embed_model, latency_ms)
		VALUES (nullif($1,''), $2, $3, $4, $5, $6, $7, $8, $9::jsonb)`,
		a.Site, a.Question, a.Strategy, a.LexicalIDs, a.VectorIDs, a.IdentifierIDs, a.FusedIDs, a.EmbedModel, lat)
	return err
}
