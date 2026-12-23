"""Measure how well the skill finder reads adverts, against marks made by a person.

    python -m careeriq.accuracy page               # writes the marking page
    python -m careeriq.accuracy score marks.json   # compares the marks with the skill finder
"""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from careeriq.clean import RAW, SKILLS
from careeriq.skills import SkillExtractor

ROOT = Path(__file__).parents[2]
TEMPLATE = ROOT / "assets/marking.html"
# The page holds full adverts, so it is written to the folder that git ignores.
PAGE = ROOT / "data/raw/mark_the_skills.html"
JOBS = ROOT / "data/processed/jobs.csv"
SAMPLE_SIZE = 30
SEED = 7


@dataclass
class Accuracy:
    adverts: int = 0
    correct: int = 0
    wrong: Counter = field(default_factory=Counter)
    missed: Counter = field(default_factory=Counter)

    @property
    def precision(self) -> float:
        """Of the skills the finder reported, the share the person also marked."""
        return _share(self.correct, self.wrong.total())

    @property
    def recall(self) -> float:
        """Of the skills in the adverts, the share the finder reported."""
        return _share(self.correct, self.missed.total())


def _share(correct: int, errors: int) -> float:
    return correct / (correct + errors) if correct + errors else 0.0


def sample_adverts(raw: pd.DataFrame, job_ids: pd.Series) -> list[dict[str, str]]:
    """Pick adverts at random, in random order, so a half-finished set is still a fair sample."""
    jobs = raw[raw["job_id"].isin(job_ids)].sort_values("job_id")
    jobs = jobs.sample(min(SAMPLE_SIZE, len(jobs)), random_state=SEED)
    return [
        {"id": job.job_id, "title": f"{job.title}, {job.company}", "text": job.description.strip()}
        for job in jobs.itertuples()
    ]


def build_page(adverts: list[dict[str, str]], template: str) -> str:
    # Advert text must not be able to close the script tag it is stored in.
    data = json.dumps(adverts, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace("__ADS__", data)


def phrase_spans(text: str, phrase: str) -> list[tuple[int, int]]:
    """Find a marked phrase wherever it stands as whole words in the advert."""
    start = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    end = r"(?!\w)" if re.search(r"\w$", phrase) else ""
    flags = 0 if len(phrase) <= 2 else re.IGNORECASE
    return [m.span() for m in re.finditer(start + re.escape(phrase) + end, text, flags)]


def measure(
    marks: dict[str, list[str]], texts: dict[str, str], extractor: SkillExtractor
) -> Accuracy:
    """Compare marks and finder advert by advert. A skill counts once per advert."""
    result = Accuracy(adverts=len(marks))
    for job_id, phrases in marks.items():
        text = texts[job_id]
        marked = {phrase: phrase_spans(text, phrase) for phrase in phrases}
        found: dict[str, list[tuple[int, int]]] = {}
        for start, end, skill in extractor.find(text):
            found.setdefault(skill, []).append((start, end))
        marked_spans = [span for spans in marked.values() for span in spans]
        found_spans = [span for spans in found.values() for span in spans]
        for skill, spans in found.items():
            if _overlap(spans, marked_spans):
                result.correct += 1
            else:
                result.wrong[skill] += 1
        result.missed.update(
            phrase.lower() for phrase, spans in marked.items() if not _overlap(spans, found_spans)
        )
    return result


def _overlap(first: list[tuple[int, int]], second: list[tuple[int, int]]) -> bool:
    return any(a < d and c < b for a, b in first for c, d in second)


def report(result: Accuracy) -> str:
    lines = [
        f"Adverts marked by hand: {result.adverts}",
        f"Precision: {result.precision:.0%} ({result.correct} of "
        f"{result.correct + result.wrong.total()} reported skills were right)",
        f"Recall: {result.recall:.0%} ({result.correct} of "
        f"{result.correct + result.missed.total()} skills in the adverts were found)",
    ]
    for name, counts in (("Wrongly reported", result.wrong), ("Missed", result.missed)):
        worst = ", ".join(f"{skill} ({n})" for skill, n in counts.most_common(15))
        lines.append(f"{name}: {worst or 'none'}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("page", help="write the marking page")
    score = commands.add_parser("score", help="score the skill finder against saved marks")
    score.add_argument("marks", type=Path)
    args = parser.parse_args()

    raw = pd.read_csv(RAW, dtype=str)
    if args.command == "page":
        adverts = sample_adverts(raw, pd.read_csv(JOBS)["job_id"])
        PAGE.write_text(build_page(adverts, TEMPLATE.read_text(encoding="utf-8")), encoding="utf-8")
        print(f"{len(adverts)} adverts -> {PAGE}")
    else:
        marks = json.loads(args.marks.read_text(encoding="utf-8"))
        texts = dict(zip(raw["job_id"], raw["description"].str.strip()))
        print(report(measure(marks, texts, SkillExtractor.from_csv(SKILLS))))


if __name__ == "__main__":
    main()
