"""Find known skills in free text using the skills list and its aliases."""

import csv
import re
from pathlib import Path


class SkillExtractor:
    def __init__(self, skills: dict[str, list[str]]):
        """`skills` maps each skill's name to its other spellings."""
        self._names: dict[str, str] = {}
        self._cased: dict[str, str] = {}
        for skill, aliases in skills.items():
            for term in [skill, *aliases]:
                # Short names such as "R" and "Go" are only safe to match with exact case.
                target, key = (
                    (self._cased, term) if len(term) <= 2 else (self._names, term.lower())
                )
                if target.setdefault(key, skill) != skill:
                    raise ValueError(f"{term!r} is listed under {target[key]!r} and {skill!r}")
        self._names_pattern = _compile(self._names, re.IGNORECASE)
        self._cased_pattern = _compile(self._cased)

    @classmethod
    def from_csv(cls, path: Path) -> "SkillExtractor":
        with open(path, newline="", encoding="utf-8") as file:
            return cls(
                {
                    row["skill"]: [a for a in row["aliases"].split("|") if a]
                    for row in csv.DictReader(file)
                }
            )

    def find(self, text: str) -> list[tuple[int, int, str]]:
        """Return (start, end, skill) for each mention in `text`, in order."""
        found = [(*m.span(), self._names[m.group().lower()])
                 for m in self._names_pattern.finditer(text)]
        found += [(*m.span(), self._cased[m.group()]) for m in self._cased_pattern.finditer(text)]
        return sorted(found)

    def extract(self, text: str) -> list[str]:
        """Return the skills mentioned in `text`, sorted, each once."""
        return sorted({skill for _, _, skill in self.find(re.sub(r"\s+", " ", text))})


def _compile(terms: dict[str, str], flags: int = 0) -> re.Pattern:
    if not terms:
        return re.compile(r"(?!)")
    # Longest first, so "SQL Server" is not read as "SQL".
    options = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    # The guards stop "R" matching inside "R&D" or "C" inside "C++".
    return re.compile(rf"(?<![\w&+#])(?:{options})(?![\w&+#])", flags)
