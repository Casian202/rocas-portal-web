-- Migration: Add Canvas Studio (Design Studio) tables
-- Date: 2026-05-15
-- Description: Adds canvas_projects and canvas_project_shares tables
--              for the Canva-like Design Studio integrated in Procese page

-- Canvas projects table - stores Fabric.js canvas JSON per user
CREATE TABLE IF NOT EXISTS canvas_projects (
    id VARCHAR(36) PRIMARY KEY,
    title VARCHAR(255) NOT NULL DEFAULT 'Proiect fara titlu',
    thumbnail_url VARCHAR(500),
    canvas_json TEXT,                  -- Fabric.js JSON serialized canvas state
    owner_email VARCHAR(255) NOT NULL,
    width INTEGER NOT NULL DEFAULT 800,
    height INTEGER NOT NULL DEFAULT 600,
    is_template BOOLEAN DEFAULT FALSE, -- Admin can mark as global template
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Canvas project shares table - sharing between portal users
CREATE TABLE IF NOT EXISTS canvas_project_shares (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES canvas_projects(id) ON DELETE CASCADE,
    shared_with_email VARCHAR(255) NOT NULL,
    permission VARCHAR(20) NOT NULL DEFAULT 'view',  -- 'view', 'edit', 'clone'
    shared_by_email VARCHAR(255) NOT NULL,
    shared_by_name VARCHAR(255),
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, shared_with_email)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_canvas_projects_owner ON canvas_projects(owner_email);
CREATE INDEX IF NOT EXISTS idx_canvas_project_shares_project ON canvas_project_shares(project_id);
CREATE INDEX IF NOT EXISTS idx_canvas_project_shares_email ON canvas_project_shares(shared_with_email);
