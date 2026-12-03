"""Все настройки в одном месте."""
import os
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

# Модель: Ollama по умолчанию. Для LM Studio: http://127.0.0.1:1234/v1
LLM_URL = os.getenv("LLM_URL", "http://127.0.0.1:11434/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:14b")

# Учебные материалы и карточки учеников.
MATERIAL_DIRS = [DATA / "books", DATA / "knowledge"]
TASKS_FILE = DATA / "knowledge" / "math_g4_division_demo.json"
LEARNERS_DIR = DATA / "learners"
# Память прошлого занятия: итоги и проверенные шаги. Карточку с ФИО не трогаем.
MEMORY_DIR = DATA / "memory"
# Журнал занятий: ошибки и найденные затыки. Карточку с ФИО не трогаем.
JOURNAL_DIR = DATA / "journal"

# База данных с интересами детей. Если её нет, интересы берутся из карточки.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/teachcopilot")
