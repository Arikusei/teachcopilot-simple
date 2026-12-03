"""Результаты урока в PostgreSQL.

Одна страница занятия и строки с ответами ребёнка.
Если базы нет, функции возвращают пусто и не мешают записи в файл.
"""
from datetime import datetime

import psycopg2

from config import DATA, DATABASE_URL

_schema_ready = False


def _statements() -> list[str]:
    lines = []
    for line in (DATA / "schema.sql").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("--"):
            continue
        lines.append(line)
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def _stamp(value) -> str:
    if isinstance(value, datetime):
        return value.isoformat(timespec="minutes")
    return str(value or "")


def _connect():
    if not DATABASE_URL:
        raise psycopg2.OperationalError("адрес базы не задан")
    return psycopg2.connect(DATABASE_URL, connect_timeout=3)


def _ensure(conn) -> None:
    global _schema_ready
    if _schema_ready:
        return
    with conn.cursor() as cur:
        for statement in _statements():
            cur.execute(statement)
    conn.commit()
    _schema_ready = True


def _session_id(cur, learner_id: str, thread_id: str, topic: str) -> int:
    cur.execute(
        """
        INSERT INTO lesson_sessions (learner_id, thread_id, topic)
        VALUES (%s, %s, %s)
        ON CONFLICT (learner_id, thread_id)
        DO UPDATE SET topic = CASE
            WHEN lesson_sessions.topic = '' THEN EXCLUDED.topic
            ELSE lesson_sessions.topic
        END
        RETURNING id
        """,
        (learner_id, thread_id or "lesson", topic[:120]),
    )
    return cur.fetchone()[0]


def add_event(learner_id: str, thread_id: str, event: dict, topic: str = "") -> bool:
    """Одна строка: ошибка, затык или верный шаг. False — база недоступна."""
    try:
        with _connect() as conn:
            _ensure(conn)
            with conn.cursor() as cur:
                session_id = _session_id(cur, learner_id, thread_id, topic)
                cur.execute(
                    """
                    INSERT INTO lesson_events
                        (session_id, kind, task, child_answer, stuck_at, generated, note)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        session_id,
                        str(event.get("kind") or "error")[:40],
                        str(event.get("task") or "")[:160],
                        str(event.get("child") or "")[:200],
                        str(event.get("stuck_at") or "")[:80],
                        str(event.get("generated") or "")[:160],
                        str(event.get("note") or "")[:240],
                    ),
                )
            conn.commit()
        return True
    except psycopg2.Error:
        return False


def save_summary(
    learner_id: str,
    thread_id: str,
    topic: str,
    summary: str,
    checked: list[str],
) -> bool:
    """Итоги занятия на ту же страницу. False — база недоступна."""
    lines = "\n".join(item for item in checked if str(item).strip())
    try:
        with _connect() as conn:
            _ensure(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO lesson_sessions
                        (learner_id, thread_id, topic, summary, checked, closed_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (learner_id, thread_id)
                    DO UPDATE SET
                        summary = EXCLUDED.summary,
                        checked = EXCLUDED.checked,
                        closed_at = NOW(),
                        topic = CASE
                            WHEN lesson_sessions.topic = '' THEN EXCLUDED.topic
                            ELSE lesson_sessions.topic
                        END
                    """,
                    (learner_id, thread_id or "lesson", topic[:120], summary.strip(), lines),
                )
            conn.commit()
        return True
    except psycopg2.Error:
        return False


def fetch_memory(learner_id: str) -> dict | None:
    """Последние итоги. None — базы нет. Пустой словарь — итогов в базе ещё нет."""
    try:
        with _connect() as conn:
            _ensure(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT closed_at, summary, checked
                    FROM lesson_sessions
                    WHERE learner_id = %s AND summary <> ''
                    ORDER BY closed_at DESC NULLS LAST, opened_at DESC
                    LIMIT 1
                    """,
                    (learner_id,),
                )
                row = cur.fetchone()
        if not row:
            return {}
        closed_at, summary, checked = row
        return {
            "saved_at": _stamp(closed_at),
            "summary": summary or "",
            "checked": [line for line in (checked or "").splitlines() if line.strip()],
            "source": "db",
        }
    except psycopg2.Error:
        return None


def fetch_journal(learner_id: str) -> list[dict] | None:
    """Занятия и строки ответов. None — базы нет."""
    try:
        with _connect() as conn:
            _ensure(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT s.thread_id, s.opened_at, s.topic,
                           e.created_at, e.kind, e.task, e.child_answer,
                           e.stuck_at, e.generated, e.note
                    FROM lesson_sessions s
                    LEFT JOIN lesson_events e ON e.session_id = s.id
                    WHERE s.learner_id = %s
                    ORDER BY s.opened_at, e.created_at
                    """,
                    (learner_id,),
                )
                rows = cur.fetchall()
        return _rows_to_journal(rows)
    except psycopg2.Error:
        return None


def _rows_to_journal(rows) -> list[dict]:
    lessons: list[dict] = []
    by_thread: dict[str, dict] = {}
    for thread_id, opened_at, topic, created_at, kind, task, child, stuck_at, generated, note in rows:
        key = thread_id or ""
        lesson = by_thread.get(key)
        if lesson is None:
            lesson = {
                "thread_id": key,
                "opened_at": _stamp(opened_at),
                "topic": topic or "",
                "events": [],
            }
            by_thread[key] = lesson
            lessons.append(lesson)
        if not kind:
            continue
        lesson["events"].append({
            "at": _stamp(created_at),
            "kind": kind,
            "task": task or "",
            "child": child or "",
            "stuck_at": stuck_at or "",
            "generated": generated or "",
            "note": note or "",
        })
    return lessons[-30:]
