-- Vendor Collaboration Module Migration
-- Adds third-party user management, vendor tickets, vendor chat, and SLA extension history

-- 1. Third Party Users table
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

-- 2. Vendor Tickets (mirror tickets)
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

-- 3. Vendor Chat Messages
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

-- 4. SLA Extension History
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

-- 5. Add vendor delegation columns to tickets
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sent_to_vendor BOOLEAN DEFAULT FALSE;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS vendor_ticket_id VARCHAR;
