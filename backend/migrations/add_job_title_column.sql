-- Add job_title column to users table
-- This migration adds the job_title field from Entra ID

-- Check if column exists, add if not
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'users' AND column_name = 'job_title'
    ) THEN
        ALTER TABLE users ADD COLUMN job_title VARCHAR(255);
        RAISE NOTICE 'Column job_title added to users table';
    ELSE
        RAISE NOTICE 'Column job_title already exists in users table';
    END IF;
END $$;