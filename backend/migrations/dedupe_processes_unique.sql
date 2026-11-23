-- Migration: Dedupe processes + add UNIQUE(name, category) to prevent future dupes
-- Date: 2026-08-04
-- Reason: old seed_default_processes.sql was run manually multiple times before
-- the WHERE NOT EXISTS guard was added, leaving duplicate rows in the
-- processes table. This migration:
--   1. Deletes duplicate rows keeping the oldest (lowest created_date, then id)
--   2. Adds a UNIQUE INDEX on (name, category) so future re-runs cannot dup
--
-- Idempotent: safe to re-run.

BEGIN;

-- 1) Identify duplicates (same name + category, more than one row)
--    Keep the oldest one (smallest created_date; tiebreak by id).
WITH ranked AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            PARTITION BY name, category
            ORDER BY created_date ASC, id ASC
        ) AS rn
    FROM processes
),
to_delete AS (
    SELECT id FROM ranked WHERE rn > 1
)
DELETE FROM processes
WHERE id IN (SELECT id FROM to_delete);

-- 2) Add the unique index that prevents re-introduction of duplicates
CREATE UNIQUE INDEX IF NOT EXISTS uq_processes_name_category
    ON processes (name, category);

COMMIT;
