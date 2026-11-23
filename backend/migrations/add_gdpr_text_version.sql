-- GDPR consent version tracking + self-service deletion request cooling-off
--
-- Purpose: when an admin edits the GDPR text in the Interface Editor, we bump
-- a version counter (stored in backend/data/portal_settings.json under
-- pages.GDPR.version). Users who already accepted an older version must be
-- re-prompted. gdpr_accepted_version stores which version each user accepted.
--
-- deletion_requested_at supports the self-service "right to erasure" request
-- flow: the user deactivates their own account immediately, and a super-admin
-- finalizes the hard delete after a cooling-off period (internal, corporate
-- tool - no automated hard-delete job).

ALTER TABLE users ADD COLUMN IF NOT EXISTS gdpr_accepted_version INTEGER;
ALTER TABLE users ADD COLUMN IF NOT EXISTS deletion_requested_at TIMESTAMP NULL;
