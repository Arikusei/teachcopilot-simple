"""Урок, доп. вопрос, шаги и итоги на подставной модели."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agent
from tests.test_lesson_check import VALID


class FlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.replies: list[str] = []
        patcher = patch("learner.interests_from_db", return_value=[])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.memory_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.memory_dir.cleanup)
        memory = patch("learner.MEMORY_DIR", Path(self.memory_dir.name))
        memory.start()
        self.addCleanup(memory.stop)
        journal = patch("learner.JOURNAL_DIR", Path(self.memory_dir.name) / "journal")
        journal.start()
        self.addCleanup(journal.stop)
        for name, value in (
            ("fetch_memory", None),
            ("fetch_journal", None),
            ("save_summary", False),
            ("add_event", False),
        ):
            db = patch(f"lesson_store.{name}", return_value=value)
            db.start()
            self.addCleanup(db.stop)

        def fake(system: str, user: str, max_tokens: int = 600) -> str:
            self.calls.append((system, user))
            if not self.replies:
                raise AssertionError("модель вызвана лишний раз")
            return self.replies.pop(0)

        llm = patch("agent.ask_llm", side_effect=fake)
        llm.start()
        self.addCleanup(llm.stop)

    def lesson(self, thread: str, question: str = "объясни тему умножение") -> dict:
        self.replies.append(VALID)
        return agent.run("ivanov-ivan", question, thread)

    def test_lesson_hides_key_and_uses_profile_without_legal_name(self) -> None:
        result = self.lesson("plan")
        self.assertEqual(result["mode"], "lesson")
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", result["answer"])
        self.assertIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", result["answer_key"])
        self.assertEqual(result["feedback"], "")
        system, user = self.calls[0]
        self.assertIn("футбол", system)
        self.assertNotIn("Иванович", system)
        self.assertNotIn("Иванов", system)
        self.assertIn("умножение", user)

    def test_bad_lesson_is_retried_once(self) -> None:
        self.replies.extend(["# Урок: черновик\n## Цель\nТест", VALID])
        result = agent.run("ivanov-ivan", "объясни тему умножение", "retry")
        self.assertEqual(result["feedback"], "")
        self.assertEqual(len(self.calls), 2)
        self.assertIn("отсутствует раздел", self.calls[1][1])

        self.calls.clear()
        wrong = VALID.replace("1. 12 × 2 = 24", "1. 12 × 2 = 25")
        self.replies.extend([wrong, VALID])
        agent.run("ivanov-ivan", "объясни тему умножение", "math")
        self.assertIn("12 × 2 = 25", self.calls[1][1])

        self.calls.clear()
        self.replies.extend(["# Урок: нет", "# Урок: всё ещё нет"])
        failed = agent.run("ivanov-ivan", "объясни тему умножение", "stop")
        self.assertTrue(failed["feedback"])
        self.assertEqual(len(self.calls), 2)

    def test_geometry_follow_up_uses_lesson_material_without_answer_key(self) -> None:
        self.replies.append(VALID)
        created = agent.run("ivanov-ivan", "объясни тему отрезок", "geometry")
        self.assertIn("small_geometry_test", created["sources"])
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", created["answer"])

        self.replies.append("У отрезка два конца.")
        follow = agent.run("ivanov-ivan", "а сколько у него концов?", "geometry")
        self.assertEqual(follow["mode"], "answer")
        self.assertIn("small_geometry_test", follow["sources"])
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", self.calls[-1][0])
        self.assertIn("отрезок", self.calls[-1][0])

    def test_guided_step_stays_on_a_wrong_answer_and_moves_on_a_right_one(self) -> None:
        self.lesson("steps")
        self.replies.append("Сколько будет 12 × 2?")
        started = agent.start("ivanov-ivan", "steps")
        self.assertEqual(started["step"], "разминка")
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", self.calls[-1][0])

        calls_before = len(self.calls)
        wrong = agent.run("ivanov-ivan", "12 × 2 = 25", "steps")
        self.assertEqual(wrong["step"], "разминка")
        self.assertEqual(wrong["probe"], "scaffold: шаг")
        self.assertIn("12 × 2", wrong["answer"])
        self.assertEqual(len(self.calls), calls_before)

        self.replies.append("Верно, 24. Теперь объясню.")
        right = agent.run("ivanov-ivan", "12 × 2 = 24", "steps")
        self.assertEqual(right["step"], "объяснение")
        self.assertIn("верно", self.calls[-1][0])

    def test_bare_answer_to_a_worded_task_is_not_replaced_by_another_problem(self) -> None:
        lego = (
            "В коробке лежит 408 деталей, для каждой из 4 частей "
            "нужно поровну распределить все детали."
        )
        self.replies.append(lego)
        agent.run("ivanov-ivan", "дай задачу", "lego")
        invented = (
            "Получается, ты разделил 70 на 7 и получил 102. Это неверно. "
            "Правильный ответ — 10."
        )
        self.replies.append(invented)
        result = agent.run("ivanov-ivan", "102", "lego")
        self.assertNotIn("70", result["answer"])
        self.assertIn("408 : 4 = 102", result["answer"])

    def test_follow_up_question_does_not_skip_the_step(self) -> None:
        self.lesson("stay")
        self.replies.extend(["Начинаем.", "У отрезка два конца."])
        agent.start("ivanov-ivan", "stay")
        stayed = agent.run("ivanov-ivan", "а сколько у него концов?", "stay")
        self.assertEqual(stayed["step"], "разминка")
        self.assertIn("Останься", self.calls[-1][0])

    def test_summary_counts_only_checked_answers(self) -> None:
        with self.assertRaises(ValueError):
            agent.summarize("ivanov-ivan", "empty")
        self.assertEqual(self.calls, [])

        self.replies.append("Отрезок — это часть прямой.")
        agent.run("ivanov-ivan", "что такое отрезок", "chat")
        self.replies.append("## Что изучали\nОтрезок.")
        summary = agent.summarize("ivanov-ivan", "chat")
        self.assertEqual(summary["mode"], "summary")
        prompt = self.calls[-1][1]
        self.assertIn("что такое отрезок", prompt)
        self.assertIn("Готовый урок не создавался", prompt)
        self.assertIn("Проверенных вычислений нет", prompt)

    def test_summary_after_a_correct_answer_includes_the_verdict(self) -> None:
        self.lesson("sum")
        self.replies.extend(["Сколько будет?", "Дальше.", "## Что получилось\n24."])
        agent.start("ivanov-ivan", "sum")
        agent.run("ivanov-ivan", "12 × 2 = 24", "sum")
        agent.summarize("ivanov-ivan", "sum")
        prompt = self.calls[-1][1]
        self.assertIn("Вычисление ребёнка верно: 12 × 2 = 24", prompt)
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", prompt)

    def test_empty_message_does_not_call_the_model(self) -> None:
        with self.assertRaises(ValueError):
            agent.run("ivanov-ivan", "   ", "blank")
        self.assertEqual(self.calls, [])

    def test_teacher_history_includes_dialogue_key_and_checked_math(self) -> None:
        with self.assertRaises(ValueError):
            agent.lesson_history("nobody")

        self.lesson("export")
        self.replies.append("Сколько будет 12 × 2?")
        agent.start("ivanov-ivan", "export")
        agent.run("ivanov-ivan", "12 × 2 = 25", "export")
        text = agent.lesson_history("export")
        self.assertIn("## Ответы для учителя", text)
        self.assertIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", text)
        self.assertIn("**Ребёнок**", text)
        self.assertIn("12 × 2 = 25", text)
        self.assertIn("Вычисление ребёнка неверно", text)
        self.assertIn("Иван", text)
        self.assertNotIn("Иванович", text)
        self.assertNotIn("Привет, Иван", text)

    def test_teacher_file_keeps_bank_task_and_skips_greeting(self) -> None:
        text = agent.teacher_history_markdown(
            profile={"name": "Иван", "grade": "4", "goal": "деление", "interests": ["футбол"]},
            step="разминка",
            lesson="# Урок: деление",
            answer_key="## Ответы\n102",
            messages=[
                {"role": "assistant", "kind": "welcome", "content": "Привет, Иван!"},
                {"role": "assistant", "kind": "task", "content": "Раздели 408 на 4."},
                {"role": "user", "content": "102"},
            ],
            checked=[],
            summary="",
            sources=["div-408-4"],
        )
        self.assertIn("### Задача из банка", text)
        self.assertIn("Раздели 408 на 4.", text)
        self.assertIn("**Ребёнок**", text)
        self.assertNotIn("Привет, Иван", text)
        self.assertIn("div-408-4", text)

    def test_summary_is_remembered_on_the_next_lesson(self) -> None:
        self.lesson("mem")
        self.replies.extend(["Сколько будет?", "## Что изучали\nУмножение."])
        agent.start("ivanov-ivan", "mem")
        agent.run("ivanov-ivan", "8 + 1 = 10", "mem")
        result = agent.summarize("ivanov-ivan", "mem")
        self.assertTrue(result["memory_saved"])
        saved = json.loads((Path(self.memory_dir.name) / "ivanov-ivan.json").read_text(encoding="utf-8"))
        self.assertIn("8 + 1 = 10", "\n".join(saved["checked"]))
        self.assertIn("Умножение", saved["summary"])

        self.replies.append(VALID)
        agent.run("ivanov-ivan", "объясни тему умножение", "mem-next")
        system = self.calls[-1][0]
        self.assertIn("8 + 1 = 10", system)
        self.assertIn("Прошлое занятие", system)
        self.assertNotIn("Иванович", system)

    def test_start_requires_a_lesson(self) -> None:
        with self.assertRaises(ValueError):
            agent.start("ivanov-ivan", "no-lesson")
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
