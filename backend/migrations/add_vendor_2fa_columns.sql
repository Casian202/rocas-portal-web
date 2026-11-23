-- Add 2FA and temp password columns to third_party_users table
ALTER TABLE third_party_users ADD COLUMN IF NOT EXISTS two_factor_enabled BOOLEAN DEFAULT false;
ALTER TABLE third_party_users ADD COLUMN IF NOT EXISTS is_temp_password BOOLEAN DEFAULT false;
