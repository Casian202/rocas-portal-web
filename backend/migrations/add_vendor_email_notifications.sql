-- Add email_notifications_enabled column to third_party_users
ALTER TABLE third_party_users ADD COLUMN IF NOT EXISTS email_notifications_enabled BOOLEAN DEFAULT true NOT NULL;
