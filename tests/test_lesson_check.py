"""Проверки плана урока и ответов ребёнка без модели."""
import unittest

from lesson_check import (
    align_reply,
    child_verdict,
    interpret_probe,
    is_question,
    last_asked,
    lesson_problems,
    split_answers,
    first_probe_reply,
    start_probe,
    task_sentence,
    verdict_instruction,
)

VALID = """# Урок: умножение (20 минут)
## Цель
Научиться умножать двузначные числа.
## Разминка
Вспомни таблицу умножения.
## Объяснение
12 × 2 = 24.
## Практика
1. 12 × 2 = ?
2. 13 × 3 = ?
3. 24 × 4 = ?
## Проверка
Что умножают сначала?
## Ответы
1. 12 × 2 = 24
2. 13 × 3 = 39
3. 24 × 4 = 96
КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО
"""


class LessonCheckTests(unittest.TestCase):
    def test_valid_multiplication_lesson_passes(self) -> None:
        self.assertEqual(lesson_problems(VALID, "объясни тему умножение"), [])

    def test_missing_section_praise_and_wrong_math(self) -> None:
        draft = "# Урок: черновик\n## Цель\nМолодец! 2 × 2 = 5"
        problems = lesson_problems(draft, "умножение")
        self.assertTrue(any("отсутствует раздел" in item for item in problems))
        self.assertTrue(any("похвалу" in item for item in problems))
        self.assertTrue(any("2 × 2 = 5" in item for item in problems))

    def test_division_tasks_need_an_example(self) -> None:
        lesson = VALID.replace("×", ":").replace("12 : 2 = 24", "12 : 2 = 6")
        lesson = lesson.replace("13 : 3 = 39", "13 : 3 = 4")
        lesson = lesson.replace("24 : 4 = 96", "24 : 4 = 6")
        problems = lesson_problems(lesson, "деление столбиком")
        self.assertEqual(problems, [])
        broken = lesson.replace("1. 12 : 2 = ?", "1. Нарисуй схему")
        self.assertTrue(any("делению" in item for item in lesson_problems(broken, "деление")))

    def test_answers_are_split_away_from_the_child_text(self) -> None:
        visible, key = split_answers(VALID)
        self.assertNotIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", visible)
        self.assertIn("КЛЮЧ-ТОЛЬКО-ДЛЯ-ВЗРОСЛОГО", key)
        self.assertIn("## Практика", visible)

    def test_child_arithmetic_and_questions(self) -> None:
        self.assertIn("верно", child_verdict("получилось 12 × 2 = 24"))
        self.assertIn("неверно", child_verdict("12 × 2 = 25"))
        self.assertIsNone(child_verdict("у отрезка два конца"))
        self.assertTrue(is_question("а сколько у него концов?"))
        self.assertFalse(is_question("12 × 2 = 24"))
        self.assertFalse(is_question("два конца"))

    def test_error_inside_a_written_solution_is_not_hidden_by_a_correct_first_step(self) -> None:
        solution = (
            "Сначала единицы: 4 × 3 = 12, пишу 2 и переношу 1. "
            "Десятки: 4 × 2 = 8, потом 8 + 1 = 10. Ответ 102."
        )
        verdict = child_verdict(solution)
        self.assertTrue(verdict.startswith("Вычисление ребёнка неверно"))
        self.assertIn("8 + 1 = 10, правильно 9", verdict)
        self.assertIn("4 × 3 = 12", verdict)
        self.assertIn("4 × 2 = 8", verdict)

        self.assertIn(
            "24 × 3 = 62, правильно 72",
            child_verdict("Умножил 24 на 3 и получил 62"),
        )
        self.assertIn(
            "408 : 4 = 18, правильно 102",
            child_verdict("Разделил 408 на 4, получил 18. Ноль в частном не писал."),
        )
        self.assertTrue(
            child_verdict("Разделил 408 на 4, получил 102").startswith("Вычисление ребёнка верно")
        )
        self.assertIn("4 × 3 = 11, правильно 12", child_verdict("4 раза по 3 будет 11"))
        self.assertIn("20 - 8 = 12", child_verdict("Отнял 8 от 20, получилось 12"))
        latex = child_verdict(r"получилось (12 \times 2 = 24)")
        self.assertIsNotNone(latex)
        self.assertTrue(latex.startswith("Вычисление ребёнка верно"))
        self.assertIn("Не выдумывай ошибку", verdict_instruction(latex))
        task = (
            "Давай решим 60 ÷ 10. "
            "Помоги разделить 408 на 4 столбиком."
        )
        self.assertTrue(
            child_verdict("102", task).startswith("Вычисление ребёнка верно: 408 : 4 = 102")
        )
        self.assertIn("правильно 102", child_verdict("6", task))
        self.assertIn(
            "посчитано правильно",
            align_reply("Почти верно, но ответ будет 6, а не 102.", child_verdict("102", task)),
        )
        self.assertIn(
            "посчитано правильно",
            align_reply("Ты сложил неправильно, ответ 24.", latex),
        )
        lego = (
            "В коробке лежит 408 деталей, и для каждой из 4 частей модели "
            "нужно поровну распределить все детали. Сколько деталей пойдёт на каждую часть?"
        )
        lego_verdict = child_verdict("102", lego)
        self.assertTrue(lego_verdict.startswith("Вычисление ребёнка верно: 408 : 4 = 102"))
        invented = (
            "Получается, ты разделил 70 на 7 и получил 102. Это неверно. "
            "Правильный ответ — 10."
        )
        fixed = align_reply(invented, lego_verdict)
        self.assertNotIn("70", fixed)
        self.assertIn("408 : 4 = 102", fixed)
        self.assertIn("нет такого вычисления", align_reply(invented, None))

    def test_worded_division_task_is_a_valid_example(self) -> None:
        lesson = VALID.replace("×", ":").replace("умножение", "деление")
        lesson = lesson.replace("12 : 2 = 24", "12 : 2 = 6")
        lesson = lesson.replace("13 : 3 = 39", "13 : 3 = 4")
        lesson = lesson.replace("24 : 4 = 96", "24 : 4 = 6")
        lesson = lesson.replace(
            "1. 12 : 2 = ?",
            "1. 408 деталей нужно поровну разложить на 4 части. Сколько в каждой?",
        )
        self.assertEqual(lesson_problems(lesson, "деление столбиком"), [])

    def test_probe_finds_the_zero_in_the_quotient(self) -> None:
        verdict = child_verdict("408 : 4 = 12")
        probe = start_probe(verdict)
        self.assertEqual(probe["stage"], "первая цифра")
        opening = first_probe_reply(probe)
        self.assertIn("408 и 4", opening)
        self.assertIn("первые цифры", opening)
        probe, reply, note = interpret_probe(probe, "1")
        self.assertEqual(probe["stage"], "ноль")
        probe, reply, note = interpret_probe(probe, "ничего")
        self.assertIn("Пока не то", reply)
        self.assertIn("Каркас", reply)
        probe, reply, note = interpret_probe(probe, "пропускаю")
        self.assertIn("недостающий кусок", reply.lower())
        probe, reply, note = interpret_probe(probe, "не знаю")
        self.assertEqual(probe["phase"], "drop")
        self.assertIn("ноль в частном", note)
        self.assertIn("80", reply)
        self.assertNotEqual(probe.get("stage"), "done")

    def test_written_solution_opens_on_the_first_wrong_step(self) -> None:
        solution = (
            "Сначала единицы: 4 × 3 = 12, пишу 2 и переношу 1. "
            "Десятки: 4 × 2 = 8, потом 8 + 1 = 10."
        )
        probe = start_probe(child_verdict(solution))
        self.assertEqual(probe["stage"], "шаг")
        self.assertEqual((probe["a"], probe["op"], probe["b"], probe["correct"]), (8, "+", 1, 9))
        opening = first_probe_reply(probe)
        self.assertIn("8 + 1", opening)
        self.assertIn("сошлись", opening)
        probe, reply, note = interpret_probe(probe, "9")
        self.assertEqual(probe["stage"], "done")
        self.assertIn("8 + 1 = 9", reply)
        self.assertEqual(note, "")
        self.assertNotIn("без каркаса", reply)

    def test_hints_then_fade_then_shift(self) -> None:
        probe = start_probe(child_verdict("12 × 2 = 25"))
        probe, reply, note = interpret_probe(probe, "20")
        self.assertIn("Каркас", reply)
        self.assertTrue(probe["helped"])
        probe, reply, note = interpret_probe(probe, "24")
        self.assertEqual(note, "")
        self.assertIn("без каркаса", reply)
        self.assertEqual(probe["phase"], "fade")
        self.assertNotIn("= 26", reply)
        self.assertNotIn("= 36", reply)
        fade_answer = str(probe["correct"])
        probe, reply, note = interpret_probe(probe, fade_answer)
        self.assertEqual(probe["phase"], "shift")
        self.assertIn("полшага выше", reply)

    def test_check_binds_to_the_last_question_not_a_solved_example(self) -> None:
        check = (
            "Верно! 408 разделить на 4 действительно равно 102. "
            "Давай проверим умножением: 102 умножить на 4. Что получится?"
        )
        self.assertEqual(last_asked(check), (102, "×", 4))
        self.assertIn("правильно 408", child_verdict("404", check))
        inner = child_verdict("100 * 4 = 400 2 * 4 = 4")
        self.assertIn("2 × 4 = 4, правильно 8", inner)
        probe = start_probe(inner)
        self.assertEqual((probe["a"], probe["op"], probe["b"]), (2, "×", 4))
        opening = first_probe_reply(probe)
        self.assertIn("2 × 4", opening)
        self.assertNotIn("= 8", opening)
        checked = ["Вычисление ребёнка верно: 408 : 4 = 102."]
        suma = "Теперь сложим эти числа: 400 и 8. Какая будет сумма?"
        self.assertTrue(
            child_verdict("408", suma, checked).startswith("Вычисление ребёнка верно: 400 + 8 = 408")
        )
        self.assertIn("Lego", task_sentence(80, ":", 4, "lego"))
        self.assertIn("динозавр", task_sentence(80, ":", 4, "динозавр").lower())


if __name__ == "__main__":
    unittest.main()
