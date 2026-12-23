import json
from collections import Counter

import pandas as pd
import pytest

from careeriq.accuracy import build_page, measure, phrase_spans, report, sample_adverts
from careeriq.skills import SkillExtractor

EXTRACTOR = SkillExtractor({"Python": [], "SQL": [], "Machine learning": ["ML"], "R": []})


def test_measure_counts_right_wrong_and_missed_skills():
    texts = {"a": "A machine learning company.\nYou need Python, SQL and Snowflake. SQL daily."}
    result = measure({"a": ["Python", "SQL", "Snowflake"]}, texts, EXTRACTOR)
    assert result.correct == 2
    assert result.wrong == Counter({"Machine learning": 1})
    assert result.missed == Counter({"snowflake": 1})
    assert result.precision == pytest.approx(2 / 3)
    assert result.recall == pytest.approx(2 / 3)


def test_a_longer_or_shorter_mark_still_matches():
    result = measure({"a": ["Python programming"]}, {"a": "Python programming"}, EXTRACTOR)
    assert (result.correct, result.wrong.total(), result.missed.total()) == (1, 0, 0)


def test_measure_with_no_marks_and_no_skills():
    result = measure({"a": []}, {"a": "Nothing here"}, EXTRACTOR)
    assert (result.precision, result.recall) == (0, 0)
    assert "Missed: none" in report(result)


@pytest.mark.parametrize(
    ("text", "phrase", "count"),
    [("R and r and R&D", "R", 2), ("NoSQL, SQL, sql", "SQL", 2), ("C++ and C", "C++", 1)],
)
def test_phrase_spans(text, phrase, count):
    assert len(phrase_spans(text, phrase)) == count


def test_sample_is_repeatable_and_only_uses_clean_jobs():
    raw = pd.DataFrame(
        {
            "job_id": [f"j{i}" for i in range(50)],
            "title": "Analyst",
            "company": "Acme",
            "description": " text ",
        }
    )
    chosen = raw["job_id"][:40]
    first = sample_adverts(raw, chosen)
    assert first == sample_adverts(raw.sample(frac=1, random_state=1), chosen)
    assert len({advert["id"] for advert in first}) == 30
    assert {advert["id"] for advert in first} <= set(chosen)


def test_advert_text_cannot_break_out_of_the_page():
    adverts = [{"id": "a", "title": "T", "text": "</script><script>alert(1)</script>"}]
    page = build_page(adverts, "<script>__ADS__</script>")
    data = page.removeprefix("<script>").removesuffix("</script>")
    assert "<" not in data
    assert json.loads(data) == adverts
