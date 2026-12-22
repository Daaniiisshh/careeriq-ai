import pandas as pd
import pytest

from careeriq.match import match, rank_jobs, skill_demand, split_job_skills
from careeriq.skills import SkillExtractor


@pytest.fixture
def extractor():
    names = ["Python", "SQL", "Docker", "Spark", "Azure"]
    return SkillExtractor({name: [] for name in names})


def test_required_skills_count_double(extractor):
    result = match("Python, Docker", "Python and SQL\nNice to have\nDocker", extractor)
    assert result.score == 60  # (1 + 0.5) / (2 + 0.5)
    assert (result.required_matched, result.required_missing) == (["Python"], ["SQL"])
    assert (result.optional_matched, result.optional_missing) == (["Docker"], [])


@pytest.mark.parametrize(
    ("description", "optional"),
    [
        ("Requirements\nPython\nPreferred qualifications\n- Docker\n- Spark", {"Docker", "Spark"}),
        ("Python\nExperience with Docker is a plus.", {"Docker"}),
        ("Nice to have\nDocker\nResponsibilities\nPython", {"Docker"}),
        ("Nice to have\n- Docker experience\n- Spark skills\nBenefits\nPython", {"Docker", "Spark"}),
        ("Python\nPerformance bonus\nDocker", set()),
        ("Docker\nNice to have\nDocker", set()),
    ],
)
def test_nice_to_have_skills_are_recognised(extractor, description, optional):
    assert split_job_skills(description, extractor)[1] == optional


def test_job_without_known_skills_has_no_score(extractor):
    assert match("Python", "We need a friendly chef.", extractor) is None


def test_cv_without_known_skills_scores_zero(extractor):
    assert match("I like cooking", "Python", extractor).score == 0


@pytest.fixture
def jobs():
    return pd.DataFrame(
        {
            "title": ["short", "half", "full", "none", "empty"],
            "skills": ["A", "A|B|C|D|E|F", "A|B|C|G|H", "V|W|X|Y|Z", None],
        }
    )


def test_rank_jobs(jobs):
    ranked = rank_jobs(["A", "B", "C"], jobs)
    assert ranked["title"].tolist() == ["full", "half"]
    assert ranked["score"].tolist() == [60, 50]


def test_skill_demand(jobs):
    assert skill_demand(jobs)["A"] == 3


def test_one_of_two_alternatives_is_enough(extractor):
    assert match("SQL", "Python or SQL", extractor).score == 100


def test_both_alternatives_are_missing_when_the_cv_has_neither(extractor):
    assert match("Docker", "Python or SQL", extractor).required_missing == ["Python", "SQL"]


@pytest.mark.parametrize(
    ("description", "missing"),
    [
        ("Python, SQL or Spark", []),
        ("Tools (e.g., SQL, Python, Spark, or BI tools)", []),
        ("Cloud tools (e.g. Azure, Docker)", ["Azure", "Docker"]),
        ("Python, SQL and Spark", ["SQL", "Spark"]),
        ("Python or SQL\nWrite SQL every day", ["SQL"]),
        ("Python and SQL or Spark", ["SQL", "Spark"]),
    ],
)
def test_lists_that_offer_a_choice(extractor, description, missing):
    assert match("Python", description, extractor).required_missing == missing
