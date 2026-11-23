-- Migration: Add application user access control
-- Date: 2026-02-16
-- Description: Adds visibility field to applications and creates application_user_access table

-- Add visibility column to applications (default 'all' = visible to everyone)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'applications' AND column_name = 'visibility'
    ) THEN
        ALTER TABLE applications ADD COLUMN visibility VARCHAR DEFAULT 'all';
        -- Update existing applications to be visible to all
        UPDATE applications SET visibility = 'all' WHERE visibility IS NULL;
    END IF;
END $$;

-- Create application_user_access table
CREATE TABLE IF NOT EXISTS application_user_access (
    id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    user_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    granted_by VARCHAR,
    created_date TIMESTAMP DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_app_user_access_app_id ON application_user_access(application_id);
CREATE INDEX IF NOT EXISTS idx_app_user_access_user_id ON application_user_access(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_app_user_access_unique ON application_user_access(application_id, user_id);
