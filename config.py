"""Все настройки в одном месте."""
import os
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

# Модель: Ollama по умолчанию. Для LM Studio: http://127.0.0.1:1234/v1
LLM_URL = os.getenv("LLM_URL", "http://127.0.0.1:11434/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")

# Учебные материалы и карточки учеников.
MATERIAL_DIRS = [DATA / "books", DATA / "knowledge"]
TASKS_FILE = DATA / "knowledge" / "math_g4_division_demo.json"
LEARNERS_DIR = DATA / "learners"

# База данных с интересами детей. Если её нет, интересы берутся из карточки.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/teachcopilot")
