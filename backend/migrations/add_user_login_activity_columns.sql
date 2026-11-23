-- Migration: Add missing columns to user_login_activities table
-- Fixes 500 errors on /api/users/heartbeat and /api/admin/application-agents

DO $$
BEGIN
    -- Add current_ticket_id column if not present
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'user_login_activities' AND column_name = 'current_ticket_id'
    ) THEN
        ALTER TABLE user_login_activities ADD COLUMN current_ticket_id VARCHAR NULL;
        RAISE NOTICE 'Column current_ticket_id added to user_login_activities';
    ELSE
        RAISE NOTICE 'Column current_ticket_id already exists in user_login_activities';
    END IF;

    -- Add last_activity column if not present
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'user_login_activities' AND column_name = 'last_activity'
    ) THEN
        ALTER TABLE user_login_activities ADD COLUMN last_activity TIMESTAMP NULL;
        RAISE NOTICE 'Column last_activity added to user_login_activities';
    ELSE
        RAISE NOTICE 'Column last_activity already exists in user_login_activities';
    END IF;
END $$;

-- Verify
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'user_login_activities'
ORDER BY ordinal_position;
