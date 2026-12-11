from assistant.llm import FakeClient, QuotaExceeded
from assistant.pipeline import Assistant
from assistant.schema import JobIn, Language, Objective
from conftest import TWO_MACHINE, extraction
from assistant.schema import ProblemType

MSG = [{"role": "user", "content": "beş iş var, geç kalan iş sayısı en az olsun"}]


def make(explanation=None, extractions=None):
    return FakeClient(extractions or {"beş iş": extraction(Objective.LATE_JOBS)}, explanation)


def test_answer_comes_from_the_solver(solver):
    reply = Assistant(make(), solver, model_explanations=False).respond(MSG)
    assert reply.kind == "answer" and reply.rule == "MooreHodgson"
    assert [s["id"] for s in reply.result["sequence"]] == ["B", "A", "D", "E", "C"]
    assert "B → A → D → E → C" in reply.text and reply.explanation_source == "template"


def test_model_explanation_is_used_when_every_number_checks_out(solver):
    good = lambda facts, lang: "Sırayla B, A, D, E, C yapın. Sadece 1 iş geç kalır ve tüm işler 28 günde biter."
    reply = Assistant(make(good), solver).respond(MSG)
    assert reply.explanation_source == "model" and reply.text.startswith("Sırayla")


def test_model_explanation_with_a_made_up_number_is_replaced(solver):
    bad = lambda facts, lang: "Tüm işler 27 günde biter."     # the real makespan is 28
    reply = Assistant(make(bad), solver).respond(MSG)
    assert reply.explanation_source == "template" and reply.rejected_numbers == [27.0]
    assert "27" not in reply.text


def test_model_failure_during_explanation_falls_back_to_the_template(solver):
    def broken(facts, lang):
        raise QuotaExceeded("429")
    reply = Assistant(make(broken), solver).respond(MSG)
    assert reply.kind == "answer" and reply.explanation_source == "template"


def test_quota_during_extraction_gives_a_clear_message(solver):
    class QuotaClient(FakeClient):
        def extract(self, conversation):
            raise QuotaExceeded("429")
    reply = Assistant(QuotaClient({}), solver).respond(MSG)
    assert reply.kind == "quota" and "kota" in reply.text


def test_missing_information_gives_a_question_in_the_users_language(solver):
    e = extraction(Objective.LATE_JOBS, [JobIn(id="A", processing_time=3)], lang=Language.EN)
    reply = Assistant(make(extractions={"beş iş": e}), solver).respond(MSG)
    assert reply.kind == "question" and "due date" in reply.text and reply.result is None


def test_solver_rejection_is_reported(solver):
    e = extraction(Objective.MEAN_FLOW_TIME, [JobIn(id="BAD", processing_time=1)])
    reply = Assistant(make(extractions={"beş iş": e}), solver).respond(MSG)
    assert reply.kind == "error" and "negative" in reply.text


def test_whole_conversation_is_sent_to_the_model(solver):
    seen = {}

    class Recording(FakeClient):
        def extract(self, conversation):
            seen["text"] = conversation
            return extraction(Objective.MAKESPAN, TWO_MACHINE, ProblemType.FLOW_SHOP)

    messages = [{"role": "user", "content": "iki makine..."}, {"role": "assistant", "content": "Hedefiniz?"},
                {"role": "user", "content": "hepsi en erken bitsin"}]
    reply = Assistant(Recording({}), solver, model_explanations=False).respond(messages)
    assert "User: iki makine" in seen["text"] and "Assistant: Hedefiniz?" in seen["text"]
    assert reply.rule == "Johnson" and reply.result["makespan"] == 35


def test_overloaded_model_gives_a_busy_message_not_a_crash(solver):
    from assistant.llm import ModelUnavailable

    class Busy(FakeClient):
        def extract(self, conversation):
            raise ModelUnavailable("503")
    reply = Assistant(Busy({}), solver).respond(MSG)
    assert reply.kind == "busy" and "yoğun" in reply.text


def test_gemini_client_retries_overload_then_gives_up(monkeypatch):
    from google.genai import errors
    from assistant import llm

    calls = []

    class Models:
        def generate_content(self, **kwargs):
            calls.append(1)
            raise errors.ServerError(503, {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE"}})

    client = llm.GeminiClient(model="test", api_key="x", retry_delays=(0, 0))
    client._client = type("C", (), {"models": Models()})()
    try:
        client.explain("{}", "en")
        raise AssertionError("expected ModelUnavailable")
    except llm.ModelUnavailable:
        pass
    assert len(calls) == 3   # first try + 2 retries
