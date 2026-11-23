-- ============================================================
-- QUIZ / POOL SYSTEM TABLES
-- Sistem de chestionare interactive (quiz, open_text, auction)
-- Inspirat din Kahoot / Mentimeter / Slido
-- ============================================================

-- Tabelul principal al quiz-urilor
CREATE TABLE IF NOT EXISTS quizzes (
    id                      VARCHAR PRIMARY KEY,
    title                   VARCHAR(500) NOT NULL,
    description             TEXT,
    quiz_type               VARCHAR(50) NOT NULL DEFAULT 'quiz',
    -- 'quiz'      = intrebari cu optiuni + raspuns corect + scor + timp
    -- 'open_text' = intrebari deschise, raspunsuri afisate live
    -- 'auction'   = licitatie anonima cu puncte
    is_anonymous            BOOLEAN NOT NULL DEFAULT FALSE,
    allow_reactions         BOOLEAN NOT NULL DEFAULT TRUE,
    show_leaderboard        BOOLEAN NOT NULL DEFAULT TRUE,
    time_limit_per_question INTEGER NOT NULL DEFAULT 30,
    -- 0 = nelimitat; in secunde
    total_points            INTEGER NOT NULL DEFAULT 1000,
    -- total puncte disponibile participantilor (pentru auction)
    status                  VARCHAR(50) NOT NULL DEFAULT 'draft',
    -- 'draft' | 'active' | 'closed'
    created_by_id           VARCHAR REFERENCES users(id) ON DELETE SET NULL,
    created_by_email        VARCHAR(255),
    process_id              VARCHAR REFERENCES processes(id) ON DELETE SET NULL,
    current_question_index  INTEGER NOT NULL DEFAULT -1,
    -- -1 = neselectata; avansat de host
    config                  JSONB NOT NULL DEFAULT '{}',
    created_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_date            TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Intrebarile unui quiz
CREATE TABLE IF NOT EXISTS quiz_questions (
    id              VARCHAR PRIMARY KEY,
    quiz_id         VARCHAR NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    order_index     INTEGER NOT NULL DEFAULT 0,
    question_text   TEXT NOT NULL,
    question_type   VARCHAR(50) NOT NULL DEFAULT 'multiple_choice',
    -- 'multiple_choice' | 'true_false' | 'open_text' | 'auction'
    time_limit      INTEGER,
    -- NULL = mosteneste din quiz; 0 = nelimitat; altfel secunde
    points          INTEGER NOT NULL DEFAULT 100,
    -- puncte pentru raspuns corect (quiz type)
    max_bid         INTEGER,
    -- limita maxima de licitatie per participant (auction type)
    is_revealed     BOOLEAN NOT NULL DEFAULT FALSE,
    is_active       BOOLEAN NOT NULL DEFAULT FALSE,
    config          JSONB NOT NULL DEFAULT '{}',
    created_date    TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_quiz_questions_quiz_id ON quiz_questions(quiz_id);
CREATE INDEX IF NOT EXISTS idx_quiz_questions_order ON quiz_questions(quiz_id, order_index);

-- Optiunile de raspuns pentru intrebarile cu optiuni
CREATE TABLE IF NOT EXISTS quiz_options (
    id              VARCHAR PRIMARY KEY,
    question_id     VARCHAR NOT NULL REFERENCES quiz_questions(id) ON DELETE CASCADE,
    option_text     TEXT NOT NULL,
    order_index     INTEGER NOT NULL DEFAULT 0,
    is_correct      BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_quiz_options_question_id ON quiz_options(question_id);

-- Sesiunile live ale unui quiz
CREATE TABLE IF NOT EXISTS quiz_sessions (
    id                      VARCHAR PRIMARY KEY,
    quiz_id                 VARCHAR NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    access_code             VARCHAR(10),
    -- cod de 6 cifre, se roteste la 8 secunde
    access_code_expires_at  TIMESTAMP,
    status                  VARCHAR(50) NOT NULL DEFAULT 'waiting',
    -- 'waiting' | 'active' | 'ended'
    current_question_id     VARCHAR REFERENCES quiz_questions(id) ON DELETE SET NULL,
    started_at              TIMESTAMP,
    ended_at                TIMESTAMP,
    created_date            TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_quiz_sessions_quiz_id ON quiz_sessions(quiz_id);
CREATE INDEX IF NOT EXISTS idx_quiz_sessions_access_code ON quiz_sessions(access_code);

-- Participantii la o sesiune
CREATE TABLE IF NOT EXISTS quiz_participants (
    id              VARCHAR PRIMARY KEY,
    session_id      VARCHAR NOT NULL REFERENCES quiz_sessions(id) ON DELETE CASCADE,
    user_id         VARCHAR REFERENCES users(id) ON DELETE SET NULL,
    -- NULL daca e anonim si nu are cont
    display_name    VARCHAR(200) NOT NULL,
    -- generat automat sau din user
    is_anonymous    BOOLEAN NOT NULL DEFAULT FALSE,
    total_score     INTEGER NOT NULL DEFAULT 0,
    joined_at       TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(session_id, user_id)
    -- un user autenticat poate intra o singura data per sesiune
);

CREATE INDEX IF NOT EXISTS idx_quiz_participants_session_id ON quiz_participants(session_id);
CREATE INDEX IF NOT EXISTS idx_quiz_participants_user_id ON quiz_participants(user_id);

-- Raspunsurile participantilor
CREATE TABLE IF NOT EXISTS quiz_answers (
    id               VARCHAR PRIMARY KEY,
    session_id       VARCHAR NOT NULL REFERENCES quiz_sessions(id) ON DELETE CASCADE,
    question_id      VARCHAR NOT NULL REFERENCES quiz_questions(id) ON DELETE CASCADE,
    participant_id   VARCHAR NOT NULL REFERENCES quiz_participants(id) ON DELETE CASCADE,
    answer_text      TEXT,
    -- raspuns text liber (open_text)
    option_id        VARCHAR REFERENCES quiz_options(id) ON DELETE SET NULL,
    -- optiunea aleasa (multiple_choice / true_false)
    bid_amount       INTEGER,
    -- suma licitata (auction)
    is_correct       BOOLEAN,
    score_earned     INTEGER NOT NULL DEFAULT 0,
    response_time_ms INTEGER,
    -- timp de raspuns in milisecunde
    created_date     TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(question_id, participant_id)
    -- un participant poate raspunde o singura data per intrebare
);

CREATE INDEX IF NOT EXISTS idx_quiz_answers_session_id ON quiz_answers(session_id);
CREATE INDEX IF NOT EXISTS idx_quiz_answers_question_id ON quiz_answers(question_id);
CREATE INDEX IF NOT EXISTS idx_quiz_answers_participant_id ON quiz_answers(participant_id);

-- Reactiile la raspunsuri
CREATE TABLE IF NOT EXISTS quiz_reactions (
    id              VARCHAR PRIMARY KEY,
    answer_id       VARCHAR NOT NULL REFERENCES quiz_answers(id) ON DELETE CASCADE,
    participant_id  VARCHAR NOT NULL REFERENCES quiz_participants(id) ON DELETE CASCADE,
    reaction        VARCHAR(50) NOT NULL,
    -- emoji sau cod de reactie
    created_date    TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(answer_id, participant_id)
    -- un participant poate da o singura reactie per raspuns
);

CREATE INDEX IF NOT EXISTS idx_quiz_reactions_answer_id ON quiz_reactions(answer_id);

-- Invitatii trimise prin email
CREATE TABLE IF NOT EXISTS quiz_invitations (
    id              VARCHAR PRIMARY KEY,
    quiz_id         VARCHAR NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    session_id      VARCHAR REFERENCES quiz_sessions(id) ON DELETE SET NULL,
    invited_email   VARCHAR(255) NOT NULL,
    invited_by      VARCHAR(255),
    invite_token    VARCHAR(100) UNIQUE,
    -- token pre-embed in link
    sent_at         TIMESTAMP NOT NULL DEFAULT NOW(),
    accessed_at     TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_quiz_invitations_quiz_id ON quiz_invitations(quiz_id);
CREATE INDEX IF NOT EXISTS idx_quiz_invitations_token ON quiz_invitations(invite_token);
