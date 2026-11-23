-- Migrație pentru tracking activitate tichet
-- Adaugă câmpuri pentru a urmări ce tichet are deschis un utilizator

ALTER TABLE user_login_activities 
ADD COLUMN IF NOT EXISTS current_ticket_id VARCHAR NULL;

ALTER TABLE user_login_activities 
ADD COLUMN IF NOT EXISTS last_activity TIMESTAMP NULL;

-- Indexează pentru performance la query-uri de status
CREATE INDEX IF NOT EXISTS idx_user_login_activities_current_ticket 
ON user_login_activities(current_ticket_id) 
WHERE current_ticket_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_user_login_activities_last_activity 
ON user_login_activities(last_activity);
