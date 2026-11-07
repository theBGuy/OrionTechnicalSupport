package httpapi

import (
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"strings"
)

// handleWebUI serves the built console (ORION_WEB_DIR) same-origin with the
// API, which is what makes the cookie and the /original viewer work with no
// CORS or proxy. Files resolve only inside the web dir (OpenInRoot), there is
// no directory listing, and unknown paths 404 — the console is a single page,
// so nothing needs an index.html fallback.
func (s *Server) handleWebUI(w http.ResponseWriter, r *http.Request) {
	p := strings.TrimPrefix(path.Clean("/"+r.URL.Path), "/")
	if p == "" {
		p = "index.html"
	}
	if strings.Contains(p, "..") {
		http.NotFound(w, r)
		return
	}
	f, err := os.OpenInRoot(s.cfg.WebDir, filepath.FromSlash(p))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil || info.IsDir() {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("X-Content-Type-Options", "nosniff")
	if p == "index.html" {
		// The entry document must revalidate so a rebuilt UI is picked up;
		// the hashed assets it references are immutable by name.
		w.Header().Set("Cache-Control", "no-cache")
	}
	http.ServeContent(w, r, p, info.ModTime(), f)
}

// registerWebUI mounts the UI only when a built console exists, so `serve`
// keeps working API-only from a checkout that never ran `npm run build`.
func (s *Server) registerWebUI() {
	if s.cfg.WebDir == "" {
		return
	}
	if _, err := os.Stat(filepath.Join(s.cfg.WebDir, "index.html")); err != nil {
		if errors.Is(err, fs.ErrNotExist) {
			log.Printf("web UI not found at %s (no index.html); serving API only", s.cfg.WebDir)
		} else {
			log.Printf("web UI dir %s unreadable (%v); serving API only", s.cfg.WebDir, err)
		}
		return
	}
	s.mux.HandleFunc("GET /", s.handleWebUI)
	log.Printf("serving web UI from %s", s.cfg.WebDir)
}
