package httpapi

import (
	"encoding/json"
	"errors"
	"net/http"
	"time"

	"orion-support/api/internal/store"
)

const sessionCookie = "orion_session"

// userPayload is the "user" object shared by /api/login, /api/me and /api/meta.
type userPayload struct {
	Username string   `json:"username"`
	Role     string   `json:"role"`
	Sites    []string `json:"sites"`
}

func userOf(v *store.Viewer) userPayload {
	return userPayload{Username: v.Username, Role: v.Role, Sites: v.AllowedSites}
}

// Secure is omitted because the console is served over localhost HTTP.
func setSessionCookie(w http.ResponseWriter, token string, expires time.Time) {
	http.SetCookie(w, &http.Cookie{
		Name: sessionCookie, Value: token, Path: "/", Expires: expires,
		MaxAge: int(store.SessionTTL.Seconds()), HttpOnly: true, SameSite: http.SameSiteLaxMode,
	})
}

func clearSessionCookie(w http.ResponseWriter) {
	http.SetCookie(w, &http.Cookie{
		Name: sessionCookie, Value: "", Path: "/", MaxAge: -1,
		HttpOnly: true, SameSite: http.SameSiteLaxMode,
	})
}

// authed is the session middleware. Handlers behind it receive a non-nil
// Viewer as a parameter rather than reading one from context, because a nil
// Viewer means unrestricted and the HTTP surface must never run as that.
func (s *Server) authed(h func(http.ResponseWriter, *http.Request, *store.Viewer)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		c, err := r.Cookie(sessionCookie)
		if err != nil || c.Value == "" {
			writeErr(w, http.StatusUnauthorized, "authentication required")
			return
		}
		v, err := s.store.SessionViewer(r.Context(), c.Value)
		if errors.Is(err, store.ErrNoSession) {
			clearSessionCookie(w)
			writeErr(w, http.StatusUnauthorized, "authentication required")
			return
		}
		if err != nil {
			writeErr(w, http.StatusInternalServerError, err.Error())
			return
		}
		h(w, r, v)
	}
}

// handleLogin exchanges credentials for a session cookie. Rate limiting, CSRF
// tokens, and password changes are deliberately out of scope: this is a local
// practice deployment, CORS is loopback-only, and the cookie is SameSite=Lax.
func (s *Server) handleLogin(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Username string `json:"username"`
		Password string `json:"password"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeErr(w, http.StatusBadRequest, "body must be JSON with username and password")
		return
	}
	v, err := s.store.Authenticate(r.Context(), req.Username, req.Password)
	if errors.Is(err, store.ErrInvalidCredentials) {
		writeErr(w, http.StatusUnauthorized, "invalid credentials")
		return
	}
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	token, expires, err := s.store.CreateSession(r.Context(), v.Username)
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	setSessionCookie(w, token, expires)
	writeJSON(w, http.StatusOK, map[string]any{"user": userOf(v)})
}

func (s *Server) handleLogout(w http.ResponseWriter, r *http.Request, _ *store.Viewer) {
	// authed already proved the cookie exists and resolves to a session.
	c, _ := r.Cookie(sessionCookie)
	if err := s.store.DeleteSession(r.Context(), c.Value); err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	clearSessionCookie(w)
	w.WriteHeader(http.StatusNoContent)
}

func (s *Server) handleMe(w http.ResponseWriter, _ *http.Request, v *store.Viewer) {
	writeJSON(w, http.StatusOK, map[string]any{"user": userOf(v)})
}
