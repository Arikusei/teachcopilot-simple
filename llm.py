"""Отправить текст модели и получить ответ."""
import requests

from config import LLM_MODEL, LLM_URL


def ask_llm(system: str, user: str) -> str:
    response = requests.post(
        f"{LLM_URL}/chat/completions",
        json={
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.3,
            "max_tokens": 600,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
