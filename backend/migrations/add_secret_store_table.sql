-- CRIT-2: Encrypted secret store for SMTP credentials and other secrets.
CREATE TABLE IF NOT EXISTS secrets_store (
    key TEXT PRIMARY KEY,
    encrypted_value BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index for faster lookups
CREATE INDEX IF NOT EXISTS idx_secrets_store_key ON secrets_store(key);
