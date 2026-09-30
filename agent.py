"""Агент на LangGraph: ответ на вопрос или мини-урок.

    load_profile -> route -> find -> (lesson | answer)

Состояние хранится по thread_id, поэтому доп. вопрос ребёнка
попадает в тот же урок.
"""
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from learner import load_profile, profile_as_text
from llm import ask_llm
from search import search

PERSONA = (
    "Ты — добрый помощник для ребёнка 3–4 класса. "
    "Объясняй коротко, простыми словами, без упрёков. "
    "Интересы ребёнка используй только для примеров."
)


class State(TypedDict, total=False):
    learner_id: str
    question: str
    profile: dict
    mode: str          # "lesson" или "answer"
    pieces: list[dict]
    lesson: str        # текст урока, если он уже был
    history: list[str]
    answer: str


def load_profile_node(state: State) -> dict:
    return {"profile": load_profile(state["learner_id"])}


def route_node(state: State) -> dict:
    question = state["question"].lower()
    if "урок" in question or "объясни тему" in question:
        return {"mode": "lesson"}
    return {"mode": "answer"}


def find_node(state: State) -> dict:
    return {"pieces": search(state["question"])}


def pieces_as_text(pieces: list[dict]) -> str:
    return "\n\n".join(p["text"] for p in pieces) or "Ничего не найдено."


def lesson_node(state: State) -> dict:
    system = (
        f"{PERSONA}\n\n"
        "Проведи мини-урок на 5 минут: цель, 3 коротких шага, пример, "
        "одна задача для ребёнка (без ответа) и вопрос на понимание.\n\n"
        f"Об ученике:\n{profile_as_text(state['profile'])}\n\n"
        f"Учебный материал:\n{pieces_as_text(state['pieces'])}"
    )
    lesson = ask_llm(system, state["question"])
    return {
        "lesson": lesson,
        "answer": lesson,
        "history": [f"Ребёнок: {state['question']}", f"Помощник: {lesson}"],
    }


def answer_node(state: State) -> dict:
    history = state.get("history", [])
    system = (
        f"{PERSONA}\n\n"
        "Ответь на вопрос: объяснение, пример, один вопрос на понимание. До 150 слов.\n\n"
        f"Об ученике:\n{profile_as_text(state['profile'])}\n\n"
        f"Учебный материал:\n{pieces_as_text(state['pieces'])}"
    )
    if state.get("lesson"):
        system += f"\n\nСейчас идёт урок, отвечай в его теме:\n{state['lesson']}"
    if history:
        system += "\n\nРазговор до этого:\n" + "\n".join(history[-6:])

    answer = ask_llm(system, state["question"])
    return {
        "answer": answer,
        "history": history + [f"Ребёнок: {state['question']}", f"Помощник: {answer}"],
    }


def choose_next(state: State) -> str:
    return state["mode"]


builder = StateGraph(State)
builder.add_node("load_profile", load_profile_node)
builder.add_node("route", route_node)
builder.add_node("find", find_node)
builder.add_node("lesson", lesson_node)
builder.add_node("answer", answer_node)

builder.add_edge(START, "load_profile")
builder.add_edge("load_profile", "route")
builder.add_edge("route", "find")
builder.add_conditional_edges("find", choose_next, {"lesson": "lesson", "answer": "answer"})
builder.add_edge("lesson", END)
builder.add_edge("answer", END)

graph = builder.compile(checkpointer=InMemorySaver())


def run(learner_id: str, question: str, thread_id: str) -> dict:
    result = graph.invoke(
        {"learner_id": learner_id, "question": question},
        config={"configurable": {"thread_id": thread_id}},
    )
    return {
        "mode": result["mode"],
        "answer": result["answer"],
        "interests_source": result["profile"]["interests_source"],
        "sources": [p["title"] for p in result["pieces"]],
    }
