-- Migration: Add AI message quota system
-- Adds configurable quota limits to ai_settings and creates ai_message_quotas tracking table

-- Add quota configuration columns to ai_settings
ALTER TABLE ai_settings ADD COLUMN IF NOT EXISTS quota_limit_user INTEGER DEFAULT 30;
ALTER TABLE ai_settings ADD COLUMN IF NOT EXISTS quota_limit_admin INTEGER DEFAULT 80;
ALTER TABLE ai_settings ADD COLUMN IF NOT EXISTS quota_extension_amount INTEGER DEFAULT 10;

-- Create ai_message_quotas table for tracking daily message usage per user
CREATE TABLE IF NOT EXISTS ai_message_quotas (
    id VARCHAR PRIMARY KEY,
    user_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_email VARCHAR NOT NULL,
    quota_date DATE NOT NULL,
    messages_used INTEGER DEFAULT 0,
    base_limit INTEGER DEFAULT 30,
    extended BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Unique constraint: one quota record per user per day
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_quota_date ON ai_message_quotas(user_id, quota_date);

-- Index for faster lookups by user_id
CREATE INDEX IF NOT EXISTS idx_ai_message_quotas_user_id ON ai_message_quotas(user_id);

-- Index for date-based queries and cleanup
CREATE INDEX IF NOT EXISTS idx_ai_message_quotas_date ON ai_message_quotas(quota_date);
