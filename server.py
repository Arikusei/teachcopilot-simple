"""Простая версия TeachCopilot.

Запуск: .venv\\Scripts\\python.exe -m uvicorn server:app --port 8100
"""
from fastapi import FastAPI
from pydantic import BaseModel

import agent
import tasks

app = FastAPI(title="TeachCopilot simple")


class AskRequest(BaseModel):
    learner_id: str
    question: str
    thread_id: str = "default"


class TaskRequest(BaseModel):
    learner_id: str


@app.post("/ask")
def ask(request: AskRequest):
    return agent.run(request.learner_id, request.question, request.thread_id)


@app.post("/tasks")
def make_task(request: TaskRequest):
    return tasks.generate_task(request.learner_id)
