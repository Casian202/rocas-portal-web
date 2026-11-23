-- Vendor Transfer History — audit log for vendor-to-vendor ticket transfers
-- Re-runnable: uses IF NOT EXISTS

CREATE TABLE IF NOT EXISTS vendor_transfer_history (
    id              VARCHAR PRIMARY KEY,
    vendor_ticket_id VARCHAR NOT NULL REFERENCES vendor_tickets(id) ON DELETE CASCADE,
    original_ticket_id VARCHAR,
    from_vendor_id  VARCHAR,
    from_vendor_name VARCHAR,
    to_vendor_id    VARCHAR NOT NULL,
    to_vendor_name  VARCHAR NOT NULL,
    transferred_by  VARCHAR NOT NULL,  -- 'vendor' or 'agent'
    transferred_by_id VARCHAR,
    transferred_by_name VARCHAR NOT NULL,
    reason          TEXT,
    application_id  VARCHAR,
    created_date    TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_vendor_transfer_history_ticket ON vendor_transfer_history(vendor_ticket_id);
CREATE INDEX IF NOT EXISTS idx_vendor_transfer_history_original ON vendor_transfer_history(original_ticket_id);
CREATE INDEX IF NOT EXISTS idx_vendor_transfer_history_app ON vendor_transfer_history(application_id);