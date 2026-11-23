-- Migration: Add author_role to comments table
-- This allows displaying admin/super_admin badges on comments

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'comments' AND column_name = 'author_role'
    ) THEN
        ALTER TABLE comments ADD COLUMN author_role VARCHAR(50);
    END IF;
END $$;
