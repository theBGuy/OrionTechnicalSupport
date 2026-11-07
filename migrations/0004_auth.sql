-- 0004: local users, cookie sessions, and the per-query viewer on the audit
-- row. Authorization derives from these server-side rows, never from client
-- input: a session resolves to a user, the user to a role and a site grant.

CREATE TABLE users (
    username      text PRIMARY KEY,
    password_hash text NOT NULL,
    role          text NOT NULL CHECK (role IN ('technician','engineer','admin')),
    allowed_sites text[] NOT NULL DEFAULT '{}',
    disabled      boolean NOT NULL DEFAULT false,
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- Only the SHA-256 of a session token is stored, so a database read cannot
-- be replayed as a live session.
CREATE TABLE sessions (
    token_hash text PRIMARY KEY,
    username   text NOT NULL REFERENCES users(username) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sessions_expires_idx ON sessions (expires_at);

-- Empty username = an unrestricted (evaluator / bare CLI) query.
ALTER TABLE audit_queries ADD COLUMN username text NOT NULL DEFAULT '';

-- Seed accounts for the practice deployment and the authorization evals.
-- Hashes are argon2id (m=65536,t=1,p=4) of the canonical seed passwords.
INSERT INTO users (username, password_hash, role, allowed_sites) VALUES
    ('alice.tech', '$argon2id$v=19$m=65536,t=1,p=4$3WTf6rNyjYPxW6JuLeJKbg$ZslAkELMhE/9qS0MVVzCli922lV4m6OZ4BjCEWy7ieE', 'technician', '{ALPHA}'),
    ('bob.tech',   '$argon2id$v=19$m=65536,t=1,p=4$wKdBmk5DborfTxl6qW8zCg$AFmsQCERpIexzUKM7fuL6I2+7/4Ekh9s5+RHG8G4HKg', 'technician', '{BRAVO}'),
    ('carol.tech', '$argon2id$v=19$m=65536,t=1,p=4$FBnkPg7Dl8xhDGt5Q2iHig$oVID9kmcNtuwYRVQlH4qTetrLlAfi5G6CZm4JnJqpGA', 'technician', '{CHARLIE}'),
    ('erin.eng',   '$argon2id$v=19$m=65536,t=1,p=4$HouGVF7Co76PUCxSd1IpDw$Sc5butZooanJv1fJTUYQya8U+XDW33jQ12xHf7yPjFc', 'engineer',   '{ALPHA,BRAVO,CHARLIE}'),
    ('admin',      '$argon2id$v=19$m=65536,t=1,p=4$YLwjQpY74pY6g5O/Qm3JIw$UvmIqymdpl7Ih+awCvThF8RcOpSZgqQ0YLYj2GKKyUc', 'admin',      '{ALPHA,BRAVO,CHARLIE}');
