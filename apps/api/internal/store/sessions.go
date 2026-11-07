package store

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
)

// SessionTTL is fixed from creation, not sliding: a stolen cookie stops
// working on schedule no matter how actively it is used.
const SessionTTL = 7 * 24 * time.Hour

// ErrNoSession covers unknown, expired, and disabled-account sessions. It is
// an error rather than a nil Viewer because a nil Viewer means unrestricted.
var ErrNoSession = errors.New("no valid session")

func tokenHash(token string) string {
	sum := sha256.Sum256([]byte(token))
	return hex.EncodeToString(sum[:])
}

// CreateSession returns the raw token for the cookie; only its SHA-256 is
// stored. Expired rows are purged here so the table stays bounded without a
// background job.
func (s *Store) CreateSession(ctx context.Context, username string) (string, time.Time, error) {
	raw := make([]byte, 32)
	if _, err := rand.Read(raw); err != nil {
		return "", time.Time{}, err
	}
	token := base64.RawURLEncoding.EncodeToString(raw)
	expires := time.Now().Add(SessionTTL)
	if _, err := s.Pool.Exec(ctx, `DELETE FROM sessions WHERE expires_at <= now()`); err != nil {
		return "", time.Time{}, err
	}
	if _, err := s.Pool.Exec(ctx,
		`INSERT INTO sessions (token_hash, username, expires_at) VALUES ($1, $2, $3)`,
		tokenHash(token), username, expires); err != nil {
		return "", time.Time{}, err
	}
	return token, expires, nil
}

// SessionViewer resolves a cookie token to its Viewer. A disabled account's
// sessions stop resolving immediately, without waiting for expiry.
func (s *Store) SessionViewer(ctx context.Context, token string) (*Viewer, error) {
	var v Viewer
	err := s.Pool.QueryRow(ctx, `
		SELECT u.username, u.role, u.allowed_sites
		FROM sessions s
		JOIN users u USING (username)
		WHERE s.token_hash = $1 AND s.expires_at > now() AND NOT u.disabled`,
		tokenHash(token)).Scan(&v.Username, &v.Role, &v.AllowedSites)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, ErrNoSession
	}
	if err != nil {
		return nil, err
	}
	v.AllowedSites = sortedSites(v.AllowedSites)
	return &v, nil
}

func (s *Store) DeleteSession(ctx context.Context, token string) error {
	_, err := s.Pool.Exec(ctx, `DELETE FROM sessions WHERE token_hash = $1`, tokenHash(token))
	return err
}
