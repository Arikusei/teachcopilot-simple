"""Отправить текст модели и получить ответ."""
import os

import requests

from config import LLM_MODEL, LLM_URL


def ask_llm(system: str, user: str, max_tokens: int = 600) -> str:
    response = requests.post(
        f"{os.getenv('LLM_URL', LLM_URL)}/chat/completions",
        json={
            "model": os.getenv("LLM_MODEL", LLM_MODEL),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.3,
            "max_tokens": max_tokens,
            # Иначе Ollama выгружает модель через 5 минут, и следующий
            # запрос не успевает за таймаут: загрузка 14b занимает ~2.5 мин.
            "keep_alive": "30m",
        },
        timeout=300,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Модель вернула пустой или нетекстовый ответ.")
    return content.strip()
