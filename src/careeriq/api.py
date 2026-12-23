"""CareerIQ as a web API, so other programs can use the same matching as the app.

    uvicorn careeriq.api:app --reload   # then open http://127.0.0.1:8000/docs
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from careeriq.match import Match, match, skill_demand
from careeriq.resume import MAX_BYTES, ResumeError, read_resume
from careeriq.skills import SkillExtractor

DATA = Path(__file__).parents[2] / "data"
MAX_TEXT = 30_000

app = FastAPI(title="CareerIQ AI", version="0.1.0")


class MatchRequest(BaseModel):
    resume: str = Field(min_length=1, max_length=MAX_TEXT)
    description: str = Field(min_length=1, max_length=MAX_TEXT)


class SkillCount(BaseModel):
    skill: str
    jobs: int


@lru_cache
def get_extractor() -> SkillExtractor:
    return SkillExtractor.from_csv(DATA / "reference/skills.csv")


@lru_cache
def get_demand() -> list[SkillCount]:
    jobs = pd.read_csv(DATA / "processed/jobs.csv")
    return [SkillCount(skill=skill, jobs=n) for skill, n in skill_demand(jobs).items()]


Extractor = Annotated[SkillExtractor, Depends(get_extractor)]


@app.get("/health")
def health() -> dict[str, str]:
    """Say that the service is running."""
    return {"status": "ok"}


@app.post("/match")
def match_text(body: MatchRequest, extractor: Extractor) -> Match:
    """Compare a CV with a job description, both sent as text."""
    return _compare(body.resume, body.description, extractor)


@app.post("/match/file")
def match_file(
    resume: UploadFile,
    description: Annotated[str, Form(min_length=1, max_length=MAX_TEXT)],
    extractor: Extractor,
) -> Match:
    """Compare a CV sent as a PDF or Word file with a job description."""
    try:
        # One byte over the limit is enough for read_resume to refuse the file.
        text = read_resume(resume.file.read(MAX_BYTES + 1))
    except ResumeError as error:
        raise HTTPException(422, str(error)) from error
    return _compare(text, description, extractor)


@app.get("/skills/demand")
def demand(limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[SkillCount]:
    """List the skills that the most collected UAE adverts mention."""
    return get_demand()[:limit]


def _compare(resume: str, description: str, extractor: SkillExtractor) -> Match:
    result = match(resume, description, extractor)
    if result is None:
        raise HTTPException(422, "No known skills were found in the job description.")
    return result
