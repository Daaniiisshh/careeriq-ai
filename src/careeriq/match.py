"""Score a CV against a job description, and rank collected jobs for a CV."""

import re
from dataclasses import dataclass

import pandas as pd

from careeriq.skills import SkillExtractor

# A nice-to-have skill counts half as much as a required one.
OPTIONAL_WEIGHT = 0.5
MAX_HEADING_LENGTH = 60
MIN_JOB_SKILLS = 5

OPTIONAL = re.compile(
    r"\b(nice[- ]to[- ]haves?|preferred|preferably|desirable|bonus points?|bonus qualifications|"
    r"good to have|(is|are|be) (a|an) (big |strong |added |definite )?(plus|bonus|advantage))\b",
    re.IGNORECASE,
)
HEADING = re.compile(
    r"\b(requirements?|required|qualifications|responsibilities|must[- ]haves?|benefits|"
    r"what (we|you)|who (we|you)|about|experience|skills|the role|why join)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Match:
    score: int
    required_matched: list[str]
    required_missing: list[str]
    optional_matched: list[str]
    optional_missing: list[str]


def split_job_skills(description: str, extractor: SkillExtractor) -> tuple[set[str], set[str]]:
    """Return (required, nice-to-have) skills. A skill named in both places is required."""
    required, optional = [], []
    in_optional_section = False
    for line in description.splitlines():
        text = line.strip()
        # Bullets and full sentences are content, even when they contain a heading word.
        is_heading = (
            0 < len(text) <= MAX_HEADING_LENGTH
            and text[0] not in "-•*·"
            and not text.endswith((".", ",", ";"))
        )
        if is_heading and OPTIONAL.search(text):
            in_optional_section = True
        elif is_heading and HEADING.search(text):
            in_optional_section = False
        (optional if in_optional_section or OPTIONAL.search(text) else required).append(text)
    required_skills = set(extractor.extract("\n".join(required)))
    return required_skills, set(extractor.extract("\n".join(optional))) - required_skills


def drop_covered(skills: set[str], has: set[str], description: str) -> set[str]:
    """Drop "Power BI" when the advert says "Power BI or Tableau" and the CV has Tableau."""
    text = " ".join(description.lower().split())
    kept = set()
    for skill in skills:
        covered = False
        for other in has - {skill}:
            for pair in (f"{skill} or {other}", f"{other} or {skill}"):
                if re.search(rf"(?<!\w){re.escape(pair.lower())}(?!\w)", text):
                    covered = True
        if skill in has or not covered:
            kept.add(skill)
    return kept


def match(resume: str, description: str, extractor: SkillExtractor) -> Match | None:
    """Compare the two texts. Returns None when the job description names no known skill."""
    has = set(extractor.extract(resume))
    required, optional = split_job_skills(description, extractor)
    required = drop_covered(required, has, description)
    optional = drop_covered(optional, has, description)
    if not required and not optional:
        return None
    total = len(required) + OPTIONAL_WEIGHT * len(optional)
    earned = len(required & has) + OPTIONAL_WEIGHT * len(optional & has)
    return Match(
        score=round(100 * earned / total),
        required_matched=sorted(required & has),
        required_missing=sorted(required - has),
        optional_matched=sorted(optional & has),
        optional_missing=sorted(optional - has),
    )


def skill_demand(jobs: pd.DataFrame) -> pd.Series:
    """Count the collected jobs that mention each skill."""
    return jobs["skills"].dropna().str.split("|").explode().value_counts()


def rank_jobs(resume_skills: list[str], jobs: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    """Return the collected jobs whose skills the CV covers best."""
    has = set(resume_skills)
    ranked = jobs.dropna(subset=["skills"]).copy()
    wanted = ranked["skills"].str.split("|").map(set)
    ranked["matched"] = wanted.map(lambda skills: len(skills & has))
    ranked["wanted"] = wanted.map(len)
    ranked["score"] = (100 * ranked["matched"] / ranked["wanted"]).round().astype(int)
    # An ad that names two skills would otherwise reach 100% too easily.
    ranked = ranked[(ranked["wanted"] >= MIN_JOB_SKILLS) & (ranked["matched"] > 0)]
    return ranked.sort_values(["score", "matched"], ascending=False).head(limit)
