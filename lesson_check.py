"""Проверка плана урока и вычислений, которые прислал ребёнок."""
import re

REQUIRED_SECTIONS = (
    "## Цель",
    "## Разминка",
    "## Объяснение",
    "## Практика",
    "## Проверка",
    "## Ответы",
)

PRAISE = re.compile(r"\b(?:молодец|отлично справился|ты справился)\b", re.IGNORECASE)
EQUALITY = re.compile(
    r"(?<!\d)(\d+)\s*([×x*+]|[:/÷]|[-−–])\s*(\d+)\s*=\s*(\d+)(?!\d)"
)
# «умножил 24 на 3 и получил 62», «разделил 408 на 4, получил 18»
WORDED = re.compile(
    r"(?<!\d)(\d+)\s+"
    r"(умнож\w*|раздел\w*|подел\w*|прибав\w*|слож\w*|вычел\w*|отнял\w*)"
    r"(?:\s+(на|и|от|из|к))?\s+(\d+)"
    r"[^\d]{0,40}?"
    r"(?:получил\w*|выйш\w*|равно|будет|=)\s*(\d+)(?!\d)",
    re.IGNORECASE,
)
WORDED_VERB_FIRST = re.compile(
    r"(умнож\w*|раздел\w*|подел\w*|прибав\w*|слож\w*|вычел\w*|отнял\w*)\s+"
    r"(\d+)\s+(на|и|от|из|к)\s+(\d+)"
    r"[^\d]{0,40}?"
    r"(?:получил\w*|выйш\w*|равно|будет|=)\s*(\d+)(?!\d)",
    re.IGNORECASE,
)
BARE_NUMBER = re.compile(r"^\s*(\d+)\s*[.!?…]?\s*$")
ASKED = re.compile(
    r"(?<!\d)(?P<a>\d+)\s*(?P<op>[×x*+÷:/−–-])\s*(?P<b>\d+)(?!\d)"
    r"|(?P<verb>раздел\w*|умнож\w*|подел\w*)\s+(?P<va>\d+)\s+на\s+(?P<vb>\d+)"
    r"|(?P<na>\d+)\s+(?P<nverb>умнож\w*|раздел\w*|подел\w*)\s+на\s+(?P<nb>\d+)"
    r"|(?:слож\w*|сумм\w*)[^0-9]{0,48}(?P<sa>\d+)\s+и\s+(?P<sb>\d+)"
    r"|(?P<ta>\d+)\s+и\s+(?P<tb>\d+)(?=[^0-9]{0,40}сумм)",
    re.IGNORECASE,
)
TIMES_PHRASE = re.compile(
    r"(?<!\d)(\d+)\s+раз(?:а)?\s+по\s+(\d+)\s+(?:будет|это|равно|=)\s*(\d+)(?!\d)",
    re.IGNORECASE,
)
SHARE = re.compile(
    r"(?<!\d)(?P<a>\d+)(?P<mid>.{0,220}?)(?:на|из|по)\s+(?P<b>\d+)\s*"
    r"(?P<unit>част\w*|равн\w*|порц\w*|друз\w*|групп\w*|человек\w*)",
    re.IGNORECASE | re.DOTALL,
)
SHARE_CUE = re.compile(r"раздел|подел|поровну|распредел|дели", re.IGNORECASE)
ANSWERED_TAIL = re.compile(
    r".{0,24}(?:равн[оае]|даёт|дает|=)\s*\d+",
    re.IGNORECASE,
)
WRONG_PROBLEM = re.compile(
    r"(\d+)\s*([×x*:+÷/−\-])\s*(\d+)\s*=\s*\d+,\s*правильно\s*(\d+)"
)
CLAIMED = re.compile(
    r"ты\s+(?:раздел\w*|умнож\w*|подел\w*|прибав\w*|слож\w*|вычел\w*|отнял\w*)\s+\d+",
    re.IGNORECASE,
)
NUMBERED = re.compile(r"(?m)^\s*\d+\.\s+.+$")
QUESTION = re.compile(
    r"^(?:а\s+|и\s+)?(?:как|почему|зачем|что|чем|сколько|можно)\b",
    re.IGNORECASE,
)


def expected(a: int, op: str, b: int) -> int | None:
    """Результат явного равенства. None — случай, который так не проверить."""
    if op == "+":
        return a + b
    if op in "-−–":
        return a - b
    if op in ":/÷":
        if b == 0 or a % b:
            return None
        return a // b
    return a * b


def _op_from_word(word: str) -> str:
    word = word.lower()
    if word.startswith("раздел") or word.startswith("подел"):
        return ":"
    if word.startswith("прибав") or word.startswith("слож"):
        return "+"
    if word.startswith("вычел") or word.startswith("отнял"):
        return "-"
    return "×"


def _overlaps(span: tuple[int, int], taken: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(not (end <= left or start >= right) for left, right in taken)


def normalize_math(text: str) -> str:
    """Приводим запись вроде ``12 \\times 2`` к символу, который умеет проверка."""
    replacements = {
        r"\times": "×",
        r"\cdot": "×",
        r"\div": "÷",
        r"\left": "",
        r"\right": "",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.replace("(", " ").replace(")", " ")


def solution_steps(text: str) -> list[dict]:
    """Все шаги решения по порядку: и равенства, и фразы вроде «получил 18»."""
    text = normalize_math(text)
    found: list[tuple[int, dict]] = []
    taken: list[tuple[int, int]] = []

    def add(start: int, end: int, a: int, op: str, b: int, actual: int, prep: str = "") -> None:
        if _overlaps((start, end), taken):
            return
        # «отнял 8 от 20» — это 20 − 8, а не 8 − 20.
        if op == "-" and prep.lower() in {"от", "из"}:
            a, b = b, a
        correct = expected(a, op, b)
        if correct is None:
            return
        taken.append((start, end))
        found.append(
            (
                start,
                {
                    "shown": f"{a} {_canonical_op(op)} {b}",
                    "actual": actual,
                    "correct": correct,
                    "ok": actual == correct,
                },
            )
        )

    for match in EQUALITY.finditer(text):
        left, op, right, answer = match.groups()
        add(match.start(), match.end(), int(left), op, int(right), int(answer))
    for match in WORDED.finditer(text):
        left, verb, prep, right, answer = match.groups()
        add(
            match.start(), match.end(), int(left), _op_from_word(verb),
            int(right), int(answer), prep or "",
        )
    for match in WORDED_VERB_FIRST.finditer(text):
        verb, left, prep, right, answer = match.groups()
        add(
            match.start(), match.end(), int(left), _op_from_word(verb),
            int(right), int(answer), prep or "",
        )
    for match in TIMES_PHRASE.finditer(text):
        left, right, answer = match.groups()
        add(match.start(), match.end(), int(left), "×", int(right), int(answer))

    found.sort(key=lambda item: item[0])
    return [step for _, step in found]


def lesson_problems(lesson: str, topic: str) -> list[str]:
    """Список замечаний. Пустой список — урок можно показывать."""
    problems = []
    if not lesson.startswith("# Урок:"):
        problems.append("отсутствует заголовок # Урок:")
    problems += [
        f"отсутствует раздел {heading}"
        for heading in REQUIRED_SECTIONS
        if heading not in lesson
    ]
    if PRAISE.search(lesson):
        problems.append("убери похвалу за ответы до того, как ребёнок ответил")

    for left, op, right, answer in EQUALITY.findall(lesson):
        a, b, actual = int(left), int(right), int(answer)
        correct = expected(a, op, b)
        if correct is not None and actual != correct:
            problems.append(f"исправь равенство {left} {op} {right} = {answer}")

    if "## Практика" in lesson:
        practice = lesson.split("## Практика", 1)[1].split("## Проверка", 1)[0]
        tasks = NUMBERED.findall(practice)
        if len(tasks) != 3:
            problems.append("в разделе «Практика» нужны ровно 3 задания")
        topic_l = topic.lower()
        answers = lesson.split("## Ответы", 1)[1] if "## Ответы" in lesson else ""
        if "умнож" in topic_l:
            if any(not re.search(r"\d+\s*[×x*]\s*\d+", item) for item in tasks):
                problems.append("каждое задание по умножению должно содержать пример")
            if re.search(r"сколько\s+(?:циклов|дней|групп)", practice, re.IGNORECASE):
                problems.append("убери сюжетные задачи на деление из практики")
            for a, b in re.findall(r"(\d+)\s*[×x*]\s*(\d+)\s*=\s*\?", practice):
                correct = int(a) * int(b)
                if not re.search(
                    rf"(?<!\d){a}\s*[×x*]\s*{b}\s*=\s*{correct}(?!\d)",
                    answers,
                ):
                    problems.append(f"добавь правильный ответ {a} × {b} = {correct}")
        if "делен" in topic_l:
            if tasks and any(not _has_division_example(item) for item in tasks):
                problems.append(
                    "в практике каждое задание по делению должно содержать пример: "
                    "24 : 4 или «раздели 24 на 4»"
                )
    return problems


def _has_division_example(item: str) -> bool:
    """В задании есть деление: знаком или словами и двумя числами."""
    if re.search(r"\d+\s*[:/÷]\s*\d+", item):
        return True
    if re.search(r"(?<!\d)\d+\s+на\s+\d+(?!\d)", item, re.IGNORECASE):
        return True
    numbers = re.findall(r"\d+", item)
    cue = re.search(r"раздел|подел|поровну|распредел|делит|делен|част", item, re.IGNORECASE)
    return bool(cue and len(numbers) >= 2)


def split_answers(lesson: str) -> tuple[str, str]:
    """Текст для ребёнка и ключ ответов по отдельности."""
    if "## Ответы" not in lesson:
        return lesson.strip(), ""
    visible, key = lesson.split("## Ответы", 1)
    return visible.strip(), ("## Ответы\n" + key.strip()).strip()


def _canonical_op(op: str) -> str:
    if op in "÷:/":
        return ":"
    if op in "x*":
        return "×"
    if op in "−–":
        return "-"
    return op


def confirmed_ops(checked: list[str] | None) -> set[tuple[int, str, int]]:
    """Задачи, которые ребёнок уже решил верно в этом занятии."""
    found: set[tuple[int, str, int]] = set()
    for item in checked or []:
        if "верно:" not in str(item):
            continue
        match = EQUALITY.search(normalize_math(str(item)))
        if match:
            found.add((int(match.group(1)), _canonical_op(match.group(2)), int(match.group(3))))
    return found


def last_asked(text: str, skip: set[tuple[int, str, int]] | None = None) -> tuple[int, str, int] | None:
    """Последнее задание в реплике помощника, без уже подставленного ответа."""
    text = normalize_math(text)
    skip = skip or set()
    found: tuple[int, tuple[int, str, int]] | None = None

    def keep(end: int, problem: tuple[int, str, int]) -> None:
        nonlocal found
        if problem in skip:
            return
        if found is None or end >= found[0]:
            found = (end, problem)

    for match in ASKED.finditer(text):
        if ANSWERED_TAIL.match(text[match.end(): match.end() + 40]):
            continue
        groups = match.groupdict()
        if groups.get("a"):
            problem = (int(groups["a"]), _canonical_op(groups["op"]), int(groups["b"]))
        elif groups.get("va"):
            verb = (groups.get("verb") or "").lower()
            op = ":" if verb.startswith(("раздел", "подел")) else "×"
            problem = (int(groups["va"]), op, int(groups["vb"]))
        elif groups.get("na"):
            verb = (groups.get("nverb") or "").lower()
            op = ":" if verb.startswith(("раздел", "подел")) else "×"
            problem = (int(groups["na"]), op, int(groups["nb"]))
        else:
            left = groups.get("sa") or groups.get("ta")
            right = groups.get("sb") or groups.get("tb")
            if not left:
                continue
            problem = (int(left), "+", int(right))
        keep(match.end(), problem)

    for match in SHARE.finditer(text):
        window = text[max(0, match.start() - 40): match.end() + 80]
        if not SHARE_CUE.search(window):
            continue
        if ANSWERED_TAIL.match(text[match.end(): match.end() + 40]):
            continue
        left, right = int(match.group("a")), int(match.group("b"))
        if right == 0 or left == right:
            continue
        keep(match.end(), (left, ":", right))
    return found[1] if found else None


def child_verdict(text: str, previous: str = "", checked: list[str] | None = None) -> str | None:
    """Факт о решении ребёнка. Ошибка в любом шаге важнее верного первого равенства."""
    steps = solution_steps(text)
    if not steps:
        number = BARE_NUMBER.fullmatch(text)
        asked = last_asked(previous, confirmed_ops(checked)) if number and previous else None
        if number and asked:
            actual = int(number.group(1))
            left, op, right = asked
            correct = expected(left, op, right)
            if correct is None:
                return None
            shown = f"{left} {op} {right}"
            if actual == correct:
                return f"Вычисление ребёнка верно: {shown} = {correct}."
            return f"Вычисление ребёнка неверно: {shown} = {actual}, правильно {correct}."
        return None
    wrong = [step for step in steps if not step["ok"]]
    right = [step for step in steps if step["ok"]]

    def show(step: dict, with_fix: bool) -> str:
        if with_fix:
            return f"{step['shown']} = {step['actual']}, правильно {step['correct']}"
        return f"{step['shown']} = {step['correct']}"

    if wrong:
        text_wrong = "; ".join(show(step, True) for step in wrong)
        suffix = ""
        if right:
            suffix = " Верные шаги: " + "; ".join(show(step, False) for step in right) + "."
        return f"Вычисление ребёнка неверно: {text_wrong}.{suffix}"
    return "Вычисление ребёнка верно: " + "; ".join(show(step, False) for step in right) + "."


def verdict_instruction(verdict: str | None) -> str:
    """Как агенту говорить с ребёнком, чтобы не спорить с проверкой."""
    if not verdict:
        return (
            "Проверка не нашла законченного вычисления. "
            "Не говори, что ребёнок ошибся в счёте."
        )
    if verdict.startswith("Вычисление ребёнка верно"):
        return (
            "Решение верное. Коротко подтверди это своими словами. "
            "Не выдумывай ошибку, не пересказывай решение заново и не уводи в другую тему."
        )
    return (
        "Ошибочен только шаг из проверки. Назови его и попроси пересчитать. "
        "Правильный результат этого шага можно сказать. "
        "Не разбирай заново верные шаги и не давай новый пример из другой темы."
    )


def _problem_from_verdict(verdict: str) -> tuple[int, str, int, int] | None:
    match = WRONG_PROBLEM.search(verdict)
    if match:
        left, op, right, correct = match.groups()
        return int(left), _canonical_op(op), int(right), int(correct)
    if verdict.startswith("Вычисление ребёнка верно"):
        correct = EQUALITY.search(normalize_math(verdict))
        if correct:
            left, op, right, answer = correct.groups()
            return int(left), _canonical_op(op), int(right), int(answer)
    return None


def contradicts(answer: str, verdict: str | None) -> bool:
    """Ответ спорит с проверкой или приписывает ребёнку чужой пример."""
    lowered = answer.lower()
    if verdict and verdict.startswith("Вычисление ребёнка верно"):
        if any(word in lowered for word in ("неправильно", "ошиб", "неверно", "почти верно")):
            return True
        if re.search(r"а не \d", lowered) or CLAIMED.search(answer):
            return True
        problem = _problem_from_verdict(verdict)
        said = re.search(r"правильн\w*\s+ответ\D{0,16}(\d+)", lowered)
        return bool(said and problem and int(said.group(1)) != problem[3])
    if verdict:
        return False
    return bool(CLAIMED.search(answer) or "это неверно" in lowered or "неправильно" in lowered)


def align_reply(answer: str, verdict: str | None) -> str:
    """Если проверка сказала «верно», ответ не должен выдумывать ошибку."""
    if verdict and verdict.startswith("Вычисление ребёнка верно") and contradicts(answer, verdict):
        fact = verdict.split(":", 1)[-1].strip()
        return f"Это посчитано правильно: {fact} Остаёмся на шаге урока и не меняем тему."
    if not verdict and contradicts(answer, verdict):
        return (
            "В твоём сообщении нет такого вычисления. "
            "Напиши, какие два числа и какое действие ты выполняешь."
        )
    return answer


def confirm_text(verdict: str) -> str:
    fact = verdict.split(":", 1)[-1].strip()
    return f"Это посчитано правильно: {fact}"


def first_chunk(dividend: int, divisor: int) -> tuple[int, int]:
    """Первые цифры делимого, которые уже можно разделить, и цифра частного."""
    digits = str(abs(dividend))
    take = 1
    while take < len(digits) and int(digits[:take]) < divisor:
        take += 1
    chunk = int(digits[:take])
    if divisor == 0:
        return chunk, 0
    return chunk, chunk // divisor


def _quotient_has_zero(dividend: int, divisor: int) -> bool:
    if divisor == 0 or dividend % divisor:
        return False
    return "0" in str(dividend // divisor)


def easier_task(a: int, op: str, b: int, stuck: str) -> tuple[int, str, int]:
    """Похожий пример короче того, на котором ребёнок запнулся."""
    if op == ":" and b:
        if stuck == "ноль в частном":
            return b * 20, ":", b
        if stuck == "первая цифра частного":
            return b * 3, ":", b
        return b * 10, ":", b
    if op == "×":
        return max(2, min(a, 9)), "×", max(2, min(b, 9))
    if op == "+":
        return min(a, 20), "+", min(b, 10)
    return max(a, b), "-", min(a, b)


def fading_task(a: int, op: str, b: int, stuck: str) -> tuple[int, str, int]:
    """Тот же навык, но уже без каркаса."""
    if op == ":" and b:
        if "ноль" in stuck:
            return b * 20, ":", b
        return b * 12, ":", b
    if op == "×":
        return min(a + 1, 12), "×", min(b + 1, 9)
    if op == "+":
        return a + 2, "+", b
    return a + 2, "-", b


def harder_task(a: int, op: str, b: int, stuck: str = "") -> tuple[int, str, int]:
    """Полшага выше после самостоятельной удачи."""
    if op == ":" and b:
        if "ноль" in stuck:
            return b * 102, ":", b
        bigger = a * 2
        if bigger % b == 0:
            return bigger, ":", b
        return a + b * 10, ":", b
    if op == "×":
        return a, "×", min(b + 1, 12)
    if op == "+":
        return a + 10, "+", b
    return a + 10, "-", b


def _fresh_probe(
    a: int,
    op: str,
    b: int,
    phase: str,
    stuck: str = "",
    interest: str = "",
    skill: str = "",
) -> dict | None:
    correct = expected(a, op, b)
    if correct is None:
        return None
    if op == ":" and b and first_chunk(a, b)[0] != a:
        stage = "первая цифра"
    else:
        stage = "шаг"
    return {
        "stage": stage,
        "a": a,
        "op": op,
        "b": b,
        "correct": correct,
        "misses": 0,
        "hint_level": 0,
        "helped": False,
        "stuck": stuck,
        "skill": skill or stuck,
        "interest": interest,
        "lead": "",
        "phase": phase,
    }


def task_sentence(a: int, op: str, b: int, interest: str = "") -> str:
    """Короткое задание. Если есть интерес ребёнка — сюжет, иначе голые числа."""
    key = (interest or "").lower()
    if op == ":":
        if "lego" in key or "конструктор" in key:
            return (
                f"У тебя {a} деталей Lego на {b} одинаковые части модели. "
                f"Сколько деталей в каждой части? Напиши только число."
            )
        if "футбол" in key:
            return (
                f"Нужно раздать {a} мячей {b} командам поровну. "
                f"Сколько мячей у каждой? Напиши только число."
            )
        if "динозавр" in key:
            return (
                f"В коллекции {a} фигурок динозавров, их ставят в {b} ряда поровну. "
                f"Сколько в одном ряду? Напиши только число."
            )
        return f"Раздели {a} на {b} столбиком. Напиши только ответ."
    if op == "×":
        if "lego" in key or "конструктор" in key:
            return f"{b} коробки по {a} деталей Lego. Сколько всего деталей? Напиши только число."
        if "футбол" in key:
            return f"{b} команды по {a} игроков. Сколько всего игроков? Напиши только число."
        return f"Умножь {a} на {b}. Напиши только ответ."
    if op == "+":
        if "lego" in key or "конструктор" in key:
            return f"Сложили {a} красных деталей Lego и {b} зелёных. Сколько стало? Напиши только число."
        return f"Сложи {a} и {b}. Напиши только ответ."
    return f"Вычти {b} из {a}. Напиши только ответ."


def _opening_stage(a: int, op: str, b: int, verdict: str) -> str:
    """Числа уже известны: спрашиваем тот шаг, на котором разошлись."""
    if "Верные шаги" in verdict:
        return "шаг"
    if op == ":" and b and first_chunk(a, b)[0] != a:
        return "первая цифра"
    return "шаг"


def _lead(stage: str, a: int, op: str, b: int, verdict: str) -> str:
    shown = f"{a} {op} {b}"
    if "Верные шаги" in verdict:
        return f"Предыдущие шаги сошлись. Останавливаемся на {shown}."
    if stage == "первая цифра":
        return f"Числа уже есть: {a} и {b}. Ищем, на какой цифре столбика ошибка."
    return f"Смотрим только этот шаг: {shown}."


def start_probe(verdict: str) -> dict | None:
    """С какого вопроса начать поиск затыка после неверного ответа."""
    problem = _problem_from_verdict(verdict) if verdict.startswith("Вычисление ребёнка неверно") else None
    if problem is None:
        return None
    a, op, b, correct = problem
    stage = _opening_stage(a, op, b, verdict)
    skill = ""
    if op == ":" and _quotient_has_zero(a, b):
        skill = "ноль в частном"
    elif "Верные шаги" in verdict:
        skill = f"{a} {op} {b}"
    return {
        "stage": stage,
        "a": a,
        "op": op,
        "b": b,
        "correct": correct,
        "misses": 0,
        "hint_level": 0,
        "helped": False,
        "stuck": skill,
        "skill": skill,
        "interest": "",
        "lead": _lead(stage, a, op, b, verdict),
        "phase": "scaffold",
    }


def probe_question(probe: dict) -> str:
    a, op, b = probe["a"], probe["op"], probe["b"]
    stage = probe["stage"]
    if stage == "числа":
        if op == ":":
            return "Давай найдём, где запнулся. Что делим и на какое число? Напиши два числа, без ответа."
        if op == "×":
            return "Давай найдём, где запнулся. Какие два числа перемножаешь? Напиши их, без ответа."
        if op == "+":
            return "Давай найдём, где запнулся. Какие два числа складываешь? Напиши их, без ответа."
        return "Давай найдём, где запнулся. Из какого числа какое вычитаешь? Напиши оба числа, без ответа."
    if stage == "первая цифра":
        chunk, _times = first_chunk(a, b)
        return (
            f"Смотрим только на первые цифры делимого: {chunk}. "
            f"Сколько раз {b} помещается в {chunk}? Напиши одно число."
        )
    if stage == "ноль":
        return "Дальше сносишь 0. Какую цифру записываешь в частном на этом шаге? Напиши одно число."
    if stage == "ответ":
        return "Собери частное целиком. Напиши одно число."
    if stage == "проверка":
        if op == ":":
            return (
                f"Проверь умножением: сколько будет {probe['correct']} × {b}? "
                "Напиши одно число."
            )
        return "Проверь обратным действием и напиши, что получилось."
    return f"Сколько будет {a} {op} {b}? Напиши одно число."


def hint_line(probe: dict) -> str:
    """Одна опора: вопрос, каркас или один недостающий кусок. Не весь ответ задачи."""
    level = int(probe.get("hint_level") or 0)
    if level <= 0:
        return probe_question(probe)
    a, op, b = probe["a"], probe["op"], probe["b"]
    stage = probe["stage"]
    if level == 1:
        chunk, _times = first_chunk(a, b) if op == ":" and b else (a, 0)
        templates = {
            "числа": f"Каркас: в задаче два числа, одно из них {a}. Назови оба, без ответа.",
            "первая цифра": f"Каркас: {chunk} : {b} = _. Напиши только эту цифру.",
            "ноль": "Каркас: первую цифру уже записали. Снесли 0, на этом месте в частном _. Одна цифра.",
            "шаг": f"Каркас: {a} {op} {b} = _. Одно число.",
            "проверка": "Каркас: частное × делитель = делимое. Умножь свой ответ на делитель. Что вышло?",
            "ответ": "Каркас: собери цифры частного по порядку. Одно число.",
        }
        return templates.get(stage, probe_question(probe))
    if stage == "первая цифра" and op == ":" and b:
        chunk, times = first_chunk(a, b)
        return f"Недостающий кусок один: {b} в {chunk} помещается {times} раз. Напиши эту цифру."
    if stage == "ноль":
        return "Недостающий кусок один: когда сносишь 0, в частном тоже пишется 0, иначе пропадёт разряд. Напиши эту цифру."
    if stage == "шаг":
        return f"Недостающий кусок один: {a} {op} {b} = {probe['correct']}. Повтори это число."
    if stage == "проверка":
        return "Недостающий кусок один: проверка деления — это умножение. Умножь свой ответ на делитель."
    if stage == "числа":
        return f"Недостающий кусок один: работаем с {a} и {b}. Напиши оба числа."
    return probe_question(probe)


def first_probe_reply(probe: dict) -> str:
    """Первый вопрос: где именно проверяем, и что спросить."""
    lead = str(probe.get("lead") or "").strip()
    question = probe_question(probe)
    if lead:
        return f"{lead} {question}"
    return question


def _stage_value(probe: dict) -> int | None:
    if probe["stage"] == "первая цифра":
        return first_chunk(probe["a"], probe["b"])[1]
    if probe["stage"] == "ноль":
        return 0
    return None


def _next_stage(probe: dict) -> str:
    stage = probe["stage"]
    if stage == "числа":
        return "первая цифра" if probe["op"] == ":" else "шаг"
    if stage == "первая цифра":
        if _quotient_has_zero(probe["a"], probe["b"]):
            return "ноль"
        return "ответ"
    if stage == "ноль":
        return "ответ"
    if stage == "шаг":
        return "проверка"
    if stage == "ответ":
        return "проверка"
    if stage == "проверка":
        return "done"
    return "done"


_STUCK_LABEL = {
    "числа": "не видит числа в задании",
    "первая цифра": "первая цифра частного",
    "ноль": "ноль в частном",
    "шаг": "промежуточное действие",
    "проверка": "проверка обратным действием",
    "ответ": "запись ответа",
}


def _numbers_in(text: str) -> list[int]:
    return [int(item) for item in re.findall(r"\d+", text)]


def _stage_ok(probe: dict, text: str) -> bool:
    numbers = _numbers_in(text)
    stage = probe["stage"]
    a, correct = probe["a"], probe["correct"]
    if stage == "числа":
        return a in numbers and probe["b"] in numbers
    if stage == "проверка":
        if BARE_NUMBER.fullmatch(text.strip()) and int(text) == a:
            return True
        return any(step["ok"] and step["correct"] == a for step in solution_steps(text))
    expected = _stage_value(probe)
    if expected is None:
        return correct in numbers
    return expected in numbers


def _is_final_answer(probe: dict, text: str) -> bool:
    """Ребёнок уже назвал верный итог, а не ответ на текущий короткий вопрос."""
    number = BARE_NUMBER.fullmatch(text.strip())
    if number:
        value = int(number.group(1))
        if value != probe["correct"]:
            return False
        stage_value = _stage_value(probe)
        return stage_value is None or value != stage_value
    shown = f"{probe['a']} {probe['op']} {probe['b']}"
    return any(
        step["ok"] and step["shown"] == shown and step["actual"] == probe["correct"]
        for step in solution_steps(text)
    )


def _success_text(probe: dict) -> str:
    return confirm_text(
        f"Вычисление ребёнка верно: {probe['a']} {probe['op']} {probe['b']} = {probe['correct']}."
    )


def _after_success(probe: dict, helped: bool) -> tuple[dict, str, str]:
    """После верного шага: снять леса или поднять планку. Готовый ответ новой задачи не называем."""
    confirm = _success_text(probe)
    stuck = probe.get("skill") or probe.get("stuck") or _STUCK_LABEL.get(probe.get("stage") or "", "")
    interest = str(probe.get("interest") or "")
    if helped:
        nxt = fading_task(probe["a"], probe["op"], probe["b"], stuck)
        fresh = _fresh_probe(*nxt, "fade", stuck, interest, stuck)
        if fresh is None:
            probe["stage"] = "done"
            return probe, confirm, ""
        reply = f"{confirm} Теперь сам, без каркаса: {task_sentence(*nxt, interest)}"
        return fresh, reply, ""
    if probe.get("phase") == "fade":
        nxt = harder_task(probe["a"], probe["op"], probe["b"], stuck)
        fresh = _fresh_probe(*nxt, "shift", stuck, interest, stuck)
        if fresh is None:
            probe["stage"] = "done"
            return probe, confirm, ""
        reply = f"{confirm} Это уже без подсказки. На полшага выше: {task_sentence(*nxt, interest)}"
        return fresh, reply, ""
    probe = dict(probe)
    probe["stage"] = "done"
    return probe, confirm, ""


def interpret_probe(probe: dict, text: str) -> tuple[dict, str, str]:
    """Следующий вопрос поиска затыка. Пустая третья строка — журнал не пополняем."""
    probe = dict(probe)
    helped = bool(probe.get("helped"))
    if _is_final_answer(probe, text):
        return _after_success(probe, helped)
    if _stage_ok(probe, text):
        probe["misses"] = 0
        probe["hint_level"] = 0
        probe["stage"] = _next_stage(probe)
        if probe["stage"] == "done":
            return _after_success(probe, helped)
        return probe, "Этот кусок сошёлся. " + probe_question(probe), ""

    probe["misses"] = int(probe.get("misses") or 0) + 1
    probe["hint_level"] = int(probe.get("hint_level") or 0) + 1
    probe["helped"] = True
    if probe["stage"] == "шаг":
        stuck = f"{probe['a']} {probe['op']} {probe['b']}"
    else:
        stuck = _STUCK_LABEL.get(probe["stage"], probe["stage"])
    skill = str(probe.get("skill") or stuck)
    probe["skill"] = skill
    probe["stuck"] = skill
    interest = str(probe.get("interest") or "")

    if probe["hint_level"] >= 3:
        left, op, right = easier_task(probe["a"], probe["op"], probe["b"], skill)
        fresh = _fresh_probe(left, op, right, "drop", skill, interest, skill)
        if fresh is None:
            probe["stage"] = "done"
            note = f"Затык: {skill}."
            return probe, f"Затык здесь: {skill}. Возьмём пример покороче.", note
        fresh["helped"] = True
        note = f"Затык: {skill}. Проще: {left} {op} {right}."
        reply = (
            f"Три раза на этом месте. Спускаемся ниже. "
            f"{task_sentence(left, op, right, interest)}"
        )
        return fresh, reply, note

    prefix = "Пока не то. Вот каркас. " if probe["hint_level"] == 1 else "Пока не то. Один недостающий кусок. "
    return probe, prefix + hint_line(probe), ""


def is_question(text: str) -> bool:
    stripped = text.strip()
    return stripped.endswith("?") or bool(QUESTION.match(stripped))
