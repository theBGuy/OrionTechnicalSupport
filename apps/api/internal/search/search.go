// Package search orchestrates the retrieval pipeline:
// embed query -> lexical + vector arms -> Reciprocal Rank Fusion -> top N.
// Each stage's IDs are preserved for the audit row so a miss can be located
// (present? eligible? retrieved? ranked high enough?).
package search

import (
	"context"
	"regexp"
	"sort"
	"strings"
	"time"

	"orion-support/api/internal/aimodel"
	"orion-support/api/internal/store"
)

const (
	rrfK       = 60 // spec §37
	armLimit   = 50 // candidates fetched per arm
	fusedLimit = 40 // kept after fusion (reranker input in Phase 4)
)

type Result struct {
	Rank    int       `json:"rank"`
	RRF     float64   `json:"rrf_score"`
	LexRank int       `json:"lexical_rank,omitempty"` // 0 = not in that arm
	VecRank int       `json:"vector_rank,omitempty"`
	IDRank  int       `json:"identifier_rank,omitempty"`
	Hit     store.Hit `json:"hit"`
}

// identPattern: hyphen-joined tokens like TSB-2026-014, GX-A-017, REG-104.
// A candidate must carry both a letter and a digit so dates (2026-12-10) and
// plain words are excluded.
var identPattern = regexp.MustCompile(`[A-Za-z0-9]+(?:-[A-Za-z0-9.]+)+`)

func extractIdentifiers(query string) []string {
	var out []string
	seen := map[string]bool{}
	for _, m := range identPattern.FindAllString(query, -1) {
		if len(m) < 5 || seen[strings.ToLower(m)] {
			continue
		}
		hasLetter := strings.IndexFunc(m, func(r rune) bool {
			return (r >= 'a' && r <= 'z') || (r >= 'A' && r <= 'Z')
		}) >= 0
		hasDigit := strings.IndexFunc(m, func(r rune) bool { return r >= '0' && r <= '9' }) >= 0
		if hasLetter && hasDigit {
			seen[strings.ToLower(m)] = true
			out = append(out, m)
		}
	}
	return out
}

type Response struct {
	Query     string           `json:"query"`
	Site      string           `json:"site,omitempty"`
	Strategy  string           `json:"strategy"`
	Results   []Result         `json:"results"`
	LatencyMS map[string]int64 `json:"latency_ms"`
}

type Pipeline struct {
	Store      *store.Store
	Embedder   aimodel.Embedder
	EmbedModel string
	// QueryPrefix is the embedding model's query-task prefix.
	QueryPrefix string
}

func (p *Pipeline) Search(ctx context.Context, query, strategy, site string, topN int) (*Response, error) {
	lat := map[string]int64{}

	t0 := time.Now()
	vecs, err := p.Embedder.Embed(ctx, []string{p.QueryPrefix + query})
	if err != nil {
		return nil, err
	}
	lat["embed"] = time.Since(t0).Milliseconds()

	t0 = time.Now()
	lex, err := p.Store.LexicalSearch(ctx, query, strategy, site, armLimit)
	if err != nil {
		return nil, err
	}
	lat["lexical"] = time.Since(t0).Milliseconds()

	t0 = time.Now()
	vec, err := p.Store.VectorSearch(ctx, vecs[0], strategy, site, armLimit)
	if err != nil {
		return nil, err
	}
	lat["vector"] = time.Since(t0).Milliseconds()

	t0 = time.Now()
	idents, err := p.Store.IdentifierSearch(ctx, extractIdentifiers(query), strategy, site, armLimit)
	if err != nil {
		return nil, err
	}
	lat["identifier"] = time.Since(t0).Milliseconds()

	fused := fuse(lex, vec, idents)
	if len(fused) > fusedLimit {
		fused = fused[:fusedLimit]
	}

	// Audit before truncating to the display size: the audit row records what
	// the pipeline produced, not what the terminal showed.
	audit := store.AuditRecord{
		Site: site, Question: query, Strategy: strategy,
		LexicalIDs: ids(lex), VectorIDs: ids(vec), IdentifierIDs: ids(idents),
		FusedIDs: fusedIDs(fused), EmbedModel: p.EmbedModel, LatencyMS: lat,
	}
	if err := p.Store.InsertAudit(ctx, audit); err != nil {
		return nil, err
	}

	if topN > 0 && len(fused) > topN {
		fused = fused[:topN]
	}
	return &Response{Query: query, Site: site, Strategy: strategy, Results: fused, LatencyMS: lat}, nil
}

// fuse applies RRF across the arms: score(c) = sum over arms of 1/(k + rank).
func fuse(lex, vec, idents []store.Hit) []Result {
	byID := map[string]*Result{}
	add := func(hits []store.Hit, set func(r *Result, rank int)) {
		for i, h := range hits {
			r, ok := byID[h.ChunkID]
			if !ok {
				r = &Result{Hit: h}
				byID[h.ChunkID] = r
			}
			set(r, i+1)
			r.RRF += 1.0 / float64(rrfK+i+1)
		}
	}
	add(lex, func(r *Result, rank int) { r.LexRank = rank })
	add(vec, func(r *Result, rank int) { r.VecRank = rank })
	add(idents, func(r *Result, rank int) { r.IDRank = rank })
	out := make([]Result, 0, len(byID))
	for _, r := range byID {
		out = append(out, *r)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].RRF != out[j].RRF {
			return out[i].RRF > out[j].RRF
		}
		return out[i].Hit.ChunkID < out[j].Hit.ChunkID // deterministic ties
	})
	for i := range out {
		out[i].Rank = i + 1
	}
	return out
}

func ids(hits []store.Hit) []string {
	out := make([]string, len(hits))
	for i, h := range hits {
		out[i] = h.ChunkID
	}
	return out
}

func fusedIDs(rs []Result) []string {
	out := make([]string, len(rs))
	for i, r := range rs {
		out[i] = r.Hit.ChunkID
	}
	return out
}
