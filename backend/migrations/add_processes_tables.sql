-- Migration: Add processes tables
-- Date: 2026-04-17

-- Processes table (similar to applications)
CREATE TABLE IF NOT EXISTS processes (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    icon VARCHAR(100) DEFAULT 'Cog',
    image_url VARCHAR(500),
    category VARCHAR(100),
    status VARCHAR(50) DEFAULT 'active',
    visibility VARCHAR(50) DEFAULT 'all',
    allowed_roles JSON DEFAULT '[]',
    requires_upload BOOLEAN DEFAULT TRUE,
    accepted_file_types JSON DEFAULT '[".xml", ".dbf"]',
    process_type VARCHAR(100),
    config JSON DEFAULT '{}',
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Process user access table (similar to application_user_access)
CREATE TABLE IF NOT EXISTS process_user_access (
    id VARCHAR(36) PRIMARY KEY,
    process_id VARCHAR(36) NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    granted_by VARCHAR(255),
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(process_id, user_id)
);

-- Process executions table
CREATE TABLE IF NOT EXISTS process_executions (
    id VARCHAR(36) PRIMARY KEY,
    process_id VARCHAR(36) NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    triggered_by VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    status VARCHAR(50) DEFAULT 'pending',
    progress INTEGER DEFAULT 0,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    input_files JSON DEFAULT '[]',
    output_files JSON DEFAULT '[]',
    result_data JSON DEFAULT '{}',
    error_message TEXT,
    log_output TEXT,
    celery_task_id VARCHAR(255),
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_process_user_access_process ON process_user_access(process_id);
CREATE INDEX IF NOT EXISTS idx_process_user_access_user ON process_user_access(user_id);
CREATE INDEX IF NOT EXISTS idx_process_executions_process ON process_executions(process_id);
CREATE INDEX IF NOT EXISTS idx_process_executions_user ON process_executions(triggered_by);
CREATE INDEX IF NOT EXISTS idx_process_executions_status ON process_executions(status);
CREATE INDEX IF NOT EXISTS idx_processes_status ON processes(status);
CREATE INDEX IF NOT EXISTS idx_processes_visibility ON processes(visibility);
