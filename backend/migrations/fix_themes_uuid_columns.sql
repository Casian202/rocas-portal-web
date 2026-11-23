-- Migration: Ensure themes.id and themes.parent_theme_id are UUID
-- Date: 2026-07-13
-- Purpose: Defense-in-depth — if the themes table was ever created with VARCHAR
--          columns (e.g. via an older models.py that declared id as String),
--          this migration converts them to UUID to match the current schema.
--          This migration is idempotent: it checks the column type first and
--          only alters if needed.
--
--          Safe to re-run. Skips if columns are already UUID.

DO $$
DECLARE
    id_type TEXT;
    parent_type TEXT;
    has_parent_fk BOOLEAN;
BEGIN
    -- Resolve current types
    SELECT data_type INTO id_type
    FROM information_schema.columns
    WHERE table_name = 'themes' AND column_name = 'id';

    SELECT data_type INTO parent_type
    FROM information_schema.columns
    WHERE table_name = 'themes' AND column_name = 'parent_theme_id';

    -- 1) themes.id → UUID
    IF id_type IS NOT NULL AND id_type <> 'uuid' THEN
        RAISE NOTICE 'Converting themes.id from % to UUID', id_type;

        -- Drop dependent foreign keys (parent_theme_id references themes.id)
        IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'themes_parent_theme_id_fkey'
        ) THEN
            ALTER TABLE themes DROP CONSTRAINT themes_parent_theme_id_fkey;
        END IF;

        -- Convert using USING cast (works for valid UUID strings)
        ALTER TABLE themes
            ALTER COLUMN id TYPE UUID USING id::uuid,
            ALTER COLUMN id SET DEFAULT gen_random_uuid();
    ELSE
        RAISE NOTICE 'themes.id is already UUID — skipping';
    END IF;

    -- 2) themes.parent_theme_id → UUID
    IF parent_type IS NOT NULL AND parent_type <> 'uuid' THEN
        RAISE NOTICE 'Converting themes.parent_theme_id from % to UUID', parent_type;

        ALTER TABLE themes
            ALTER COLUMN parent_theme_id TYPE UUID USING parent_theme_id::uuid;

        -- Re-create foreign key
        ALTER TABLE themes
            ADD CONSTRAINT themes_parent_theme_id_fkey
            FOREIGN KEY (parent_theme_id)
            REFERENCES themes(id)
            ON DELETE SET NULL;
    ELSE
        RAISE NOTICE 'themes.parent_theme_id is already UUID — skipping';
    END IF;
END
$$;
