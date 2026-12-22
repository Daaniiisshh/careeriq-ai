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

# What may stand between two skills in one list. "and" is left out, as it asks for both.
LIST_GAP = re.compile(r"\s*(,|/|,?\s*(and/)?or)\s*", re.IGNORECASE)
OR = re.compile(r"\bor\b", re.IGNORECASE)
OR_MORE = re.compile(r"\s*,?\s*or\b", re.IGNORECASE)
EXAMPLES = re.compile(r"\b(e\.?g\.?|for example)[\s,:]*$", re.IGNORECASE)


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


def drop_covered(
    skills: set[str], has: set[str], description: str, extractor: SkillExtractor
) -> set[str]:
    """Drop skills the CV does not need, because it has another one from the same list.

    "Excel, SQL, Python or R" and "BI tools (e.g. Tableau, Power BI)" each ask for one of the
    skills named. A skill that the advert also asks for elsewhere is kept.
    """
    covered, needed = set(), set()
    for line in description.splitlines():
        for group, is_choice in _skill_lists(line, extractor):
            (covered if is_choice and group & has else needed).update(group)
    return skills - (covered - needed - has)


def _skill_lists(line: str, extractor: SkillExtractor) -> list[tuple[set[str], bool]]:
    """Split a line into runs of listed skills, and say whether each run offers a choice."""
    runs = []
    for mention in extractor.find(line):
        if runs and LIST_GAP.fullmatch(line, runs[-1][-1][1], mention[0]):
            runs[-1].append(mention)
        else:
            runs.append([mention])
    lists = []
    for run in runs:
        start, end = run[0][0], run[-1][1]
        is_choice = (
            any(OR.search(line, a[1], b[0]) for a, b in zip(run, run[1:]))
            or EXAMPLES.search(line[:start]) is not None
            or OR_MORE.match(line, end) is not None
        )
        lists.append(({skill for _, _, skill in run}, is_choice))
    return lists


def match(resume: str, description: str, extractor: SkillExtractor) -> Match | None:
    """Compare the two texts. Returns None when the job description names no known skill."""
    has = set(extractor.extract(resume))
    required, optional = split_job_skills(description, extractor)
    required = drop_covered(required, has, description, extractor)
    optional = drop_covered(optional, has, description, extractor)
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
