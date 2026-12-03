"""Результаты урока: база, если она есть, иначе файл."""
import unittest
from unittest.mock import patch

import psycopg2

import lesson_store
from learner import load_journal, load_memory


class _Cursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.conn.ops.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.conn.one

    def fetchall(self):
        return self.conn.rows


class _Conn:
    def __init__(self):
        self.ops = []
        self.one = (7,)
        self.rows = []

    def cursor(self):
        return _Cursor(self)

    def commit(self):
        self.ops.append(("COMMIT", None))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class LessonStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        lesson_store._schema_ready = False

    def test_schema_has_a_page_and_its_lines(self) -> None:
        text = "\n".join(lesson_store._statements()).lower()
        self.assertIn("lesson_sessions", text)
        self.assertIn("lesson_events", text)
        self.assertNotIn("legal_name", text)

    def test_event_is_stored_under_the_learner_id(self) -> None:
        conn = _Conn()
        with patch("lesson_store._connect", return_value=conn):
            saved = lesson_store.add_event(
                "ivanov-ivan",
                "thread-1",
                {"kind": "error", "task": "408 : 4 = 102", "child": "12", "note": "неверно"},
                "деление",
            )
        self.assertTrue(saved)
        joined = " ".join(sql for sql, _ in conn.ops)
        self.assertIn("INSERT INTO lesson_events", joined)
        self.assertIn("ivanov-ivan", str(conn.ops))
        self.assertNotIn("Иванович", str(conn.ops))

    def test_summary_lands_on_the_same_page(self) -> None:
        conn = _Conn()
        with patch("lesson_store._connect", return_value=conn):
            saved = lesson_store.save_summary(
                "ivanov-ivan", "thread-1", "деление", "Итог", ["408 : 4 = 102"]
            )
        self.assertTrue(saved)
        sql, params = next(item for item in conn.ops if "summary" in item[0] and "INSERT" in item[0])
        self.assertIn("ON CONFLICT", sql)
        self.assertEqual(params[0], "ivanov-ivan")
        self.assertIn("408 : 4 = 102", params[4])

    def test_rows_become_lessons(self) -> None:
        lessons = lesson_store._rows_to_journal([
            ("thread-1", "2026-11-15T20:37", "деление", "2026-11-15T20:38", "error", "408 : 4 = 102", "12", "", "", "неверно"),
            ("thread-1", "2026-11-15T20:37", "деление", None, None, None, None, None, None, None),
        ])
        self.assertEqual(len(lessons), 1)
        self.assertEqual(lessons[0]["events"][0]["child"], "12")

    def test_missing_database_falls_back_to_the_file(self) -> None:
        with patch("lesson_store._connect", side_effect=psycopg2.OperationalError("нет базы")):
            self.assertFalse(lesson_store.add_event("ivanov-ivan", "t", {"kind": "error"}))
            self.assertIsNone(lesson_store.fetch_memory("ivanov-ivan"))
            self.assertIsNone(lesson_store.fetch_journal("ivanov-ivan"))
        with patch("lesson_store.fetch_memory", return_value={"summary": "Из базы", "checked": ["12 × 2 = 24"], "saved_at": "сегодня"}):
            memory = load_memory("ivanov-ivan")
        self.assertEqual(memory["summary"], "Из базы")
        with patch("lesson_store.fetch_journal", return_value=[{"thread_id": "t", "events": [{"kind": "error"}]}]):
            journal = load_journal("ivanov-ivan")
        self.assertEqual(journal[0]["thread_id"], "t")


if __name__ == "__main__":
    unittest.main()
