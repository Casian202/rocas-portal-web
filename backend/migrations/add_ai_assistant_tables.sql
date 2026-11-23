-- AI Assistant Tables Migration
-- Run this migration to add AI assistant functionality

-- AI Settings - Global configuration
CREATE TABLE IF NOT EXISTS ai_settings (
    id VARCHAR PRIMARY KEY,
    feature_enabled BOOLEAN DEFAULT FALSE,
    auto_ticket_enabled BOOLEAN DEFAULT FALSE,
    ai_provider VARCHAR DEFAULT 'ollama',
    ai_connection_type VARCHAR DEFAULT 'ollama',
    ai_api_url VARCHAR DEFAULT 'http://localhost:11434',
    ai_model VARCHAR DEFAULT '',
    ai_auth_type VARCHAR DEFAULT 'none',
    ai_api_key VARCHAR,
    ai_temperature INTEGER DEFAULT 7,
    ai_max_tokens INTEGER DEFAULT 2048,
    system_prompt TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_by_id VARCHAR REFERENCES users(id) ON DELETE SET NULL
);

-- AI Application Configs - Per-app AI configuration  
CREATE TABLE IF NOT EXISTS ai_application_configs (
    id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    enabled BOOLEAN DEFAULT TRUE,
    modules JSON DEFAULT '[]',
    selected_documents JSON DEFAULT '[]',
    custom_context TEXT,
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ai_app_config_app_id ON ai_application_configs(application_id);

-- AI Chat Sessions - Track conversations
CREATE TABLE IF NOT EXISTS ai_chat_sessions (
    id VARCHAR PRIMARY KEY,
    user_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_email VARCHAR NOT NULL,
    session_type VARCHAR DEFAULT 'general',
    application_id VARCHAR,
    ticket_id VARCHAR,
    messages JSON DEFAULT '[]',
    status VARCHAR DEFAULT 'active',
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ai_chat_session_user ON ai_chat_sessions(user_id);
