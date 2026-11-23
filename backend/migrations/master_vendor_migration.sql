-- =============================================================================
-- MASTER VENDOR MIGRATION SCRIPT
-- Safe to run on any version of the database (all statements use IF NOT EXISTS).
-- Apply this script on the server to bring an old deployment up to date.
--
-- Includes:
--   1. Vendor Collaboration Tables (third_party_users, vendor_tickets, etc.)
--   2. SLA Extension fields on the main tickets table
--   3. Vendor ticket reopen workflow fields
--   4. Vendor-initiated SLA extension request fields
-- =============================================================================

-- ----------------------------------------------------------------------------
-- STEP 1: Third Party Users table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS third_party_users (
    id VARCHAR PRIMARY KEY,
    username VARCHAR UNIQUE NOT NULL,
    full_name VARCHAR NOT NULL,
    email VARCHAR,
    company VARCHAR,
    phone VARCHAR,
    password_hash VARCHAR NOT NULL,
    password_expires_at TIMESTAMP NOT NULL,
    application_id VARCHAR NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    linked_user_id VARCHAR REFERENCES users(id) ON DELETE SET NULL,
    created_date TIMESTAMP DEFAULT NOW(),
    created_by VARCHAR,
    updated_date TIMESTAMP DEFAULT NOW(),
    last_login TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_third_party_users_application ON third_party_users(application_id);
CREATE INDEX IF NOT EXISTS idx_third_party_users_username ON third_party_users(username);

-- ----------------------------------------------------------------------------
-- STEP 2: Vendor Tickets (mirror tickets)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vendor_tickets (
    id VARCHAR PRIMARY KEY,
    original_ticket_id VARCHAR NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    vendor_id VARCHAR NOT NULL REFERENCES third_party_users(id) ON DELETE CASCADE,
    agent_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR NOT NULL,
    description TEXT NOT NULL,
    ticket_type VARCHAR NOT NULL,
    priority VARCHAR DEFAULT 'medium',
    status VARCHAR DEFAULT 'sent_to_vendor',
    sla_due_date TIMESTAMP,
    sla_breached BOOLEAN DEFAULT FALSE,
    agent_context TEXT,
    include_requester_in_chat BOOLEAN DEFAULT FALSE,
    application_id VARCHAR,
    application_name VARCHAR,
    created_date TIMESTAMP DEFAULT NOW(),
    updated_date TIMESTAMP DEFAULT NOW(),
    claimed_date TIMESTAMP,
    resolved_date TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_vendor_tickets_original ON vendor_tickets(original_ticket_id);
CREATE INDEX IF NOT EXISTS idx_vendor_tickets_vendor ON vendor_tickets(vendor_id);

-- ----------------------------------------------------------------------------
-- STEP 3: Vendor Chat Messages
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vendor_chat_messages (
    id VARCHAR PRIMARY KEY,
    vendor_ticket_id VARCHAR NOT NULL REFERENCES vendor_tickets(id) ON DELETE CASCADE,
    sender_type VARCHAR NOT NULL,
    sender_id VARCHAR NOT NULL,
    sender_name VARCHAR NOT NULL,
    message TEXT NOT NULL,
    attachments JSON DEFAULT '[]',
    created_date TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_vendor_chat_ticket ON vendor_chat_messages(vendor_ticket_id);

-- ----------------------------------------------------------------------------
-- STEP 4: SLA Extension History
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sla_extension_history (
    id VARCHAR PRIMARY KEY,
    ticket_id VARCHAR NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    vendor_ticket_id VARCHAR REFERENCES vendor_tickets(id) ON DELETE SET NULL,
    extended_by_id VARCHAR NOT NULL,
    extended_by_name VARCHAR NOT NULL,
    old_due_date TIMESTAMP,
    new_due_date TIMESTAMP NOT NULL,
    reason TEXT NOT NULL,
    created_date TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_sla_extension_ticket ON sla_extension_history(ticket_id);

-- ----------------------------------------------------------------------------
-- STEP 5: Add vendor delegation columns to main tickets table
-- ----------------------------------------------------------------------------
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sent_to_vendor BOOLEAN DEFAULT FALSE;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS vendor_ticket_id VARCHAR;

-- ----------------------------------------------------------------------------
-- STEP 6: SLA extension tracking columns on main tickets table
-- (used when approving a vendor SLA extension request)
-- ----------------------------------------------------------------------------
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_original_due_date TIMESTAMP;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extended_by_id VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extended_by_name VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extension_reason TEXT;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extension_date TIMESTAMP;

-- ----------------------------------------------------------------------------
-- STEP 7: Vendor ticket – reopen workflow fields
-- ----------------------------------------------------------------------------
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS resolution_report TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_request_reason TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested_by VARCHAR(255);
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_rejected BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_rejected_reason TEXT;

-- ----------------------------------------------------------------------------
-- STEP 8: Vendor ticket – vendor-initiated SLA extension request fields
-- ----------------------------------------------------------------------------
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_requested BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_requested_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_new_due_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_reason TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_approved BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided_by VARCHAR;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extended_by_vendor_name VARCHAR;

-- =============================================================================
-- END OF MASTER VENDOR MIGRATION
-- =============================================================================
