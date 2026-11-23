-- Add table_public_cells column to forms table
-- Controls visibility: FALSE = blurred/hidden (default), TRUE = public (visible but not editable)
ALTER TABLE forms ADD COLUMN IF NOT EXISTS table_public_cells BOOLEAN DEFAULT FALSE;
