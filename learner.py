"""Карточка ученика + интересы из базы данных."""
import json

import psycopg2

from config import DATABASE_URL, LEARNERS_DIR


def interests_from_db(learner_id: str) -> list[str]:
    """Интересы из таблицы child_interests. Пустой список, если базы нет."""
    try:
        with psycopg2.connect(DATABASE_URL, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ci.tag FROM children c
                    JOIN child_interests ci ON ci.child_id = c.id
                    WHERE c.learner_id = %s
                    """,
                    (learner_id,),
                )
                return [row[0] for row in cur.fetchall()]
    except psycopg2.Error:
        return []


def load_profile(learner_id: str) -> dict:
    """Берём из карточки только то, что можно показать модели.

    Настоящее ФИО (legal_name) и оценки ребёнка модели не передаём.
    """
    with open(LEARNERS_DIR / f"{learner_id}.json", encoding="utf-8") as f:
        card = json.load(f)

    db_interests = interests_from_db(learner_id)
    goal = card["rag_context"]["current_goal"]

    return {
        "name": card["pseudonym"],
        "grade": card["grade"],
        "topic_id": goal["topic_id"],
        "goal": goal["goal"],
        "difficulties": [d["description"] for d in card["rag_context"]["priority_difficulties"]],
        "style": card["profile"]["explanation_style"],
        "interests": db_interests or card["interests"],
        "interests_source": "db" if db_interests else "card",
    }


def profile_as_text(profile: dict) -> str:
    return (
        f"Имя: {profile['name']}, {profile['grade']} класс\n"
        f"Цель: {profile['goal']}\n"
        f"Трудности: {'; '.join(profile['difficulties'])}\n"
        f"Как объяснять: {profile['style']}\n"
        f"Интересы: {', '.join(profile['interests'][:3])}"
    )
