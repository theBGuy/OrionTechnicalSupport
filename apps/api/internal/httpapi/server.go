// Package httpapi serves the web console. Thin JSON wrappers over the same
// pipeline/answerer the CLI uses — no retrieval or policy logic lives here,
// so the UI and the CLI cannot drift apart. This layer only resolves the
// session to a store.Viewer; the rules that viewer is subject to live in store.
package httpapi

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"

	"orion-support/api/internal/aimodel"
	"orion-support/api/internal/answer"
	"orion-support/api/internal/config"
	"orion-support/api/internal/search"
	"orion-support/api/internal/store"
)

type Server struct {
	store *store.Store
	cfg   config.Config
	mux   *http.ServeMux
}

func New(st *store.Store, cfg config.Config) *Server {
	s := &Server{store: st, cfg: cfg, mux: http.NewServeMux()}
	// health and login are the only routes reachable without a session.
	s.mux.HandleFunc("GET /api/health", s.handleHealth)
	s.mux.HandleFunc("POST /api/login", s.handleLogin)
	s.mux.HandleFunc("POST /api/logout", s.authed(s.handleLogout))
	s.mux.HandleFunc("GET /api/me", s.authed(s.handleMe))
	s.mux.HandleFunc("GET /api/meta", s.authed(s.handleMeta))
	s.mux.HandleFunc("POST /api/search", s.authed(s.handleSearch))
	s.mux.HandleFunc("POST /api/ask", s.authed(s.handleAsk))
	s.mux.HandleFunc("GET /api/documents/{id}", s.authed(s.handleDocument))
	s.mux.HandleFunc("GET /api/documents/{id}/original", s.authed(s.handleOriginal))
	s.registerWebUI()
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	// Dev CORS: the Vite dev server runs on another localhost port. Loopback
	// origins only; an offline deployment serves the built UI same-origin.
	origin := r.Header.Get("Origin")
	if strings.HasPrefix(origin, "http://localhost:") || strings.HasPrefix(origin, "http://127.0.0.1:") {
		w.Header().Set("Access-Control-Allow-Origin", origin)
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
	}
	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusNoContent)
		return
	}
	start := time.Now()
	s.mux.ServeHTTP(w, r)
	log.Printf("%s %s (%s)", r.Method, r.URL.Path, time.Since(start).Round(time.Millisecond))
}

func (s *Server) pipeline(rerank bool) *search.Pipeline {
	client := aimodel.NewOpenAIClient(s.cfg.AIBaseURL, s.cfg.EmbedModel)
	p := &search.Pipeline{
		Store:       s.store,
		Embedder:    client,
		EmbedModel:  s.cfg.EmbedModel,
		QueryPrefix: s.cfg.EmbedQueryPrefix,
	}
	if rerank {
		p.Reranker = &aimodel.LLMReranker{Gen: client, Model: s.cfg.RerankModel, TopN: 10}
		p.RerankModel = s.cfg.RerankModel
	}
	return p
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func writeErr(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
	if err := s.store.Pool.Ping(r.Context()); err != nil {
		writeErr(w, http.StatusServiceUnavailable, "database unreachable")
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// handleMeta gives the UI its option lists; the site list is the session
// user's grant, so the picker never offers a site the server would refuse.
func (s *Server) handleMeta(w http.ResponseWriter, _ *http.Request, v *store.Viewer) {
	writeJSON(w, http.StatusOK, map[string]any{
		"user":       userOf(v),
		"sites":      v.AllowedSites,
		"strategies": []string{"section", "semantic", "fixed"},
		"models": map[string]string{
			"embedding":  s.cfg.EmbedModel,
			"generation": s.cfg.GenModel,
			"rerank":     s.cfg.RerankModel,
		},
		"prompt_version": answer.PromptVersion,
	})
}

type searchRequest struct {
	Query    string `json:"query"`
	Site     string `json:"site"`
	Strategy string `json:"strategy"`
	Rerank   bool   `json:"rerank"`
	K        int    `json:"k"`
}

func (r *searchRequest) normalize() {
	if r.Strategy == "" {
		r.Strategy = "section"
	}
	if r.K <= 0 || r.K > 40 {
		r.K = 10
	}
	r.Site = strings.ToUpper(strings.TrimSpace(r.Site))
}

func (s *Server) handleSearch(w http.ResponseWriter, r *http.Request, v *store.Viewer) {
	var req searchRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil || strings.TrimSpace(req.Query) == "" {
		writeErr(w, http.StatusBadRequest, "body must be JSON with a non-empty query")
		return
	}
	req.normalize()
	if err := v.CheckSite(req.Site); err != nil {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	}
	resp, err := s.pipeline(req.Rerank).Search(r.Context(), v, req.Query, req.Strategy, req.Site, req.K)
	if err != nil {
		writeErr(w, http.StatusBadGateway, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, resp)
}

func (s *Server) handleAsk(w http.ResponseWriter, r *http.Request, v *store.Viewer) {
	var req searchRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil || strings.TrimSpace(req.Query) == "" {
		writeErr(w, http.StatusBadRequest, "body must be JSON with a non-empty query")
		return
	}
	req.normalize()
	if err := v.CheckSite(req.Site); err != nil {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	}
	a := &answer.Answerer{
		Store:    s.store,
		Pipeline: s.pipeline(req.Rerank),
		Gen:      aimodel.NewOpenAIClient(s.cfg.AIBaseURL, s.cfg.EmbedModel),
		GenModel: s.cfg.GenModel,
	}
	ans, err := a.Ask(r.Context(), v, req.Query, req.Strategy, req.Site)
	if err != nil {
		writeErr(w, http.StatusBadGateway, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, ans)
}

// errDocumentNotFound is the one answer for missing, role-hidden, and
// out-of-scope documents on every document route.
const errDocumentNotFound = "document not found or not in your site scope"

func (s *Server) handleDocument(w http.ResponseWriter, r *http.Request, v *store.Viewer) {
	site := strings.ToUpper(strings.TrimSpace(r.URL.Query().Get("site")))
	if err := v.CheckSite(site); err != nil {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	}
	// A document hidden from the viewer's role shares the out-of-scope 404, so
	// the response never confirms that a restricted document exists.
	view, err := s.store.GetDocumentView(r.Context(), v, r.PathValue("id"), site)
	if errors.Is(err, pgx.ErrNoRows) {
		writeErr(w, http.StatusNotFound, errDocumentNotFound)
		return
	}
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, view)
}
