-- Migration: Add ticket transfer fields
-- Adds original_agent tracking and transfer status fields

-- Original agent (agentul principal - apare doar după transfer)
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS original_agent_id VARCHAR REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS original_agent_name VARCHAR;

-- Transfer tracking
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_status VARCHAR; -- pending, accepted, refused
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_to_agent_id VARCHAR REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_to_agent_name VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_reason VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_refused_reason VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_date TIMESTAMP;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS transfer_decided_date TIMESTAMP;
