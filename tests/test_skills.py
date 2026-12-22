from pathlib import Path

import pytest

from careeriq.skills import SkillExtractor

SKILLS = Path(__file__).parents[1] / "data/reference/skills.csv"


@pytest.fixture(scope="module")
def extractor():
    return SkillExtractor.from_csv(SKILLS)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Strong Python and sklearn", ["Python", "scikit-learn"]),
        ("PYTHON, python3, Python.", ["Python"]),
        ("MS SQL is a must", ["SQL Server"]),
        ("Experience in R, C++ and C#", ["C#", "C++", "R"]),
        ("Join our R&D team and go further", []),
        ("Built with JavaScript", ["JavaScript"]),
        ("Power\nBI dashboards", ["Dashboards", "Power BI"]),
        ("CI/CD and A/B testing", ["A/B testing", "CI/CD"]),
        ("", []),
    ],
)
def test_extract(extractor, text, expected):
    assert extractor.extract(text) == expected


def test_same_alias_under_two_skills_is_rejected():
    with pytest.raises(ValueError, match="listed under"):
        SkillExtractor({"Spark": ["PySpark"], "PySpark": []})
