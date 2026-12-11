"""HTTP API for the demo page.

Run locally:  uvicorn assistant.api:app --reload
Settings (environment variables): GEMINI_API_KEY, GEMINI_MODEL, SOLVER_URL, ALLOWED_ORIGINS,
RATE_LIMIT_PER_HOUR (per visitor), DAILY_LIMIT (all visitors together, protects the free quota).
"""
import os
import threading
import time
from collections import defaultdict, deque
from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .llm import GeminiClient
from .pipeline import Assistant
from .solver import SolverClient


class Message(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=2000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=12)


class RateLimiter:
    """At most `per_hour` requests per visitor per hour, and `per_day` requests in total per day."""

    def __init__(self, per_hour: int, per_day: int):
        self.per_hour, self.per_day = per_hour, per_day
        self._visits: dict[str, deque] = defaultdict(deque)
        self._day, self._today = date.today(), 0
        self._lock = threading.Lock()

    def check(self, visitor: str) -> str | None:
        """Returns None if allowed, otherwise "visitor" or "daily"."""
        now = time.monotonic()
        with self._lock:
            if date.today() != self._day:
                self._day, self._today = date.today(), 0
            if self._today >= self.per_day:
                return "daily"
            visits = self._visits[visitor]
            while visits and now - visits[0] > 3600:
                visits.popleft()
            if len(visits) >= self.per_hour:
                return "visitor"
            visits.append(now)
            self._today += 1
            return None


def create_app(assistant: Assistant | None = None, limiter: RateLimiter | None = None) -> FastAPI:
    app = FastAPI(title="IE Toolkit Assistant")
    origins = os.environ.get("ALLOWED_ORIGINS", "https://njeysn.github.io").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["content-type"])

    state = {"assistant": assistant}
    limiter = limiter or RateLimiter(int(os.environ.get("RATE_LIMIT_PER_HOUR", "20")),
                                     int(os.environ.get("DAILY_LIMIT", "200")))

    def get_assistant() -> Assistant:
        if state["assistant"] is None:   # created on first use so the server starts without a key
            state["assistant"] = Assistant(GeminiClient(), SolverClient())
        return state["assistant"]

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/wake")
    def wake():
        """The demo page calls this on load, so both free servers start waking up before the first question."""
        return {"assistant": "ok", "solver": "ok" if get_assistant().solver.health() else "starting"}

    @app.post("/api/chat")
    def chat(body: ChatRequest, request: Request):
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
        blocked = limiter.check(visitor)
        if blocked:
            raise HTTPException(429, "Too many requests from you. Please wait a while." if blocked == "visitor"
                                else "The demo's daily limit is reached. Please try again tomorrow.")

        reply = get_assistant().respond([m.model_dump() for m in body.messages])
        return {
            "kind": reply.kind,
            "text": reply.text,
            "method": reply.rule,
            "explanationSource": reply.explanation_source,
            "understood": reply.extraction.model_dump(mode="json") if reply.extraction else None,
            "result": reply.result,
        }

    return app


app = create_app()
