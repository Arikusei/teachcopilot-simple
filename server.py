"""Простая версия TeachCopilot.

Запуск: .venv\\Scripts\\python.exe -m uvicorn server:app --port 8100
"""
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

import agent
import tasks

app = FastAPI(title="TeachCopilot simple")


class AskRequest(BaseModel):
    learner_id: str
    question: str
    thread_id: str = "default"


class ThreadRequest(BaseModel):
    learner_id: str
    thread_id: str = "default"


class TaskRequest(BaseModel):
    learner_id: str


def _run(func, *args):
    try:
        return func(*args)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/ask")
def ask(request: AskRequest):
    return _run(agent.run, request.learner_id, request.question, request.thread_id)


@app.post("/lesson/start")
def start_lesson(request: ThreadRequest):
    """Первый шаг уже созданного урока: только разминка и один вопрос."""
    return _run(agent.start, request.learner_id, request.thread_id)


@app.post("/summary")
def make_summary(request: ThreadRequest):
    """Итоги занятия по переписке. В зачёт идут только проверенные ответы."""
    return _run(agent.summarize, request.learner_id, request.thread_id)


@app.post("/history")
def history(request: ThreadRequest):
    """Переписка занятия для учителя: план, ответы, реплики и проверка вычислений."""
    text = _run(agent.lesson_history, request.thread_id)
    return PlainTextResponse(
        text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=lesson-history.md"},
    )


@app.post("/tasks")
def make_task(request: TaskRequest):
    return tasks.generate_task(request.learner_id)
