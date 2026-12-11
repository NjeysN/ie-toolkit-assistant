"""Explaining a result, with a guardrail.

The model may phrase the explanation, but language models can make up or miscalculate numbers. So every
number in its text must appear in the problem or the solver's result. If one doesn't, the model's text is
thrown away and a fixed template is used instead. Users never see an unchecked number.
"""
import json
import re

from .messages import METHOD_NAMES, WHY, fmt

NUMBER = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)?(?![\w])")


def numbers_in_text(text: str) -> list[float]:
    return [float(m.replace(",", ".")) for m in NUMBER.findall(text)]


def allowed_numbers(*sources) -> set[float]:
    """Every number in the given data, rounded the way the explanation might show it."""
    found: set[float] = set()

    def walk(value):
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            found.update({round(float(value), 2), round(float(value), 1), float(round(value))})
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, (list, tuple)):
            for v in value:
                walk(v)
                found.add(float(len(value)))
        elif isinstance(value, str):
            found.update(numbers_in_text(value))

    for s in sources:
        walk(s)
    return found


def unverified_numbers(text: str, allowed: set[float]) -> list[float]:
    """Numbers in `text` that don't come from the data. Small counting words like 1, 2, 3 are allowed."""
    return [n for n in numbers_in_text(text) if round(n, 2) not in allowed and not (n.is_integer() and 0 <= n <= 3)]


def template(rule: str, result: dict, lang: str, unit: str | None) -> str:
    """Fixed explanation built only from the solver's output."""
    u = f" {unit}" if unit else ""
    name = METHOD_NAMES[rule][lang]
    why = WHY[rule][lang]

    if "metrics" in result:  # single machine
        order = " → ".join(s["id"] for s in result["sequence"])
        m = result["metrics"]
        if lang == "tr":
            parts = [f"İşleri şu sırayla yapın: {order}.", f"Kullanılan yöntem: {name}. {why}",
                     f"Ortalama bitiş süresi {fmt(m['meanFlowTime'], lang)}{u}; tüm işler {fmt(m['makespan'], lang)}{u} sonunda biter."]
            if rule in ("EDD", "MooreHodgson") or m["lateJobs"] > 0:
                parts.append(f"Geç kalan iş sayısı: {m['lateJobs']}; en büyük gecikme: {fmt(max(m['maxLateness'], 0), lang)}{u}.")
        else:
            parts = [f"Process the jobs in this order: {order}.", f"Method: {name}. {why}",
                     f"The average completion time is {fmt(m['meanFlowTime'], lang)}{u}, and all jobs finish at {fmt(m['makespan'], lang)}{u}."]
            if rule in ("EDD", "MooreHodgson") or m["lateJobs"] > 0:
                parts.append(f"Late jobs: {m['lateJobs']}; worst lateness: {fmt(max(m['maxLateness'], 0), lang)}{u}.")
        return " ".join(parts)

    order = " → ".join(result["sequence"])
    saved = result["inputOrderMakespan"] - result["makespan"]
    if lang == "tr":
        return (f"İşleri şu sırayla yapın: {order}. Kullanılan yöntem: {name}. {why} "
                f"Tüm işler {fmt(result['makespan'], lang)}{u} sonunda biter; verilen sırayla bu süre "
                f"{fmt(result['inputOrderMakespan'], lang)}{u} olurdu ({fmt(saved, lang)}{u} kazanç).")
    return (f"Process the jobs in this order: {order}. Method: {name}. {why} "
            f"All jobs finish at {fmt(result['makespan'], lang)}{u}, compared with "
            f"{fmt(result['inputOrderMakespan'], lang)}{u} in the given order ({fmt(saved, lang)}{u} saved).")


def facts_for_model(rule: str, payload: dict, result: dict, lang: str, unit: str | None) -> str:
    """Everything the model may mention, including the template as a safe example."""
    return json.dumps({
        "method": METHOD_NAMES[rule]["en"],
        "why_this_method": WHY[rule]["en"],
        "time_unit": unit,
        "input": payload,
        "result": result,
        "reference_explanation": template(rule, result, lang, unit),
    }, ensure_ascii=False)
