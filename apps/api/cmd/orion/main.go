// orion: Phase 2 CLI — migrate the database and run hybrid search against the
// ingested corpus. Usage:
//
//	orion migrate [--dir migrations]
//	orion search "phones intermittently fail to register" [--site ALPHA]
//	      [--strategy fixed|section|semantic] [--k 10] [--json] [--docs]
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"
	"time"

	"orion-support/api/internal/aimodel"
	"orion-support/api/internal/config"
	"orion-support/api/internal/search"
	"orion-support/api/internal/store"
)

func main() {
	if len(os.Args) < 2 {
		usage()
		os.Exit(2)
	}
	cfg := config.FromEnv()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()

	var err error
	switch os.Args[1] {
	case "migrate":
		err = runMigrate(ctx, cfg, os.Args[2:])
	case "search":
		err = runSearch(ctx, cfg, os.Args[2:])
	default:
		usage()
		os.Exit(2)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
}

func usage() {
	fmt.Fprintln(os.Stderr, `usage:
  orion migrate [--dir migrations]
  orion search <query> [--site SITE] [--strategy section] [--k 10] [--json] [--docs]`)
}

func runMigrate(ctx context.Context, cfg config.Config, args []string) error {
	fs := flag.NewFlagSet("migrate", flag.ExitOnError)
	dir := fs.String("dir", "migrations", "migrations directory")
	if err := fs.Parse(args); err != nil {
		return err
	}
	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return err
	}
	defer st.Close()
	applied, err := st.Migrate(ctx, *dir)
	if err != nil {
		return err
	}
	if len(applied) == 0 {
		fmt.Println("migrations: up to date")
	} else {
		fmt.Println("applied:", strings.Join(applied, ", "))
	}
	return nil
}

func runSearch(ctx context.Context, cfg config.Config, args []string) error {
	fs := flag.NewFlagSet("search", flag.ExitOnError)
	site := fs.String("site", "", "site authorization scope (ALPHA|BRAVO|CHARLIE); empty = COMMON only")
	strategy := fs.String("strategy", "section", "chunking strategy: fixed|section|semantic")
	topN := fs.Int("k", 10, "results to display")
	asJSON := fs.Bool("json", false, "machine-readable output (used by the eval harness)")
	byDocs := fs.Bool("docs", false, "roll results up to unique documents")

	// Accept the query either before or after the flags.
	var query string
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		query, args = args[0], args[1:]
	}
	if err := fs.Parse(args); err != nil {
		return err
	}
	if query == "" && fs.NArg() > 0 {
		query = strings.Join(fs.Args(), " ")
	}
	if strings.TrimSpace(query) == "" {
		return fmt.Errorf("search: query is required")
	}

	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return err
	}
	defer st.Close()

	p := &search.Pipeline{
		Store:       st,
		Embedder:    aimodel.NewOpenAIClient(cfg.AIBaseURL, cfg.EmbedModel),
		EmbedModel:  cfg.EmbedModel,
		QueryPrefix: cfg.EmbedQueryPrefix,
	}
	resp, err := p.Search(ctx, query, *strategy, strings.ToUpper(*site), *topN)
	if err != nil {
		return err
	}

	if *byDocs {
		resp.Results = rollupDocs(resp.Results, *topN)
	}
	if *asJSON {
		enc := json.NewEncoder(os.Stdout)
		enc.SetIndent("", "  ")
		return enc.Encode(resp)
	}
	printHuman(resp)
	return nil
}

// rollupDocs keeps each document's best-ranked chunk, re-ranked.
func rollupDocs(rs []search.Result, topN int) []search.Result {
	seen := map[string]bool{}
	var out []search.Result
	for _, r := range rs {
		if seen[r.Hit.DocumentID] {
			continue
		}
		seen[r.Hit.DocumentID] = true
		r.Rank = len(out) + 1
		out = append(out, r)
		if topN > 0 && len(out) == topN {
			break
		}
	}
	return out
}

func printHuman(resp *search.Response) {
	fmt.Printf("query: %q  strategy=%s", resp.Query, resp.Strategy)
	if resp.Site != "" {
		fmt.Printf("  site=%s", resp.Site)
	}
	fmt.Printf("  (embed %dms, lex %dms, vec %dms)\n\n",
		resp.LatencyMS["embed"], resp.LatencyMS["lexical"], resp.LatencyMS["vector"])
	if len(resp.Results) == 0 {
		fmt.Println("no results")
		return
	}
	for _, r := range resp.Results {
		arms := ""
		if r.LexRank > 0 {
			arms += fmt.Sprintf(" lex#%d", r.LexRank)
		}
		if r.VecRank > 0 {
			arms += fmt.Sprintf(" vec#%d", r.VecRank)
		}
		if r.IDRank > 0 {
			arms += fmt.Sprintf(" id#%d", r.IDRank)
		}
		fmt.Printf("%2d. %-42s rrf=%.4f%s\n", r.Rank, r.Hit.ChunkID, r.RRF, arms)
		fmt.Printf("    %s  [%s, authority %d, %s]\n", r.Hit.Title, r.Hit.DocumentID, r.Hit.Authority, r.Hit.Status)
		snippet := strings.ReplaceAll(r.Hit.Snippet, "\n", " ")
		if len(snippet) > 160 {
			snippet = snippet[:160] + "..."
		}
		fmt.Printf("    %s\n", snippet)
	}
}
