-- Read-only logins for programs that only watch the Bridge (src/Monitor.php). Kept apart from api_tokens, so one
-- of these can never submit, claim, or read a task anywhere else.
CREATE TABLE IF NOT EXISTS monitor_tokens (
    id         TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,     -- sha256 of the bearer token
    label      TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    revoked    INTEGER NOT NULL DEFAULT 0
);
