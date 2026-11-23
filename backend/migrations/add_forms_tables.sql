-- Migration: Add Forms tables (table/questionnaire/info forms)
-- Date: 2026-02-11

-- Form types enum
DO $$ BEGIN
    CREATE TYPE formtype AS ENUM ('table', 'questionnaire', 'info');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE formstatus AS ENUM ('active', 'closed', 'draft');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE questiontype AS ENUM ('text', 'checkbox', 'score', 'true_false', 'satisfaction');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- Forms table
CREATE TABLE IF NOT EXISTS forms (
    id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    title VARCHAR NOT NULL,
    description TEXT,
    form_type formtype NOT NULL,
    status formstatus DEFAULT 'active',
    table_rows INTEGER,
    table_cols INTEGER,
    table_headers JSON DEFAULT '[]',
    example_row JSON DEFAULT '[]',
    info_content TEXT,
    has_correct_answers BOOLEAN DEFAULT FALSE,
    detect_duplicates BOOLEAN DEFAULT TRUE,
    duplicate_columns JSON DEFAULT '[]',
    created_by_id VARCHAR REFERENCES users(id) ON DELETE SET NULL,
    created_by_name VARCHAR,
    created_by_email VARCHAR,
    created_date TIMESTAMP DEFAULT NOW(),
    updated_date TIMESTAMP DEFAULT NOW(),
    closed_date TIMESTAMP,
    closed_by_id VARCHAR REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_forms_application_id ON forms(application_id);
CREATE INDEX IF NOT EXISTS ix_forms_status ON forms(status);

-- Form Questions table
CREATE TABLE IF NOT EXISTS form_questions (
    id VARCHAR PRIMARY KEY,
    form_id VARCHAR NOT NULL REFERENCES forms(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    question_type questiontype NOT NULL,
    order_index INTEGER DEFAULT 0,
    required BOOLEAN DEFAULT TRUE,
    options JSON DEFAULT '[]',
    correct_answer TEXT
);

CREATE INDEX IF NOT EXISTS ix_form_questions_form_id ON form_questions(form_id);

-- Form Answers table
CREATE TABLE IF NOT EXISTS form_answers (
    id VARCHAR PRIMARY KEY,
    question_id VARCHAR NOT NULL REFERENCES form_questions(id) ON DELETE CASCADE,
    form_id VARCHAR NOT NULL REFERENCES forms(id) ON DELETE CASCADE,
    user_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_email VARCHAR NOT NULL,
    user_name VARCHAR NOT NULL,
    answer_text TEXT,
    answer_options JSON DEFAULT '[]',
    answer_score INTEGER,
    answer_bool BOOLEAN,
    created_date TIMESTAMP DEFAULT NOW(),
    updated_date TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_form_answers_question_id ON form_answers(question_id);
CREATE INDEX IF NOT EXISTS ix_form_answers_form_id ON form_answers(form_id);
CREATE INDEX IF NOT EXISTS ix_form_answers_user_id ON form_answers(user_id);

-- Form Table Entries table
CREATE TABLE IF NOT EXISTS form_table_entries (
    id VARCHAR PRIMARY KEY,
    form_id VARCHAR NOT NULL REFERENCES forms(id) ON DELETE CASCADE,
    user_id VARCHAR NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_email VARCHAR NOT NULL,
    user_name VARCHAR NOT NULL,
    row_index INTEGER NOT NULL,
    col_index INTEGER NOT NULL,
    cell_value TEXT,
    created_date TIMESTAMP DEFAULT NOW(),
    updated_date TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_form_table_entries_form_id ON form_table_entries(form_id);
CREATE INDEX IF NOT EXISTS ix_form_table_entries_user_id ON form_table_entries(user_id);
