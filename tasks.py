"""Индивидуальное задание: берём задачу из банка и оформляем через интересы ребёнка."""
import json

from fastapi import HTTPException

from config import TASKS_FILE
from learner import load_profile, profile_as_text
from llm import ask_llm


def generate_task(learner_id: str) -> dict:
    profile = load_profile(learner_id)

    with open(TASKS_FILE, encoding="utf-8") as f:
        all_tasks = json.load(f)["tasks"]
    matching = [t for t in all_tasks if t["topic_id"] == profile["topic_id"]]
    if not matching:
        raise HTTPException(404, f"В банке нет задач по теме {profile['topic_id']}")
    task = matching[0]

    system = (
        "Ты составляешь задания для ребёнка 3–4 класса.\n"
        "Перепиши задачу так, чтобы сюжет был связан с одним интересом ребёнка. "
        "Числа и математику не меняй. Ответ не пиши.\n\n"
        f"Об ученике:\n{profile_as_text(profile)}"
    )
    return {
        "task_id": task["task_id"],
        "task": ask_llm(system, task["content"]),
        "expected_answer": task["answer"],
        "interests_source": profile["interests_source"],
    }
