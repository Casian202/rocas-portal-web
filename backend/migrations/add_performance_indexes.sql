-- =================================================================
-- Performance Indexes Migration
-- Portal ITSM - Optimizare baza de date
-- =================================================================
-- Executati acest script pentru a adauga indexuri pentru performanta
-- ATENTIE: Rulati in perioada de mentenanta (poate dura cateva minute)
-- =================================================================

-- Verificare extensie pentru index-uri BRIN (pentru date)
-- CREATE EXTENSION IF NOT EXISTS btree_gist;

-- =================================================================
-- TICKETS TABLE - Cel mai important tabel
-- =================================================================

-- Index pentru status (filtru frecvent)
CREATE INDEX IF NOT EXISTS idx_tickets_status 
    ON tickets(status);

-- Index pentru priority (filtru frecvent)
CREATE INDEX IF NOT EXISTS idx_tickets_priority 
    ON tickets(priority);

-- Index pentru requester (cautare)
CREATE INDEX IF NOT EXISTS idx_tickets_requester_email 
    ON tickets(requester_email);

-- Index pentru created_at DESC (sortare cronologica)
CREATE INDEX IF NOT EXISTS idx_tickets_created_at 
    ON tickets(created_at DESC);

-- Index pentru SLA deadline (task-uri SLA checker)
CREATE INDEX IF NOT EXISTS idx_tickets_sla_deadline 
    ON tickets(sla_deadline) 
    WHERE status IN ('open', 'in_progress');

-- Index compus: application_id + status (dashboard per aplicatie)
CREATE INDEX IF NOT EXISTS idx_tickets_app_status 
    ON tickets(application_id, status);

-- Index compus: claimed_by + status (ticketele agentului)
CREATE INDEX IF NOT EXISTS idx_tickets_assigned_status 
    ON tickets(claimed_by_id, status) 
    WHERE claimed_by_id IS NOT NULL;

-- Index pentru ticket_type
CREATE INDEX IF NOT EXISTS idx_tickets_type 
    ON tickets(ticket_type);

-- =================================================================
-- VIDEO_PROGRESS TABLE
-- =================================================================

-- Index pentru user + application (progres utilizator per aplicatie)
CREATE INDEX IF NOT EXISTS idx_video_progress_user_app 
    ON video_progress(user_id, application_id);

-- Index pentru completed videos
CREATE INDEX IF NOT EXISTS idx_video_progress_completed 
    ON video_progress(user_id) 
    WHERE completed = true;

-- =================================================================
-- NOTIFICATIONS TABLE
-- =================================================================

-- Index pentru user + unread (notificari necitite)
CREATE INDEX IF NOT EXISTS idx_notifications_user_unread 
    ON notifications(user_id, is_read) 
    WHERE is_read = false;

-- Index pentru created_at (sortare)
CREATE INDEX IF NOT EXISTS idx_notifications_created_at 
    ON notifications(created_at DESC);

-- =================================================================
-- USER_LOGIN_ACTIVITIES TABLE
-- =================================================================

-- Index pentru login_date (rapoarte zilnice)
CREATE INDEX IF NOT EXISTS idx_user_login_date 
    ON user_login_activities(login_date DESC);

-- Index compus: user + date (istoric utilizator)
CREATE INDEX IF NOT EXISTS idx_user_login_user_date 
    ON user_login_activities(user_id, login_date);

-- =================================================================
-- USERS TABLE
-- =================================================================

-- Index pentru email (login, cautare)
CREATE INDEX IF NOT EXISTS idx_users_email 
    ON users(email);

-- Index pentru is_active
CREATE INDEX IF NOT EXISTS idx_users_active 
    ON users(is_active) 
    WHERE is_active = true;

-- =================================================================
-- APPLICATIONS TABLE
-- =================================================================

-- Index pentru is_active
CREATE INDEX IF NOT EXISTS idx_applications_active 
    ON applications(is_active) 
    WHERE is_active = true;

-- =================================================================
-- TICKET_ACTIVITIES TABLE
-- =================================================================

-- Index pentru ticket_id (istoric ticket)
CREATE INDEX IF NOT EXISTS idx_ticket_activities_ticket 
    ON ticket_activities(ticket_id);

-- Index pentru created_at
CREATE INDEX IF NOT EXISTS idx_ticket_activities_created 
    ON ticket_activities(created_at DESC);

-- =================================================================
-- TICKET_ATTACHMENTS TABLE  
-- =================================================================

-- Index pentru ticket_id
CREATE INDEX IF NOT EXISTS idx_ticket_attachments_ticket 
    ON ticket_attachments(ticket_id);

-- =================================================================
-- WORKFLOW_APPROVALS TABLE
-- =================================================================

-- Index pentru status (pending approvals)
CREATE INDEX IF NOT EXISTS idx_workflow_approvals_status 
    ON workflow_approvals(status) 
    WHERE status = 'pending';

-- =================================================================
-- ANALYZE - Actualizeaza statisticile pentru query planner
-- =================================================================

ANALYZE tickets;
ANALYZE notifications;
ANALYZE video_progress;
ANALYZE user_login_activities;
ANALYZE users;
ANALYZE applications;

-- =================================================================
-- VERIFICARE INDEXURI CREATE
-- =================================================================

-- Ruleaza aceasta comanda pentru a vedea toate indexurile:
-- SELECT tablename, indexname, indexdef 
-- FROM pg_indexes 
-- WHERE schemaname = 'public' 
-- ORDER BY tablename, indexname;

-- =================================================================
-- END OF MIGRATION
-- =================================================================
