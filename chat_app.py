"""Чат занятия: план урока, шаги, итоги. Ответы видны только взрослому."""
from __future__ import annotations

import os
import uuid

import streamlit as st
from fastapi import HTTPException

import agent
from config import LLM_MODEL, LLM_URL
from learner import list_learners, load_journal, load_memory, load_profile, memory_as_text
from tasks import generate_task

st.set_page_config(page_title="TeachCopilot", page_icon="🎒", layout="centered")
st.title("🎒 TeachCopilot")
st.caption("Урок по учебным материалам. Доп. вопрос остаётся в теме занятия.")


def new_thread(learner_id: str) -> None:
    profile = load_profile(learner_id)
    st.session_state.thread_id = f"{learner_id}-{uuid.uuid4().hex[:8]}"
    st.session_state.learner_id = learner_id
    st.session_state.lesson = ""
    st.session_state.answer_key = ""
    st.session_state.lesson_ok = False
    st.session_state.lesson_started = False
    st.session_state.step = ""
    st.session_state.summary = ""
    st.session_state.memory_note = ""
    st.session_state.probe = ""
    st.session_state.messages = [
        {
            "role": "assistant",
            "kind": "welcome",
            "content": (
                f"Привет, {profile['name']}! Могу объяснить тему «{profile['goal']}» "
                "или ответить на вопрос. Кнопка «Создать урок» слева соберёт план занятия."
            ),
        }
    ]


with st.sidebar:
    st.header("Занятие")
    learners = list_learners()
    learner_id = st.selectbox("Ученик", learners, index=learners.index("ivanov-ivan") if "ivanov-ivan" in learners else 0)
    model = st.text_input("Модель", value=os.getenv("LLM_MODEL", LLM_MODEL)).strip()
    base_url = st.text_input("Адрес модели", value=os.getenv("LLM_URL", LLM_URL)).strip()
    minutes = st.slider("Длительность, минут", 5, 40, 15, step=5)
    topic = st.text_input("Тема", placeholder="отрезок или деление столбиком").strip()

if st.session_state.get("learner_id") != learner_id:
    new_thread(learner_id)

try:
    profile = load_profile(learner_id)
except (FileNotFoundError, KeyError, OSError) as exc:
    st.error(f"Не удалось прочитать карточку ученика: {exc}")
    st.stop()

with st.sidebar:
    st.divider()
    st.subheader(profile["name"])
    st.write(f"{profile['grade']} класс")
    st.write(f"Цель: {profile['goal']}")
    st.write(f"Интересы: {', '.join(profile['interests'][:3]) or 'не указаны'}")
    prior = load_memory(learner_id)
    if memory_as_text(prior):
        with st.expander("Прошлое занятие"):
            st.markdown(memory_as_text(prior))
    mistakes = []
    for lesson in load_journal(learner_id):
        for event in lesson["events"]:
            if event.get("kind") in {"error", "stuck"}:
                mistakes.append((lesson.get("opened_at") or "—", event))
    if mistakes:
        with st.expander("Ошибки по урокам"):
            for opened, event in mistakes[-8:]:
                stuck = event.get("stuck_at") or "ответ"
                st.markdown(f"**{opened}** {event.get('task') or 'пример'}")
                st.caption(f"Ответ ребёнка: {event.get('child') or '—'}. Затык: {stuck}.")
                if event.get("note"):
                    st.caption(event["note"])
    if st.session_state.get("probe"):
        st.write(f"Ищем затык: {st.session_state.probe}")
    if st.session_state.step:
        st.write(f"Шаг: {st.session_state.step}")
    if st.session_state.get("memory_note"):
        st.caption(st.session_state.memory_note)

    def use_model() -> None:
        if not model or not base_url:
            raise ValueError("Укажите модель и адрес сервера.")
        os.environ["LLM_MODEL"] = model
        os.environ["LLM_URL"] = base_url

    if st.button("Создать урок", type="primary", use_container_width=True):
        subject = topic or profile["goal"]
        with st.spinner("Собираю урок по материалам..."):
            try:
                use_model()
                result = agent.run(
                    learner_id,
                    f"объясни тему {subject}. Длительность: {minutes} минут.",
                    st.session_state.thread_id,
                )
            except Exception as exc:
                st.error("Не удалось создать урок. Проверьте, что Ollama запущена и модель скачана.")
                st.caption(str(exc))
            else:
                st.session_state.lesson = result["answer"]
                st.session_state.answer_key = result["answer_key"]
                st.session_state.lesson_ok = not result["feedback"]
                st.session_state.lesson_started = False
                st.session_state.step = result["step"]
                st.session_state.summary = ""
                st.session_state.messages = [
                    st.session_state.messages[0],
                    {
                        "role": "assistant",
                        "kind": "lesson",
                        "content": result["answer"],
                        "answer_key": result["answer_key"],
                        "sources": result["sources"],
                        "feedback": result["feedback"],
                    },
                ]
                st.rerun()

    if st.button(
        "Начать урок",
        use_container_width=True,
        disabled=not st.session_state.lesson_ok or st.session_state.lesson_started,
        help="Сначала нужен урок, который прошёл проверку.",
    ):
        with st.spinner("Начинаю с разминки..."):
            try:
                use_model()
                result = agent.start(learner_id, st.session_state.thread_id)
            except Exception as exc:
                st.error("Не удалось начать урок.")
                st.caption(str(exc))
            else:
                st.session_state.lesson_started = True
                st.session_state.step = result["step"]
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "kind": "lesson_start",
                        "content": result["answer"],
                        "sources": result["sources"],
                    }
                )
                st.rerun()

    if st.button("Задача из банка", use_container_width=True):
        with st.spinner("Подбираю задачу..."):
            try:
                use_model()
                task = generate_task(learner_id)
            except HTTPException as exc:
                st.error(exc.detail)
            except Exception as exc:
                st.error("Не удалось составить задачу.")
                st.caption(str(exc))
            else:
                st.session_state.messages.append(
                    {"role": "assistant", "kind": "task", "content": task["task"]}
                )
                st.rerun()

    can_summarize = bool(st.session_state.lesson) or any(
        message["role"] == "user" for message in st.session_state.messages
    )
    if st.button("Сделать саммари", use_container_width=True, disabled=not can_summarize):
        with st.spinner("Собираю итоги..."):
            try:
                use_model()
                result = agent.summarize(learner_id, st.session_state.thread_id)
            except Exception as exc:
                st.error("Не удалось составить итоги.")
                st.caption(str(exc))
            else:
                st.session_state.summary = result["summary"]
                st.session_state.memory_note = "Итоги и проверенные шаги записаны для следующего занятия."
                st.session_state.messages.append(
                    {"role": "assistant", "kind": "summary", "content": result["summary"]}
                )
                st.rerun()

    if st.button("Новый диалог", use_container_width=True):
        new_thread(learner_id)
        st.rerun()

    if st.session_state.lesson:
        st.download_button(
            "Скачать урок (.md)",
            st.session_state.lesson,
            file_name="lesson.md",
            mime="text/markdown",
            use_container_width=True,
        )
    if st.session_state.answer_key:
        st.download_button(
            "Скачать ответы (.md)",
            st.session_state.answer_key,
            file_name="answers.md",
            mime="text/markdown",
            use_container_width=True,
        )
    if st.session_state.summary:
        st.download_button(
            "Скачать итоги (.md)",
            st.session_state.summary,
            file_name="summary.md",
            mime="text/markdown",
            use_container_width=True,
        )
    has_history = bool(st.session_state.lesson) or any(
        message["role"] == "user" or message.get("kind") in {"task", "lesson_start", "summary"}
        for message in st.session_state.messages
    )
    saved = agent.thread_state(st.session_state.thread_id) if has_history else {}
    seen: list[str] = []
    for message in st.session_state.messages:
        for title in message.get("sources") or []:
            if title not in seen:
                seen.append(title)
    for title in [piece["title"] for piece in saved.get("pieces") or []]:
        if title not in seen:
            seen.append(title)
    report = (
        agent.teacher_history_markdown(
            profile=profile,
            step=st.session_state.step,
            lesson=st.session_state.lesson,
            answer_key=st.session_state.answer_key,
            messages=st.session_state.messages,
            checked=list(saved.get("checked") or []),
            summary=st.session_state.summary,
            sources=seen,
        )
        if has_history
        else "История пока пуста.\n"
    )
    st.download_button(
        "Скачать историю для учителя (.md)",
        report,
        file_name="lesson-history.md",
        mime="text/markdown",
        use_container_width=True,
        disabled=not has_history,
        help="План, ответы, переписка и проверенные вычисления.",
    )

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("feedback"):
            st.warning("Урок не прошёл проверку: " + message["feedback"])
        if message.get("answer_key"):
            with st.expander("Ответы для взрослого"):
                st.markdown(message["answer_key"])
        if message.get("sources"):
            st.caption("Материалы: " + ", ".join(message["sources"]))

question = st.chat_input("Напишите сообщение...", max_chars=4000)
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            try:
                use_model()
                result = agent.run(learner_id, question, st.session_state.thread_id)
            except Exception as exc:
                st.session_state.messages.pop()
                st.error("Не удалось получить ответ. Проверьте Ollama и модель.")
                st.caption(str(exc))
            else:
                st.session_state.step = result["step"]
                st.session_state.probe = result.get("probe") or ""
                st.markdown(result["answer"])
                if result["sources"]:
                    st.caption("Материалы: " + ", ".join(result["sources"]))
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": result["answer"],
                        "sources": result["sources"],
                    }
                )
                st.rerun()

st.caption("Переписка живёт, пока открыта эта вкладка и не перезапущен чат.")
