"""Поиск шпаргалки: какие куски текста больше всего похожи на вопрос по словам."""
import json
import re

from config import MATERIAL_DIRS

STOP_WORDS = {"что", "как", "это", "такое", "и", "в", "на", "с", "а", "у", "по", "про", "мне", "тему"}


def to_words(text: str) -> set[str]:
    """«Что такое отрезок?» -> {"отрез"}.

    Берём первые 5 букв слова, чтобы «отрезок» и «отрезка» совпадали.
    """
    words = re.findall(r"[а-яёa-z0-9]+", text.lower())
    return {w[:5] for w in words if w not in STOP_WORDS and len(w) > 1}


def load_pieces() -> list[dict]:
    """Читаем все материалы в список кусков {"title", "text"}."""
    pieces = []
    for folder in MATERIAL_DIRS:
        for path in folder.glob("*.md"):
            if path.stem.lower() != "readme":
                pieces.append({"title": path.stem, "text": path.read_text(encoding="utf-8")})
        for path in folder.glob("*.json"):
            for task in json.loads(path.read_text(encoding="utf-8"))["tasks"]:
                pieces.append({"title": task["task_id"], "text": task["content"]})
    return pieces


def search(question: str, top: int = 3) -> list[dict]:
    question_words = to_words(question)
    scored = []
    for piece in load_pieces():
        score = len(question_words & to_words(piece["text"]))
        if score > 0:
            scored.append((score, piece))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [piece for score, piece in scored[:top]]
