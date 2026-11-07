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

	"github.com/jackc/pgx/v5"

	"orion-support/api/internal/store"
)

// originalTypes maps documents.source_format to the served Content-Type: the
// browser renders PDF and HTML natively, mail and config read as plain text.
var originalTypes = map[string]string{
	"pdf":         "application/pdf",
	"pdf_scanned": "application/pdf",
	"html":        "text/html; charset=utf-8",
	"eml":         "text/plain; charset=utf-8",
	"yaml":        "text/plain; charset=utf-8",
	"markdown":    "text/plain; charset=utf-8",
}

var quotedStringEscaper = strings.NewReplacer(`\`, `\\`, `"`, `\"`)

// handleOriginal serves a document's rendered source file. The file is found
// only through the scoped DB row, never from a client path, so it is visible
// exactly where GET /api/documents/{id} is and answers with the same 404.
func (s *Server) handleOriginal(w http.ResponseWriter, r *http.Request, v *store.Viewer) {
	site := strings.ToUpper(strings.TrimSpace(r.URL.Query().Get("site")))
	if err := v.CheckSite(site); err != nil {
		writeErr(w, http.StatusForbidden, err.Error())
		return
	}
	id := r.PathValue("id")
	// Document ids never contain path syntax; refusing it before the query
	// keeps a traversal probe away from both the database and the filesystem.
	if strings.ContainsAny(id, "/\\\x00") || strings.Contains(id, "..") {
		writeErr(w, http.StatusNotFound, errDocumentNotFound)
		return
	}
	file, format, err := s.store.GetDocumentSource(r.Context(), v, id, site)
	if errors.Is(err, pgx.ErrNoRows) {
		writeErr(w, http.StatusNotFound, errDocumentNotFound)
		return
	}
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	if file == "" {
		writeErr(w, http.StatusNotFound, "no original file is recorded for this document")
		return
	}
	// OpenInRoot also refuses a source_file resolving outside the corpus dir.
	// A visible row without its file is a deployment fault, hence 500, not 404.
	f, err := os.OpenInRoot(s.cfg.CorpusDir, filepath.FromSlash(file))
	if err != nil {
		log.Printf("original %s: open %s in %s: %v", id, file, s.cfg.CorpusDir, err)
		msg := "original file " + file + " could not be opened from the corpus directory (ORION_CORPUS_DIR)"
		if errors.Is(err, fs.ErrNotExist) {
			msg = "original file " + file + " is missing from the corpus directory (ORION_CORPUS_DIR)"
		}
		writeErr(w, http.StatusInternalServerError, msg)
		return
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	contentType, ok := originalTypes[format]
	if !ok {
		contentType = "application/octet-stream"
	}
	name := path.Base(file)
	h := w.Header()
	h.Set("Content-Type", contentType)
	h.Set("Content-Disposition", `inline; filename="`+quotedStringEscaper.Replace(name)+`"`)
	h.Set("X-Content-Type-Options", "nosniff")
	// Revalidate on every open: a cached copy would outlive the session or a
	// role change and skip the scoping above.
	h.Set("Cache-Control", "private, no-cache")
	if format == "html" {
		// Corpus HTML is served same-origin with the session cookie; the
		// sandbox keeps any script in it from running as the signed-in user.
		h.Set("Content-Security-Policy", "sandbox")
	}
	http.ServeContent(w, r, name, info.ModTime(), f)
}
