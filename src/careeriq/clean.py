"""Turn raw job ads into the publishable dataset: tidy fields and skills, no ad text.

Usage: python -m careeriq.clean
"""

import re
from pathlib import Path

import pandas as pd

from careeriq.skills import SkillExtractor

RAW = Path("data/raw/jobs.csv")
SKILLS = Path("data/reference/skills.csv")
OUTPUT = Path("data/processed/jobs.csv")

CITIES = ["Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Fujairah", "Al Ain"]

# Checked in order, so "AI Data Analyst" is an analyst rather than an AI engineer.
ROLES = [
    ("Data Scientist", r"data scien"),
    ("Data Analyst", r"data analyst"),
    ("ML / AI Engineer", r"\b(machine learning|ml|mlops|ai|llm|nlp|computer vision|"
                         r"artificial intelligence)\b"),
    ("Data Engineer", r"\b(data|analytics) (platform |warehouse )?(engineer|architect)"),
    ("Data Analyst", r"analyst|analytics|business intelligence|\bbi\b"),
]

SENIORITY = [
    ("Lead+", r"\b(lead|principal|staff|head|director|manager|vp|chief)\b"),
    ("Senior", r"\b(senior|sr)\b"),
    ("Junior", r"\b(junior|jr|intern|internship|graduate|trainee|entry)\b"),
]

YEARS = re.compile(
    r"\b(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?"
    r"(?:years?|yrs?)\b(?=[^.\n]{0,60}\bexperience)",
    re.IGNORECASE,
)

PUBLISHED = [
    "job_id", "title", "role", "company", "city", "source", "url", "date_posted",
    "date_collected", "seniority", "years_experience_min", "salary_min_aed",
    "salary_max_aed", "employment_type", "skills",
]


def standardise_city(location: str) -> str:
    """Name the emirate or city; ads that only say "UAE" become "UAE (unspecified)"."""
    for city in CITIES:
        if re.search(rf"\b{city}\b", location, re.IGNORECASE):
            return city
    return "UAE (unspecified)"


def first_match(rules: list[tuple[str, str]], text: str, default: str) -> str:
    return next((name for name, rule in rules if re.search(rule, text, re.IGNORECASE)), default)


def min_years(description: str) -> int | None:
    """The first years-of-experience figure in the ad, which is normally the main one."""
    match = YEARS.search(description)
    return int(match.group(1)) if match else None


def clean(raw: pd.DataFrame, extractor: SkillExtractor) -> pd.DataFrame:
    jobs = raw.copy()
    for column in ("title", "company", "city", "description"):
        jobs[column] = jobs[column].fillna("").str.strip()
    jobs = jobs[(jobs["title"] != "") & (jobs["description"] != "")]

    jobs["city"] = jobs["city"].map(standardise_city)
    # The same ad is often posted twice under different ids, sometimes with a note added at
    # the end, so only the opening of the text is compared.
    same_ad = jobs[["title", "company", "city"]].assign(opening=jobs["description"].str[:1000])
    same_ad = same_ad.apply(lambda column: column.str.lower())
    jobs = jobs[~same_ad.duplicated()].copy()

    jobs["role"] = [first_match(ROLES, title, "Other data role") for title in jobs["title"]]
    from_title = pd.Series(
        [first_match(SENIORITY, title, "Not stated") for title in jobs["title"]], index=jobs.index
    )
    jobs["seniority"] = jobs["seniority"].astype("string").fillna(from_title)
    from_text = pd.Series(
        [min_years(text) for text in jobs["description"]], index=jobs.index, dtype="Float64"
    )
    stated = pd.to_numeric(jobs["years_experience_min"]).astype("Float64")
    jobs["years_experience_min"] = stated.fillna(from_text).astype("Int64")
    jobs["skills"] = ["|".join(extractor.extract(text)) for text in jobs["description"]]
    return jobs[PUBLISHED].sort_values(["company", "title", "job_id"]).reset_index(drop=True)


def main() -> None:
    raw = pd.read_csv(RAW, dtype=str)
    jobs = clean(raw, SkillExtractor.from_csv(SKILLS))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    jobs.to_csv(OUTPUT, index=False)
    print(f"{len(raw)} raw ads -> {len(jobs)} clean jobs in {OUTPUT}")


if __name__ == "__main__":
    main()
