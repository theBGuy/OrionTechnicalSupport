package store

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/base64"
	"errors"
	"fmt"
	"slices"
	"sort"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"golang.org/x/crypto/argon2"
)

// Viewer is the authorization context derived from a session (HTTP) or
// --as-user (CLI). A nil *Viewer means unrestricted: the evaluator and the
// bare CLI bypass authorization deliberately.
type Viewer struct {
	Username     string
	Role         string // technician | engineer | admin
	AllowedSites []string
}

// CheckSite enforces the site grant. It is a handler/CLI gate rather than a
// SQL filter so a denied site answers with an explicit refusal instead of
// silently degrading to COMMON-only results. An empty site is COMMON only.
func (v *Viewer) CheckSite(site string) error {
	if v == nil || site == "" || slices.Contains(v.AllowedSites, site) {
		return nil
	}
	return fmt.Errorf("site %s is not in your grant", site)
}

// Name is the audit identity: empty for the unrestricted (nil) viewer.
func (v *Viewer) Name() string {
	if v == nil {
		return ""
	}
	return v.Username
}

// classFilter hides unapproved notes and field notes from technicians, in the
// same WHERE layer as site scoping. It fails closed: only the roles known to
// see every class skip it, so an unexpected role is treated as a technician.
func classFilter(v *Viewer, docAlias string) string {
	if v == nil || v.Role == "engineer" || v.Role == "admin" {
		return ""
	}
	return " AND NOT (" + docAlias + ".status = 'unapproved' OR " + docAlias + ".document_type = 'field_note')"
}

var (
	ErrUserNotFound       = errors.New("user not found")
	ErrInvalidCredentials = errors.New("invalid credentials")
)

type User struct {
	Username     string
	PasswordHash string
	Role         string
	AllowedSites []string
	Disabled     bool
	CreatedAt    time.Time
}

func (u *User) Viewer() *Viewer {
	return &Viewer{Username: u.Username, Role: u.Role, AllowedSites: u.AllowedSites}
}

const userColumns = `username, password_hash, role, allowed_sites, disabled, created_at`

func scanUser(row pgx.Row) (*User, error) {
	var u User
	if err := row.Scan(&u.Username, &u.PasswordHash, &u.Role, &u.AllowedSites, &u.Disabled, &u.CreatedAt); err != nil {
		return nil, err
	}
	u.AllowedSites = sortedSites(u.AllowedSites)
	return &u, nil
}

// sortedSites is sorted and never nil, so the API's "sites" is a stable JSON
// array rather than null for a COMMON-only user.
func sortedSites(sites []string) []string {
	if sites == nil {
		return []string{}
	}
	sort.Strings(sites)
	return sites
}

func (s *Store) GetUser(ctx context.Context, username string) (*User, error) {
	u, err := scanUser(s.Pool.QueryRow(ctx,
		`SELECT `+userColumns+` FROM users WHERE username = $1`, username))
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, fmt.Errorf("user %q: %w", username, ErrUserNotFound)
	}
	return u, err
}

func (s *Store) ListUsers(ctx context.Context) ([]User, error) {
	rows, err := s.Pool.Query(ctx, `SELECT `+userColumns+` FROM users ORDER BY username`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []User
	for rows.Next() {
		u, err := scanUser(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, *u)
	}
	return out, rows.Err()
}

func (s *Store) AddUser(ctx context.Context, username, role string, sites []string, password string) error {
	if role != "technician" && role != "engineer" && role != "admin" {
		return fmt.Errorf("role must be technician, engineer, or admin (got %q)", role)
	}
	hash, err := HashPassword(password)
	if err != nil {
		return err
	}
	_, err = s.Pool.Exec(ctx, `
		INSERT INTO users (username, password_hash, role, allowed_sites)
		VALUES ($1, $2, $3, coalesce($4::text[],'{}'))`, username, hash, role, sites)
	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) && pgErr.Code == "23505" {
		return fmt.Errorf("user %q already exists", username)
	}
	return err
}

// SetUserDisabled toggles an account. Disabling also revokes its sessions so
// a later re-enable cannot revive a session issued before the disable.
func (s *Store) SetUserDisabled(ctx context.Context, username string, disabled bool) error {
	tx, err := s.Pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback(ctx) }()
	tag, err := tx.Exec(ctx, `UPDATE users SET disabled = $2 WHERE username = $1`, username, disabled)
	if err != nil {
		return err
	}
	if tag.RowsAffected() == 0 {
		return fmt.Errorf("user %q: %w", username, ErrUserNotFound)
	}
	if disabled {
		if _, err := tx.Exec(ctx, `DELETE FROM sessions WHERE username = $1`, username); err != nil {
			return err
		}
	}
	return tx.Commit(ctx)
}

// dummyHash is verified when the username is unknown so that path costs the
// same argon2id work as a wrong password and timing doesn't reveal which
// usernames exist. Its plaintext is random and was discarded.
const dummyHash = "$argon2id$v=19$m=65536,t=1,p=4$a0kH3u/BghoHR7pkypwdKw$ciHJFLwt8GbYWnujBvsbpdxUH4EeHLyHhUH7qR13/bE"

// Authenticate answers ErrInvalidCredentials for an unknown user, a wrong
// password, and a disabled account alike, so callers cannot distinguish them.
func (s *Store) Authenticate(ctx context.Context, username, password string) (*Viewer, error) {
	u, err := s.GetUser(ctx, username)
	if errors.Is(err, ErrUserNotFound) {
		_, _ = VerifyPassword(dummyHash, password)
		return nil, ErrInvalidCredentials
	}
	if err != nil {
		return nil, err
	}
	ok, err := VerifyPassword(u.PasswordHash, password)
	if err != nil {
		return nil, fmt.Errorf("verify password for %q: %w", username, err)
	}
	if !ok || u.Disabled {
		return nil, ErrInvalidCredentials
	}
	return u.Viewer(), nil
}

// argon2id parameters; the encoded hash carries them, so verification reads
// them back from the hash rather than from these constants.
const (
	argonTime    = 1
	argonMemory  = 64 * 1024 // KiB
	argonThreads = 4
	argonSaltLen = 16
	argonKeyLen  = 32
)

// HashPassword returns the self-describing PHC string
// $argon2id$v=19$m=65536,t=1,p=4$<salt>$<key> (unpadded standard base64).
func HashPassword(password string) (string, error) {
	salt := make([]byte, argonSaltLen)
	if _, err := rand.Read(salt); err != nil {
		return "", err
	}
	key := argon2.IDKey([]byte(password), salt, argonTime, argonMemory, argonThreads, argonKeyLen)
	return fmt.Sprintf("$argon2id$v=%d$m=%d,t=%d,p=%d$%s$%s", argon2.Version,
		argonMemory, argonTime, argonThreads,
		base64.RawStdEncoding.EncodeToString(salt), base64.RawStdEncoding.EncodeToString(key)), nil
}

func VerifyPassword(encoded, password string) (bool, error) {
	parts := strings.Split(encoded, "$")
	if len(parts) != 6 || parts[1] != "argon2id" {
		return false, errors.New("not an argon2id hash")
	}
	var version int
	if _, err := fmt.Sscanf(parts[2], "v=%d", &version); err != nil || version != argon2.Version {
		return false, fmt.Errorf("unsupported argon2 version %q", parts[2])
	}
	var mem, iters uint32
	var threads uint8
	if _, err := fmt.Sscanf(parts[3], "m=%d,t=%d,p=%d", &mem, &iters, &threads); err != nil {
		return false, fmt.Errorf("argon2 params %q: %w", parts[3], err)
	}
	salt, err := base64.RawStdEncoding.DecodeString(parts[4])
	if err != nil {
		return false, fmt.Errorf("argon2 salt: %w", err)
	}
	want, err := base64.RawStdEncoding.DecodeString(parts[5])
	if err != nil {
		return false, fmt.Errorf("argon2 key: %w", err)
	}
	got := argon2.IDKey([]byte(password), salt, iters, mem, threads, uint32(len(want)))
	return subtle.ConstantTimeCompare(got, want) == 1, nil
}
