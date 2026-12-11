from assistant.explain import allowed_numbers, numbers_in_text, template, unverified_numbers
from conftest import FIXTURES


def test_reads_dot_and_comma_decimals_but_not_job_names():
    assert numbers_in_text("Ortalama 13,6 gün; J1 ve J2 bitti, toplam 28.") == [13.6, 28.0]
    assert numbers_in_text("Mean flow 13.6 days, worst lateness -2.") == [13.6, -2.0]


def test_numbers_from_the_result_are_allowed():
    f = FIXTURES["single/SPT"]
    allowed = allowed_numbers(f["payload"], f["response"])
    assert unverified_numbers("Ortalama bitiş 13 gün, tüm işler 28 gün sonunda biter.", allowed) == []


def test_a_made_up_number_is_caught():
    f = FIXTURES["single/SPT"]
    allowed = allowed_numbers(f["payload"], f["response"])
    assert unverified_numbers("Average completion time is 12.4 days.", allowed) == [12.4]


def test_template_numbers_always_pass_the_check():
    for key, f in FIXTURES.items():
        rule = f["response"].get("rule") or ("Johnson" if "two" in key else "CDS")
        for lang in ("tr", "en"):
            text = template(rule, f["response"], lang, "gün")
            assert unverified_numbers(text, allowed_numbers(f["payload"], f["response"], text)) == []
            assert numbers_in_text(text)   # it does mention the results


def test_template_shows_the_order_and_turkish_decimals():
    text = template("EDD", FIXTURES["single/EDD"]["response"], "tr", "gün")
    assert "B → A → D → C → E" in text and "13,6 gün" in text
