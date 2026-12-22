import pandas as pd
import pytest

from careeriq.clean import PUBLISHED, ROLES, clean, first_match, min_years, standardise_city
from careeriq.collect import COLUMNS
from careeriq.skills import SkillExtractor


def raw_jobs(*jobs):
    base = {
        "title": "Data Scientist",
        "company": "Acme",
        "city": "Dubai",
        "description": "Python. 3+ years of experience.",
    }
    rows = [base | {"job_id": str(i)} | job for i, job in enumerate(jobs)]
    return pd.DataFrame(rows, columns=COLUMNS)


@pytest.fixture
def extractor():
    return SkillExtractor({"Python": [], "SQL": []})


@pytest.mark.parametrize(
    ("location", "city"),
    [
        ("DUBAI, United Arab Emirates", "Dubai"),
        ("Abu Dhabi", "Abu Dhabi"),
        ("London; Sharjah", "Sharjah"),
        ("UAE", "UAE (unspecified)"),
    ],
)
def test_standardise_city(location, city):
    assert standardise_city(location) == city


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("5+ years of experience", 5),
        ("3-5 years' experience", 3),
        ("2 to 4 yrs of hands-on experience", 2),
        ("We have been in business for 20 years.", None),
        ("No figure given", None),
    ],
)
def test_min_years(text, years):
    assert min_years(text) == years


@pytest.mark.parametrize(
    ("title", "role"),
    [
        ("Senior Data Scientist", "Data Scientist"),
        ("Machine Learning Engineer", "ML / AI Engineer"),
        ("Data Platform Engineer", "Data Engineer"),
        ("BI Developer", "Data Analyst"),
        ("AI Data Analyst", "Data Analyst"),
        ("Data Governance Officer", "Other data role"),
    ],
)
def test_role(title, role):
    assert first_match(ROLES, title, "Other data role") == role


def test_repeated_ads_and_empty_ads_are_dropped(extractor):
    jobs = clean(raw_jobs({}, {"title": "DATA SCIENTIST"}, {"description": " "}), extractor)
    assert len(jobs) == 1


def test_repost_with_a_note_at_the_end_is_dropped(extractor):
    text = "Python and SQL. " * 80
    raw = raw_jobs({"description": text}, {"description": text + "Advertised globally."})
    assert len(clean(raw, extractor)) == 1


def test_same_title_with_different_text_is_kept(extractor):
    assert len(clean(raw_jobs({}, {"description": "SQL"}), extractor)) == 2


def test_fields_are_filled_from_the_ad(extractor):
    job = clean(raw_jobs({"title": "Senior Data Scientist"}), extractor).iloc[0]
    assert (job["seniority"], job["years_experience_min"], job["skills"]) == ("Senior", 3, "Python")


def test_entered_values_win_over_the_ad(extractor):
    raw = raw_jobs({"seniority": "Mid", "years_experience_min": "7"})
    job = clean(raw, extractor).iloc[0]
    assert (job["seniority"], job["years_experience_min"]) == ("Mid", 7)


def test_ad_text_is_never_published(extractor):
    assert "description" not in PUBLISHED
    assert list(clean(raw_jobs({}), extractor).columns) == PUBLISHED
