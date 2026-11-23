-- Persist GDPR text version + generic key/value settings table in Postgres
--
-- The settings table is the durable source of truth for non-secret runtime
-- configuration (e.g. GDPR text version, site name, etc.). It replaces the
-- practice of storing the same data in backend/data/portal_settings.json,
-- which is fragile: that file is NOT covered by the Postgres backup/restore
-- flow, so on restore the version would be lost and every user would be
-- re-prompted to re-accept the GDPR text unnecessarily.
--
-- portal_settings.json remains the editor source (InterfaceEditor writes
-- there for the full pages/sites dictionaries), but the GDPR version is
-- mirrored into this table on every save, and accepted as the single
-- source of truth on read.

CREATE TABLE IF NOT EXISTS portal_settings (
    key VARCHAR(128) PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT NOW()
);
