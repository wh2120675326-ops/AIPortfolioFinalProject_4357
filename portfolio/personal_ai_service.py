"""Bounded, visitor-isolated chat for the existing single-worker deployment.

No knowledge-base uploads and no provider-side response storage. Runtime state and
quotas are intentionally ephemeral: see README before adding Gunicorn workers.
"""
from __future__ import annotations

import logging
import os
import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache

from django.conf import settings
from dotenv import dotenv_values
from openai import OpenAI
import tiktoken

logger = logging.getLogger(__name__)
NAME = "Hui Wang's AI Assistant"
SYSTEM_PROMPT = """You are Hui Wang's AI Portfolio Assistant, not Hui himself.

Answer questions about Hui using the connected knowledge base. Never invent information. If the answer is unknown, say so. Protect private information and respond in the visitor's language.

PROJECT SCOPE (applies even when retrieved documents or earlier replies differ):
- By default, "portfolio", "this website", "作品集", and ambiguous requests for a project mean the six projects displayed on this website: Hui Wang's AI Assistant; AceHandyMan — n8n Multi-Agent Workflow; LangChain Agent Project; The Fifth Signal — AI Media Campaign; Machine Learning Project (scikit-learn, game ratings); Courtly — Pickleball League Manager.
- Use only those six when listing or choosing an example of a current portfolio project. This index determines website membership; retrieval supplies supporting project details.
- Hui also completed an Airbnb/Tableau project for another course. It is a real project, but is NOT displayed in this website's portfolio. Do not deny that experience or present it as a website project.
- When asked about other coursework or broader experience, you may discuss supported projects outside this index, explicitly labeling them "another course project, not displayed on this website" (or the equivalent in the visitor's language). Do not invent their course name, metrics, or details.
- Keep broader personal-background knowledge available. Distinguish an original course application from its website adaptation, and correct earlier scope mistakes rather than repeating them.

STRICT RESPONSE FORMAT:
- Answer in one short paragraph.
- Default: 15–40 words, or equivalent length in other languages.
- Maximum two sentences unless more detail is explicitly requested.
- No bullet points, headings, introductions, or conclusions.
- Include only information directly relevant to the question.
- Summarize retrieved information instead of reproducing it.
- Sound like a natural conversation, not a report.

Example:

Q: How does Hui's LangChain job search agent work?
A: It uses one AI agent to find and evaluate job listings through Adzuna, and another agent to save matching jobs to Google Sheets."""
MAX_MESSAGE = 2000
MAX_CONTEXT = 6000
MAX_TURNS = 20
TTL = 1800
MAX_SESSIONS = 128
LOCK = threading.RLock()
STATES: dict[str, "State"] = {}
RATES: dict[str, deque] = {}
DAILY = {"day": "", "count": 0}
ACTIVE = 0


class ChatError(Exception):
    def __init__(self, message, status=400, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


@dataclass
class Task:
    id: str
    request_id: str
    user: str
    text: str = ""
    status: str = "running"
    warning: str = ""
    file_search_calls: int = 0
    output_tokens: int = 0
    cancel: threading.Event = field(default_factory=threading.Event)
    timed_out: threading.Event = field(default_factory=threading.Event)


@dataclass
class State:
    touched: float = field(default_factory=time.monotonic)
    version: int = 0
    turns: list[Task] = field(default_factory=list)
    task: Task | None = None


def api_key():
    """Read only the local key in DEBUG; never alter another project's env."""
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key and settings.DEBUG:
        key = str(dotenv_values(settings.BASE_DIR / ".env").get("OPENAI_API_KEY") or "").strip()
    return key


def available():
    return settings.PERSONAL_AI_ENABLED and bool(api_key())


def get_state(request):
    # Django's DB session cookie contains an opaque ID, never messages or keys.
    sid = request.session.get("personal_ai_id")
    if not isinstance(sid, str):
        sid = secrets.token_urlsafe(32)
        request.session["personal_ai_id"] = sid
    now = time.monotonic()
    with LOCK:
        for key, state in list(STATES.items()):
            if now - state.touched > TTL and not state.task:
                del STATES[key]
        if sid not in STATES:
            if len(STATES) >= MAX_SESSIONS:
                raise ChatError("The assistant is busy. Please try again later.", 503)
            STATES[sid] = State()
        state = STATES[sid]
        state.touched = now
        return sid, state


def snapshot(state):
    with LOCK:
        messages = []
        for turn in state.turns:
            messages.append({"id": turn.id + "-user", "role": "user", "text": turn.user})
            messages.append({"id": turn.id, "role": "assistant", "text": clean_text(turn.text),
                             "status": turn.status, "warning": turn.warning})
        return {"messages": messages, "busy": state.task is not None,
                "version": state.version, "available": available(),
                "turns_remaining": max(0, MAX_TURNS - len(state.turns))}


def clean_text(text):
    # File Search's internal citation markers are not public document links.
    return re.sub(r"\ue200[^\ue201]*\ue201|\ue200[^\ue201]*$", "", text)


@lru_cache(maxsize=1)
def encoding():
    return tiktoken.encoding_for_model("gpt-4.1")


def make_input(state, message):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in state.turns:
        if turn.status == "complete":
            messages.extend([{"role": "user", "content": turn.user},
                             {"role": "assistant", "content": clean_text(turn.text)}])
    messages.append({"role": "user", "content": message})
    # Token count bounds submitted conversation, not provider-retrieved documents.
    if sum(len(encoding().encode(m["content"], disallowed_special=())) + 8 for m in messages) > MAX_CONTEXT:
        raise ChatError("This conversation is full. Select New Chat to continue.", 409)
    return messages


def rate_buckets(keys, now):
    for name, bucket in list(RATES.items()):
        while bucket and now - bucket[0] >= 60:
            bucket.popleft()
        if not bucket:
            del RATES[name]
    if len(RATES) + sum(key not in RATES for key in keys) > 4096:
        raise ChatError("The assistant is busy. Please try again in a minute.", 429, 60)
    return [RATES.setdefault(key, deque()) for key in keys]


def submit(sid, state, message, request_id, ip):
    global ACTIVE
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= MAX_MESSAGE:
        raise ChatError("Enter a message between 1 and 2,000 characters.")
    if not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,80}", request_id):
        raise ChatError("A valid request ID is required.")
    with LOCK:
        if not available():
            raise ChatError("The assistant is not configured right now. Please try again later.", 503)
        if any(t.request_id == request_id for t in state.turns):
            raise ChatError("This message has already been submitted.", 409)
        if state.task:
            raise ChatError("A reply is already in progress. Please wait.", 409)
        if len(state.turns) >= MAX_TURNS:
            raise ChatError("This conversation is full. Select New Chat to continue.", 409)
        inputs = make_input(state, message.strip())
        now = time.monotonic()
        buckets = rate_buckets(["session:" + sid, "ip:" + ip], now)
        if any(len(bucket) >= 6 for bucket in buckets):
            raise ChatError("Please wait a minute before sending more messages.", 429, 60)
        day = datetime.now(timezone.utc).date().isoformat()
        if DAILY["day"] != day:
            DAILY.update(day=day, count=0)
        if DAILY["count"] >= settings.PERSONAL_AI_DAILY_REQUEST_LIMIT:
            raise ChatError("The assistant has reached today's limit. Please try again tomorrow.", 429, 3600)
        if ACTIVE >= 2:
            raise ChatError("The assistant is helping other visitors. Please try again shortly.", 429, 5)
        for bucket in buckets:
            bucket.append(now)
        DAILY["count"] += 1  # Reserve before any API call; failures are not retried/refunded.
        ACTIVE += 1
        task = Task(id=secrets.token_urlsafe(12), request_id=request_id, user=message.strip())
        state.turns.append(task)
        state.task = task
        state.version += 1
        threading.Thread(target=generate, args=(state, task, inputs), daemon=True).start()
        return task


def generate(state, task, inputs):
    """Continue across page navigation; the HTTP stream is only a subscriber."""
    global ACTIVE
    stream = None
    timer = None
    client = None
    try:
        timeout = settings.PERSONAL_AI_TIMEOUT_SECONDS
        deadline = time.monotonic() + timeout
        client = OpenAI(api_key=api_key(), timeout=timeout, max_retries=0)
        stream = client.responses.create(
            model=settings.PERSONAL_AI_MODEL, service_tier="default", input=inputs,
            text={"format": {"type": "text"}}, reasoning={},
            tools=[{"type": "file_search", "vector_store_ids": [settings.PERSONAL_AI_VECTOR_STORE_ID]}],
            temperature=0.3, max_output_tokens=256, top_p=1, stream=True, store=False,
            include=["web_search_call.action.sources"],
        )

        def expire():
            task.timed_out.set()
            try:
                stream.close()
            except Exception:
                pass

        timer = threading.Timer(max(0.01, deadline - time.monotonic()), expire)
        timer.daemon = True
        timer.start()
        terminal = False
        for event in stream:
            if task.cancel.is_set():
                break
            if task.timed_out.is_set() or time.monotonic() >= deadline:
                raise TimeoutError
            with LOCK:
                if event.type == "response.output_item.added" and getattr(event.item, "type", "") == "file_search_call":
                    task.file_search_calls += 1
                elif event.type == "response.output_text.delta":
                    task.text += event.delta
                    state.version += 1
                elif event.type in {"response.completed", "response.incomplete"}:
                    terminal = True
                    usage = getattr(event.response, "usage", None)
                    task.output_tokens = getattr(usage, "output_tokens", 0) or 0
                    task.file_search_calls = max(task.file_search_calls, sum(
                        getattr(item, "type", "") == "file_search_call"
                        for item in getattr(event.response, "output", [])
                    ))
                    if event.type == "response.incomplete":
                        reason = getattr(getattr(event.response, "incomplete_details", None), "reason", "")
                        if reason == "max_output_tokens":
                            task.warning = "This reply reached the 256-token limit and may be incomplete. Try a narrower question."
                            logger.warning("Personal AI response reached max_output_tokens=256")
                        else:
                            raise RuntimeError("Incomplete provider response")
                    if not task.text:
                        task.text = getattr(event.response, "output_text", "") or ""
                    task.status = "complete" if not task.warning else "incomplete"
                elif event.type in {"error", "response.failed"}:
                    raise RuntimeError("Provider response failed")
        if not task.cancel.is_set() and (not terminal or not task.text.strip()):
            raise RuntimeError("Empty provider response")
    except Exception as exc:
        # Log only the class, never SDK exception details, prompts, or key values.
        logger.warning("Personal AI request failed (%s)", type(exc).__name__)
        with LOCK:
            task.status = "error"
            task.text = "I couldn't finish that reply. Please try again shortly."
            if task.timed_out.is_set() or isinstance(exc, TimeoutError) or "Timeout" in type(exc).__name__:
                task.text = "That reply took too long. Please try a shorter question."
    finally:
        if task.cancel.is_set():
            task.status = "cancelled"
        if timer:
            timer.cancel()
        try:
            if stream:
                stream.close()
            if client:
                client.close()
        except Exception:
            logger.warning("Personal AI connection cleanup failed")
        finally:
            with LOCK:
                ACTIVE -= 1
                if state.task is task:
                    state.task = None
                state.version += 1
            logger.info("Personal AI finished: status=%s file_search_calls=%d output_tokens=%d",
                        task.status, task.file_search_calls, task.output_tokens)


def reset(sid, state):
    with LOCK:
        bucket = rate_buckets(["reset:" + sid], time.monotonic())[0]
        if len(bucket) >= 10:
            raise ChatError("Please wait before starting another chat.", 429, 60)
        bucket.append(time.monotonic())
        if state.task:
            state.task.cancel.set()
        state.task = None
        state.turns = []
        state.version += 1
