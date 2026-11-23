-- Add form_id and application_id to notifications table
-- Used for form-related notifications (navigate to form on click)
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS form_id VARCHAR;
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS application_id VARCHAR;
