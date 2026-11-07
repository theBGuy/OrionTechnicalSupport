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
	"time"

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

// Hit is one retrieval result from either search arm. Page fields are nil
// for unpaginated sources (html, eml, yaml) and omitted from the JSON.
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
	PageStart  *int    `json:"page_start,omitempty"`
	PageEnd    *int    `json:"page_end,omitempty"`
}

// siteFilter: COMMON documents are always eligible; a site's own documents
// only when the caller is scoped to that site. An empty site means COMMON only.
const siteFilter = `(c.site_scope = 'COMMON' OR c.site_scope = $3)`

func (s *Store) LexicalSearch(ctx context.Context, viewer *Viewer, query, strategy, site string, limit int) ([]Hit, error) {
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''), d.title,
		       c.authority, c.document_status, c.site_scope,
		       ts_rank_cd(c.tsv, q)::float8 AS score,
		       left(c.content, 1200), c.page_start, c.page_end
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id),
		     websearch_to_tsquery('english', $1) q
		WHERE c.strategy = $2 AND `+siteFilter+classFilter(viewer, "d")+` AND c.tsv @@ q
		ORDER BY score DESC, c.chunk_id
		LIMIT $4`, query, strategy, site, limit)
	if err != nil {
		return nil, err
	}
	return scanHits(rows)
}

func (s *Store) VectorSearch(ctx context.Context, viewer *Viewer, embedding []float32, strategy, site string, limit int) ([]Hit, error) {
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''), d.title,
		       c.authority, c.document_status, c.site_scope,
		       (1 - (c.embedding <=> $1::vector))::float8 AS score,
		       left(c.content, 1200), c.page_start, c.page_end
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id)
		WHERE c.strategy = $2 AND `+siteFilter+classFilter(viewer, "d")+` AND c.embedding IS NOT NULL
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
func (s *Store) IdentifierSearch(ctx context.Context, viewer *Viewer, idents []string, strategy, site string, limit int) ([]Hit, error) {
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
		       left(c.content, 1200), c.page_start, c.page_end
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id)
		WHERE c.strategy = $1 AND (c.site_scope = 'COMMON' OR c.site_scope = $2)`+classFilter(viewer, "d")+`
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
			&h.Authority, &h.Status, &h.SiteScope, &h.Score, &h.Snippet, &h.PageStart, &h.PageEnd); err != nil {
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

// EvidenceChunk is a full chunk as supplied to the generation stage.
type EvidenceChunk struct {
	ChunkID    string `json:"chunk_id"`
	DocumentID string `json:"document_id"`
	SectionID  string `json:"section_id"`
	Heading    string `json:"heading"`
	Status     string `json:"status"`
	Authority  int    `json:"authority"`
	Content    string `json:"content"`
	PageStart  *int   `json:"page_start,omitempty"`
	PageEnd    *int   `json:"page_end,omitempty"`
}

// GetChunks returns full contents for the evidence set, preserving the order
// of the given ids. The class filter applies here too: not every evidence id
// comes from filtered retrieval (the site baseline is injected), so the fetch
// enforces the rule itself rather than trusting its caller.
func (s *Store) GetChunks(ctx context.Context, viewer *Viewer, strategy string, chunkIDs []string) ([]EvidenceChunk, error) {
	rows, err := s.Pool.Query(ctx, `
		SELECT c.chunk_id, c.document_id, coalesce(c.section_id,''),
		       coalesce(sec.heading, d.title), c.document_status, c.authority, c.content,
		       c.page_start, c.page_end
		FROM corpus_chunks c
		JOIN corpus_documents d USING (document_id)
		LEFT JOIN corpus_sections sec ON sec.section_id = c.section_id
		WHERE c.strategy = $1 AND c.chunk_id = ANY($2)`+classFilter(viewer, "d"), strategy, chunkIDs)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	byID := map[string]EvidenceChunk{}
	for rows.Next() {
		var e EvidenceChunk
		if err := rows.Scan(&e.ChunkID, &e.DocumentID, &e.SectionID, &e.Heading,
			&e.Status, &e.Authority, &e.Content, &e.PageStart, &e.PageEnd); err != nil {
			return nil, err
		}
		byID[e.ChunkID] = e
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	out := make([]EvidenceChunk, 0, len(chunkIDs))
	for _, id := range chunkIDs {
		if e, ok := byID[id]; ok {
			out = append(out, e)
		}
	}
	return out, nil
}

// DocumentSection is one section of a DocumentView; pages are nil for
// unpaginated sources.
type DocumentSection struct {
	SectionID string `json:"section_id"`
	Heading   string `json:"heading"`
	Level     int    `json:"level"`
	Content   string `json:"content"`
	PageStart *int   `json:"page_start,omitempty"`
	PageEnd   *int   `json:"page_end,omitempty"`
}

// DocumentView is a full document for the UI's citation click-through:
// metadata plus sections rebuilt from the section-strategy chunks.
type DocumentView struct {
	DocumentID     string   `json:"document_id"`
	Title          string   `json:"title"`
	DocumentType   string   `json:"document_type"`
	Product        *string  `json:"product"`
	Versions       []string `json:"applicable_versions"`
	Revision       *string  `json:"revision"`
	EffectiveDate  *string  `json:"effective_date"`
	Status         string   `json:"status"`
	Supersedes     []string `json:"supersedes"`
	SupersededBy   *string  `json:"superseded_by"`
	AuthorityLevel int      `json:"authority_level"`
	SiteScope      string   `json:"site_scope"`
	SourceFormat   string   `json:"source_format"`
	// OriginalAvailable means a source file is recorded; GetDocumentSource
	// resolves it under the same scoping as this view.
	OriginalAvailable bool              `json:"original_available"`
	Sections          []DocumentSection `json:"sections"`
}

// documentScope ($1 document id, $2 site) is shared by the view and its
// original so the original can never be reachable where the view is not.
const documentScope = `WHERE document_id = $1 AND (site_scope = 'COMMON' OR site_scope = $2)`

func (s *Store) GetDocumentView(ctx context.Context, viewer *Viewer, documentID, site string) (*DocumentView, error) {
	var v DocumentView
	var eff *time.Time
	var sourceFile string
	// Site and class scoping apply to document fetches exactly as to
	// retrieval; a hidden class reads as pgx.ErrNoRows, same as out of scope.
	err := s.Pool.QueryRow(ctx, `
		SELECT document_id, title, document_type, product, applicable_versions,
		       revision, effective_date, status, supersedes, superseded_by,
		       authority_level, site_scope, source_format, coalesce(source_file, '')
		FROM corpus_documents d
		`+documentScope+classFilter(viewer, "d"),
		documentID, site).Scan(&v.DocumentID, &v.Title, &v.DocumentType, &v.Product,
		&v.Versions, &v.Revision, &eff, &v.Status, &v.Supersedes, &v.SupersededBy,
		&v.AuthorityLevel, &v.SiteScope, &v.SourceFormat, &sourceFile)
	if err != nil {
		return nil, err
	}
	v.OriginalAvailable = sourceFile != ""
	if eff != nil {
		d := eff.Format("2006-01-02")
		v.EffectiveDate = &d
	}
	rows, err := s.Pool.Query(ctx, `
		SELECT sec.section_id, sec.heading, sec.level,
		       string_agg(c.content, E'\n\n' ORDER BY c.chunk_id),
		       sec.page_start, sec.page_end
		FROM corpus_sections sec
		JOIN corpus_chunks c ON c.section_id = sec.section_id AND c.strategy = 'section'
		WHERE sec.document_id = $1
		GROUP BY sec.section_id, sec.heading, sec.level, sec.position, sec.page_start, sec.page_end
		ORDER BY sec.position`, documentID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var sct DocumentSection
		if err := rows.Scan(&sct.SectionID, &sct.Heading, &sct.Level, &sct.Content,
			&sct.PageStart, &sct.PageEnd); err != nil {
			return nil, err
		}
		v.Sections = append(v.Sections, sct)
	}
	return &v, rows.Err()
}

// GetDocumentSource returns a document's corpus-relative source file and its
// format under GetDocumentView's scoping, so a hidden or out-of-scope document
// reads as pgx.ErrNoRows here too. The file is empty when none is recorded.
func (s *Store) GetDocumentSource(ctx context.Context, viewer *Viewer, documentID, site string) (file, format string, err error) {
	err = s.Pool.QueryRow(ctx, `
		SELECT coalesce(source_file, ''), source_format
		FROM corpus_documents d
		`+documentScope+classFilter(viewer, "d"),
		documentID, site).Scan(&file, &format)
	return file, format, err
}

type AuditRecord struct {
	Username      string // empty for an unrestricted (nil Viewer) query
	Site          string
	Question      string
	Strategy      string
	LexicalIDs    []string
	VectorIDs     []string
	IdentifierIDs []string
	FusedIDs      []string
	RerankedIDs   []string
	RerankModel   string
	EvidenceIDs   []string
	GenModel      string
	PromptVersion string
	ResponseJSON  string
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
		INSERT INTO audit_queries (site, question, strategy, lexical_ids, vector_ids, identifier_ids,
		    fused_ids, reranked_ids, rerank_model, evidence_ids, gen_model, prompt_version,
		    response, embed_model, latency_ms, username)
		VALUES (nullif($1,''), $2, $3, coalesce($4::text[],'{}'), coalesce($5::text[],'{}'),
		    coalesce($6::text[],'{}'), coalesce($7::text[],'{}'), coalesce($8::text[],'{}'),
		    nullif($9,''), coalesce($10::text[],'{}'), nullif($11,''),
		    nullif($12,''), nullif($13,'')::jsonb, $14, $15::jsonb, $16)`,
		a.Site, a.Question, a.Strategy, a.LexicalIDs, a.VectorIDs, a.IdentifierIDs,
		a.FusedIDs, a.RerankedIDs, a.RerankModel, a.EvidenceIDs, a.GenModel, a.PromptVersion,
		a.ResponseJSON, a.EmbedModel, lat, a.Username)
	return err
}
