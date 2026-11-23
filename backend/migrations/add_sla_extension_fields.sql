-- Add SLA extension fields to tickets table
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_original_due_date TIMESTAMP;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extended_by_id VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extended_by_name VARCHAR;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extension_reason TEXT;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_extension_date TIMESTAMP;
