-- Add resolution report and reopen fields to vendor_tickets
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS resolution_report TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_request_reason TEXT;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested_by VARCHAR(255);
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_requested_date TIMESTAMP;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_rejected BOOLEAN DEFAULT FALSE;
ALTER TABLE vendor_tickets ADD COLUMN IF NOT EXISTS reopen_rejected_reason TEXT;
