-- Migrație: Actualizare foreign keys pentru a suporta ștergerea utilizatorilor
-- Acest script adaugă ON DELETE CASCADE/SET NULL la toate foreign key-urile care referă tabela users

-- ============================================================
-- 1. user_login_activities - CASCADE (șterge activitățile de login)
-- ============================================================
ALTER TABLE user_login_activities 
    DROP CONSTRAINT IF EXISTS user_login_activities_user_id_fkey;
ALTER TABLE user_login_activities 
    ADD CONSTRAINT user_login_activities_user_id_fkey 
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ============================================================
-- 2. notifications - CASCADE (șterge notificările)
-- ============================================================
ALTER TABLE notifications 
    DROP CONSTRAINT IF EXISTS notifications_user_id_fkey;
ALTER TABLE notifications 
    ADD CONSTRAINT notifications_user_id_fkey 
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ============================================================
-- 3. application_agents - CASCADE (șterge alocările de agent)
-- ============================================================
ALTER TABLE application_agents 
    DROP CONSTRAINT IF EXISTS application_agents_user_id_fkey;
ALTER TABLE application_agents 
    ADD CONSTRAINT application_agents_user_id_fkey 
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ============================================================
-- 4. video_progress - CASCADE (șterge progresul video)
-- ============================================================
ALTER TABLE video_progress 
    DROP CONSTRAINT IF EXISTS video_progress_user_id_fkey;
ALTER TABLE video_progress 
    ADD CONSTRAINT video_progress_user_id_fkey 
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ============================================================
-- 5. document_progress - CASCADE (șterge progresul documente)
-- ============================================================
ALTER TABLE document_progress 
    DROP CONSTRAINT IF EXISTS document_progress_user_id_fkey;
ALTER TABLE document_progress 
    ADD CONSTRAINT document_progress_user_id_fkey 
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ============================================================
-- 6. tickets.requester_id - SET NULL (păstrează tichetele, șterge referința)
-- ============================================================
-- Mai întâi facem coloana nullable dacă nu este deja
ALTER TABLE tickets ALTER COLUMN requester_id DROP NOT NULL;
ALTER TABLE tickets 
    DROP CONSTRAINT IF EXISTS tickets_requester_id_fkey;
ALTER TABLE tickets 
    ADD CONSTRAINT tickets_requester_id_fkey 
    FOREIGN KEY (requester_id) REFERENCES users(id) ON DELETE SET NULL;

-- ============================================================
-- 7. tickets.assigned_agent_id - SET NULL (păstrează tichetele)
-- ============================================================
ALTER TABLE tickets 
    DROP CONSTRAINT IF EXISTS tickets_assigned_agent_id_fkey;
ALTER TABLE tickets 
    ADD CONSTRAINT tickets_assigned_agent_id_fkey 
    FOREIGN KEY (assigned_agent_id) REFERENCES users(id) ON DELETE SET NULL;

-- ============================================================
-- 8. tickets.claimed_by_id - SET NULL (păstrează tichetele)
-- ============================================================
ALTER TABLE tickets 
    DROP CONSTRAINT IF EXISTS tickets_claimed_by_id_fkey;
ALTER TABLE tickets 
    ADD CONSTRAINT tickets_claimed_by_id_fkey 
    FOREIGN KEY (claimed_by_id) REFERENCES users(id) ON DELETE SET NULL;

-- ============================================================
-- 9. comments.author_id - SET NULL (păstrează comentariile)
-- ============================================================
-- Mai întâi facem coloana nullable dacă nu este deja
ALTER TABLE comments ALTER COLUMN author_id DROP NOT NULL;
ALTER TABLE comments 
    DROP CONSTRAINT IF EXISTS comments_author_id_fkey;
ALTER TABLE comments 
    ADD CONSTRAINT comments_author_id_fkey 
    FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE SET NULL;

-- ============================================================
-- 10. configuration_items.owner_id - SET NULL (păstrează assets)
-- ============================================================
ALTER TABLE configuration_items 
    DROP CONSTRAINT IF EXISTS configuration_items_owner_id_fkey;
ALTER TABLE configuration_items 
    ADD CONSTRAINT configuration_items_owner_id_fkey 
    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL;

-- Confirmăm modificările
SELECT 'Foreign keys actualizate cu succes pentru suport ștergere utilizatori!' as status;
