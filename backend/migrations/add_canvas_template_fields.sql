-- Add category and description columns to canvas_projects for template management
ALTER TABLE canvas_projects
    ADD COLUMN IF NOT EXISTS category VARCHAR(100) DEFAULT 'Prezentare',
    ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';
