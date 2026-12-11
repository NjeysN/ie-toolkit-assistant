"""The assistant: read → check → solve → explain.

1. The language model reads the conversation and fills in the `Extraction` structure.
2. Plain code checks it and either asks a question or picks the method (planning.py).
3. The IE Toolkit API computes the answer.
4. The model explains the result; the explanation is only used if every number in it is verified.
"""
from dataclasses import dataclass, field

from .explain import allowed_numbers, facts_for_model, template, unverified_numbers
from .llm import LLMClient, ModelUnavailable, QuotaExceeded
from .messages import ask_text
from .planning import make_plan
from .schema import Extraction
from .solver import SolverClient, SolverError


@dataclass
class Reply:
    kind: str                       # "answer", "question", "out_of_scope", "error", "quota", "busy"
    text: str
    rule: str | None = None
    extraction: Extraction | None = None
    result: dict | None = None
    explanation_source: str | None = None       # "model" or "template"
    rejected_numbers: list[float] = field(default_factory=list)


BUSY_TEXT = {
    "tr": "Model şu anda çok yoğun. Lütfen birkaç dakika sonra tekrar deneyin.",
    "en": "The model is very busy right now. Please try again in a few minutes.",
}

QUOTA_TEXT = {
    "tr": "Demonun günlük model kotası doldu. Lütfen yarın tekrar deneyin.",
    "en": "The demo's daily model quota is used up. Please try again tomorrow.",
}


def conversation_text(messages: list[dict]) -> str:
    return "\n".join(f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}" for m in messages)


def guess_language(text: str) -> str:
    return "tr" if any(c in text for c in "çğıöşüÇĞİÖŞÜ") else "en"


class Assistant:
    def __init__(self, llm: LLMClient, solver: SolverClient, model_explanations: bool = True):
        self.llm = llm
        self.solver = solver
        self.model_explanations = model_explanations

    def respond(self, messages: list[dict]) -> Reply:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        try:
            extraction = self.llm.extract(conversation_text(messages))
        except QuotaExceeded:
            return Reply("quota", QUOTA_TEXT[guess_language(last_user)])
        except ModelUnavailable:
            return Reply("busy", BUSY_TEXT[guess_language(last_user)])

        lang = extraction.language.value
        plan = make_plan(extraction)
        if plan.kind == "reject":
            return Reply("out_of_scope", ask_text(plan.message_key, lang, plan.details), extraction=extraction)
        if plan.kind == "ask":
            return Reply("question", ask_text(plan.message_key, lang, plan.details), extraction=extraction)

        try:
            result = self.solver.solve(plan.endpoint, plan.payload)
        except SolverError as e:
            return Reply("error", str(e), rule=plan.rule, extraction=extraction)

        fallback = template(plan.rule, result, lang, extraction.time_unit)
        reply = Reply("answer", fallback, rule=plan.rule, extraction=extraction, result=result,
                      explanation_source="template")
        if not self.model_explanations:
            return reply

        try:
            text = self.llm.explain(facts_for_model(plan.rule, plan.payload, result, lang, extraction.time_unit), lang)
        except Exception:   # quota or any model problem: the template is always a correct answer
            return reply

        bad = unverified_numbers(text, allowed_numbers(plan.payload, result, fallback))
        if bad or not text:
            reply.rejected_numbers = bad
            return reply
        reply.text, reply.explanation_source = text, "model"
        return reply
