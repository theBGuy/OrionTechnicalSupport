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
	"net/http"
	"os"
	"strings"
	"text/tabwriter"
	"time"

	"orion-support/api/internal/aimodel"
	"orion-support/api/internal/answer"
	"orion-support/api/internal/config"
	"orion-support/api/internal/httpapi"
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
	case "ask":
		err = runAsk(ctx, cfg, os.Args[2:])
	case "user":
		err = runUser(ctx, cfg, os.Args[2:])
	case "serve":
		cancel() // the server manages its own lifetime, not the CLI timeout
		err = runServe(cfg, os.Args[2:])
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
  orion search <query> [--site SITE] [--strategy section] [--k 10] [--rerank] [--json] [--docs] [--as-user USER]
  orion ask <question> [--site SITE] [--strategy section] [--rerank] [--json] [--as-user USER]
  orion user add <username> --role technician|engineer|admin --password <p> [--sites A,B]
  orion user list
  orion user disable|enable <username>
  orion serve [--addr :8787]`)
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
	rerank := fs.Bool("rerank", false, "apply the LLM reranker to the fused candidates")
	asJSON := fs.Bool("json", false, "machine-readable output (used by the eval harness)")
	byDocs := fs.Bool("docs", false, "roll results up to unique documents")
	asUser := fs.String("as-user", "", "run as this user (site grant + role filter); empty = unrestricted")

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

	scope := strings.ToUpper(*site)
	viewer, err := viewerFor(ctx, st, *asUser, scope)
	if err != nil {
		return err
	}
	p := newPipeline(st, cfg, *rerank)
	resp, err := p.Search(ctx, viewer, query, *strategy, scope, *topN)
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

func runServe(cfg config.Config, args []string) error {
	fs := flag.NewFlagSet("serve", flag.ExitOnError)
	addr := fs.String("addr", ":8787", "listen address for the web console API")
	if err := fs.Parse(args); err != nil {
		return err
	}
	ctx := context.Background()
	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return err
	}
	defer st.Close()
	fmt.Printf("orion API listening on %s (db ok, ai %s)\n", *addr, cfg.AIBaseURL)
	srv := &http.Server{
		Addr:              *addr,
		Handler:           httpapi.New(st, cfg),
		ReadHeaderTimeout: 10 * time.Second,
	}
	return srv.ListenAndServe()
}

func newPipeline(st *store.Store, cfg config.Config, rerank bool) *search.Pipeline {
	client := aimodel.NewOpenAIClient(cfg.AIBaseURL, cfg.EmbedModel)
	p := &search.Pipeline{
		Store:       st,
		Embedder:    client,
		EmbedModel:  cfg.EmbedModel,
		QueryPrefix: cfg.EmbedQueryPrefix,
	}
	if rerank {
		p.Reranker = &aimodel.LLMReranker{Gen: client, Model: cfg.RerankModel, TopN: 10}
		p.RerankModel = cfg.RerankModel
	}
	return p
}

func runAsk(ctx context.Context, cfg config.Config, args []string) error {
	fs := flag.NewFlagSet("ask", flag.ExitOnError)
	site := fs.String("site", "", "site authorization scope (ALPHA|BRAVO|CHARLIE)")
	strategy := fs.String("strategy", "section", "chunking strategy: fixed|section|semantic")
	rerank := fs.Bool("rerank", false, "apply the LLM reranker before selecting evidence")
	asJSON := fs.Bool("json", false, "machine-readable output (used by the eval harness)")
	asUser := fs.String("as-user", "", "run as this user (site grant + role filter); empty = unrestricted")

	var question string
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		question, args = args[0], args[1:]
	}
	if err := fs.Parse(args); err != nil {
		return err
	}
	if question == "" && fs.NArg() > 0 {
		question = strings.Join(fs.Args(), " ")
	}
	if strings.TrimSpace(question) == "" {
		return fmt.Errorf("ask: question is required")
	}

	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return err
	}
	defer st.Close()

	scope := strings.ToUpper(*site)
	viewer, err := viewerFor(ctx, st, *asUser, scope)
	if err != nil {
		return err
	}
	client := aimodel.NewOpenAIClient(cfg.AIBaseURL, cfg.EmbedModel)
	a := &answer.Answerer{
		Store:    st,
		Pipeline: newPipeline(st, cfg, *rerank),
		Gen:      client,
		GenModel: cfg.GenModel,
	}
	ans, err := a.Ask(ctx, viewer, question, *strategy, scope)
	if err != nil {
		return err
	}
	if *asJSON {
		enc := json.NewEncoder(os.Stdout)
		enc.SetIndent("", "  ")
		return enc.Encode(ans)
	}
	fmt.Printf("status: %s   (generate %dms)\n\n%s\n", ans.Status, ans.LatencyMS["generate"], ans.Text)
	if len(ans.Citations) > 0 {
		fmt.Println("\ncitations:")
		for _, c := range ans.Citations {
			fmt.Printf("  - %s › %s\n", c.DocumentID, c.SectionID)
		}
	}
	for _, w := range ans.Warnings {
		fmt.Println("warning:", w)
	}
	return nil
}

// viewerFor resolves --as-user and enforces that user's site grant. An empty
// username returns the nil (unrestricted) Viewer, so runs without the flag
// behave exactly as they did before authorization existed.
func viewerFor(ctx context.Context, st *store.Store, username, site string) (*store.Viewer, error) {
	if username == "" {
		return nil, nil
	}
	u, err := st.GetUser(ctx, username)
	if err != nil {
		return nil, err
	}
	if u.Disabled {
		return nil, fmt.Errorf("user %q is disabled", username)
	}
	v := u.Viewer()
	if err := v.CheckSite(site); err != nil {
		return nil, err
	}
	return v, nil
}

// runUser is the only user-management surface: there are deliberately no
// admin HTTP endpoints. The password is a flag because stdin prompting can't
// be driven by the eval harness.
func runUser(ctx context.Context, cfg config.Config, args []string) error {
	if len(args) == 0 {
		return fmt.Errorf("user: subcommand required (add|list|disable|enable)")
	}
	sub, args := args[0], args[1:]
	switch sub {
	case "add", "list", "disable", "enable":
	default:
		return fmt.Errorf("user: unknown subcommand %q (add|list|disable|enable)", sub)
	}
	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return err
	}
	defer st.Close()

	switch sub {
	case "add":
		return runUserAdd(ctx, st, args)
	case "list":
		return runUserList(ctx, st)
	default:
		if len(args) != 1 {
			return fmt.Errorf("user %s: exactly one username is required", sub)
		}
		if err := st.SetUserDisabled(ctx, args[0], sub == "disable"); err != nil {
			return fmt.Errorf("user %s: %w", sub, err)
		}
		fmt.Printf("%sd %s\n", sub, args[0])
		return nil
	}
}

func runUserAdd(ctx context.Context, st *store.Store, args []string) error {
	fs := flag.NewFlagSet("user add", flag.ExitOnError)
	role := fs.String("role", "", "technician|engineer|admin")
	sitesFlag := fs.String("sites", "", "comma-separated site grant (ALPHA,BRAVO,CHARLIE); empty = COMMON only")
	password := fs.String("password", "", "initial password (required)")

	// Accept the username either before or after the flags.
	var username string
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		username, args = args[0], args[1:]
	}
	if err := fs.Parse(args); err != nil {
		return err
	}
	if username == "" && fs.NArg() > 0 {
		username = fs.Arg(0)
	}
	if strings.TrimSpace(username) == "" {
		return fmt.Errorf("user add: username is required")
	}
	if *password == "" {
		return fmt.Errorf("user add: --password is required")
	}
	var sites []string
	for _, s := range strings.Split(*sitesFlag, ",") {
		if s = strings.ToUpper(strings.TrimSpace(s)); s != "" {
			sites = append(sites, s)
		}
	}
	if err := st.AddUser(ctx, username, *role, sites, *password); err != nil {
		return fmt.Errorf("user add: %w", err)
	}
	fmt.Printf("added %s (%s; sites %s)\n", username, *role, siteList(sites))
	return nil
}

func runUserList(ctx context.Context, st *store.Store) error {
	users, err := st.ListUsers(ctx)
	if err != nil {
		return err
	}
	tw := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(tw, "USERNAME\tROLE\tSITES\tDISABLED\tCREATED")
	for _, u := range users {
		fmt.Fprintf(tw, "%s\t%s\t%s\t%t\t%s\n", u.Username, u.Role, siteList(u.AllowedSites),
			u.Disabled, u.CreatedAt.Local().Format("2006-01-02 15:04"))
	}
	return tw.Flush()
}

func siteList(sites []string) string {
	if len(sites) == 0 {
		return "(COMMON only)"
	}
	return strings.Join(sites, ",")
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
