-- Тетрадь результатов. Ключ ученика — learner_id с карточки, без ФИО и без баллов.

CREATE TABLE IF NOT EXISTS lesson_sessions (
    id BIGSERIAL PRIMARY KEY,
    learner_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    topic TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    checked TEXT NOT NULL DEFAULT '',
    opened_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    UNIQUE (learner_id, thread_id)
);

CREATE TABLE IF NOT EXISTS lesson_events (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES lesson_sessions(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    task TEXT NOT NULL DEFAULT '',
    child_answer TEXT NOT NULL DEFAULT '',
    stuck_at TEXT NOT NULL DEFAULT '',
    generated TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS lesson_sessions_learner_idx
    ON lesson_sessions (learner_id, opened_at);
