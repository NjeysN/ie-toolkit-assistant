from fastapi.testclient import TestClient

from assistant.api import RateLimiter, create_app
from assistant.llm import FakeClient
from assistant.pipeline import Assistant
from assistant.schema import Objective
from conftest import extraction, recorded_solver


def client(per_hour=20, per_day=200):
    assistant = Assistant(FakeClient({"geç": extraction(Objective.LATE_JOBS)}), recorded_solver(), model_explanations=False)
    return TestClient(create_app(assistant, RateLimiter(per_hour, per_day)))


def chat(c, text="geç kalan en az olsun"):
    return c.post("/api/chat", json={"messages": [{"role": "user", "content": text}]})


def test_chat_returns_the_answer_and_what_was_understood():
    r = chat(client())
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "answer" and body["method"] == "MooreHodgson"
    assert body["understood"]["objective"] == "late_jobs" and len(body["understood"]["jobs"]) == 5


def test_each_visitor_is_rate_limited():
    c = client(per_hour=2)
    assert [chat(c).status_code for _ in range(3)] == [200, 200, 429]


def test_daily_limit_protects_the_free_quota():
    c = client(per_day=1)
    assert chat(c).status_code == 200
    r = chat(c)
    assert r.status_code == 429 and "daily" in r.json()["detail"]


def test_invalid_requests_are_rejected():
    c = client()
    assert c.post("/api/chat", json={"messages": [{"role": "system", "content": "x"}]}).status_code == 422
    assert c.post("/api/chat", json={"messages": []}).status_code == 422
    assert c.post("/api/chat", json={"messages": [{"role": "user", "content": "x" * 2001}]}).status_code == 422


def test_wake_reports_the_solver():
    assert client().get("/api/wake").json() == {"assistant": "ok", "solver": "ok"}
