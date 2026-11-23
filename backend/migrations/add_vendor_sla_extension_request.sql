-- Migration: Add vendor SLA extension request fields to vendor_tickets table
-- These fields support the vendor-initiated SLA extension request workflow

ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_requested BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_requested_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_new_due_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_reason TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_approved BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extension_decided_by VARCHAR;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS sla_extended_by_vendor_name VARCHAR;
