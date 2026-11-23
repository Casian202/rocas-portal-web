-- Generic GDPR retention marker columns (Art. 5(1)(e))
--
-- These columns are added to every table that holds time-bounded PII so
-- that the retention checker task (backend/tasks/retention_checker.py)
-- can flag expired rows without physically deleting them. Actual deletion
-- happens only after admin confirmation via the /api/admin/retention/*
-- endpoints, giving operators a chance to spot accidental over-retention.
--
-- retention_period_days documents the legal retention period in one place
-- (config source of truth is docs/gdpr-retention-policy.md). It's nullable
-- because not every table is retention-bound (e.g. sla lookups).

ALTER TABLE users ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE tickets ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE comments ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE comments ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE user_login_activities ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE user_login_activities ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE ai_chat_sessions ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE ai_chat_sessions ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE video_progress ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE video_progress ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE document_progress ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE document_progress ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

ALTER TABLE notifications ADD COLUMN IF NOT EXISTS retention_expired BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS retention_expired_at TIMESTAMP NULL;

-- Index for fast "find expired rows" queries
CREATE INDEX IF NOT EXISTS idx_users_retention_expired ON users (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_tickets_retention_expired ON tickets (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_comments_retention_expired ON comments (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_user_login_activities_retention_expired ON user_login_activities (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_ai_chat_sessions_retention_expired ON ai_chat_sessions (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_video_progress_retention_expired ON video_progress (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_document_progress_retention_expired ON document_progress (retention_expired) WHERE retention_expired = TRUE;
CREATE INDEX IF NOT EXISTS idx_notifications_retention_expired ON notifications (retention_expired) WHERE retention_expired = TRUE;