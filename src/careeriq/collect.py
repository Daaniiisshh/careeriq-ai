"""Collect UAE data and AI job ads from employers' public job-board feeds.

Usage: python -m careeriq.collect
"""

import csv
import re
import sys
import time
from datetime import date, datetime, timezone
from html import unescape
from pathlib import Path

import pandas as pd
import requests

BOARDS = Path("data/reference/boards.csv")
OUTPUT = Path("data/raw/jobs.csv")
TIMEOUT = 30
# Seconds to wait before each retry when a site asks us to slow down.
RETRY_WAITS = [10, 20, 40]

COLUMNS = [
    "job_id", "title", "company", "city", "source", "url", "date_posted",
    "date_collected", "seniority", "years_experience_min", "salary_min_aed",
    "salary_max_aed", "employment_type", "description",
]

UAE = re.compile(
    r"\b(dubai|abu dhabi|sharjah|ajman|ras al khaimah|fujairah|al ain|"
    r"united arab emirates|uae|u\.a\.e)\b",
    re.IGNORECASE,
)
ROLE = re.compile(
    r"\b(data|machine learning|ml|mlops|ai|artificial intelligence|analytics|"
    r"business intelligence|bi|nlp|computer vision|llm)\b",
    re.IGNORECASE,
)
NOT_ROLE = re.compile(r"\bdata (cent(er|re)s?|entry)\b", re.IGNORECASE)


def html_to_text(html: str) -> str:
    text = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html)
    text = unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def is_wanted(title: str, location: str) -> bool:
    # Brackets hold side details: "Backend Engineer (C#, AI Automation)" is not an AI role.
    title = re.sub(r"\([^)]*\)", " ", title)
    return bool(UAE.search(location) and ROLE.search(title) and not NOT_ROLE.search(title))


def get_json(url: str, **params):
    for wait in [*RETRY_WAITS, None]:
        response = requests.get(url, params=params, timeout=TIMEOUT)
        if response.status_code != 429 or wait is None:
            break
        asked = response.headers.get("Retry-After", "")
        time.sleep(min(int(asked), 60) if asked.isdigit() else wait)
    response.raise_for_status()
    return response.json()


def greenhouse(board: str):
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", content="true")
    for job in data["jobs"]:
        yield {
            "job_id": f"greenhouse-{job['id']}",
            "title": job["title"],
            "location": (job.get("location") or {}).get("name") or "",
            "url": job["absolute_url"],
            "date_posted": (job.get("first_published") or "")[:10],
            # Greenhouse escapes the HTML of the description.
            "description": html_to_text(unescape(job.get("content") or "")),
        }


def lever(board: str):
    for job in get_json(f"https://api.lever.co/v0/postings/{board}", mode="json"):
        sections = [job.get("descriptionPlain") or ""]
        sections += [f"{s['text']}\n{html_to_text(s['content'])}" for s in job.get("lists", [])]
        sections.append(job.get("additionalPlain") or "")
        categories = job.get("categories") or {}
        posted = datetime.fromtimestamp(job["createdAt"] / 1000, timezone.utc)
        yield {
            "job_id": f"lever-{job['id']}",
            "title": job["text"],
            "location": "; ".join(
                categories.get("allLocations") or [categories.get("location") or ""]
            ),
            "url": job["hostedUrl"],
            "date_posted": posted.date().isoformat(),
            "employment_type": categories.get("commitment") or "",
            "description": "\n".join(s for s in sections if s).strip(),
        }


def ashby(board: str):
    for job in get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")["jobs"]:
        others = [place["location"] for place in job.get("secondaryLocations") or []]
        yield {
            "job_id": f"ashby-{job['id']}",
            "title": job["title"],
            "location": "; ".join([job.get("location") or "", *others]),
            "url": job["jobUrl"],
            "date_posted": (job.get("publishedAt") or "")[:10],
            "employment_type": job.get("employmentType") or "",
            "description": job.get("descriptionPlain") or "",
        }


def smartrecruiters(board: str):
    base = f"https://api.smartrecruiters.com/v1/companies/{board}/postings"
    offset = 0
    while True:
        page = get_json(base, country="ae", limit=100, offset=offset)
        for job in page["content"]:
            location = f"{job['location'].get('city') or ''}, United Arab Emirates"
            if not is_wanted(job["name"], location):
                continue
            detail = get_json(f"{base}/{job['id']}")
            sections = detail["jobAd"]["sections"]
            yield {
                "job_id": f"smartrecruiters-{job['id']}",
                "title": job["name"],
                "location": location,
                "url": detail.get("postingUrl") or "",
                "date_posted": (job.get("releasedDate") or "")[:10],
                "employment_type": (job.get("typeOfEmployment") or {}).get("label") or "",
                "description": "\n".join(
                    html_to_text(sections[name].get("text") or "")
                    for name in ("jobDescription", "qualifications", "additionalInformation")
                    if name in sections
                ).strip(),
            }
        offset += 100
        if offset >= page["totalFound"]:
            return


def workable(board: str):
    url = f"https://apply.workable.com/api/v1/widget/accounts/{board}"
    for job in get_json(url, details="true")["jobs"]:
        yield {
            "job_id": f"workable-{job['shortcode']}",
            "title": job["title"],
            "location": f"{job.get('city') or ''}, {job.get('country') or ''}",
            "url": job["url"],
            "date_posted": job.get("published_on") or "",
            "employment_type": job.get("employment_type") or "",
            "description": html_to_text(job.get("description") or ""),
        }


SOURCES = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workable": workable,
}


def collect(boards: list[dict]) -> tuple[pd.DataFrame, list[str]]:
    """Read every board. Returns the wanted jobs and one message per board that failed."""
    rows, failures = [], []
    for board in boards:
        try:
            jobs = list(SOURCES[board["source"]](board["board"]))
        except requests.RequestException as error:
            failures.append(f"{board['company']} ({board['source']}): {error}")
            continue
        for job in jobs:
            location = job.pop("location")
            if is_wanted(job["title"], location):
                rows.append(
                    job
                    | {
                        "company": board["company"],
                        "source": board["source"],
                        "city": location,
                        "date_collected": date.today().isoformat(),
                    }
                )
    return pd.DataFrame(rows, columns=COLUMNS), failures


def main() -> int:
    with open(BOARDS, newline="", encoding="utf-8") as file:
        boards = list(csv.DictReader(file))
    jobs, failures = collect(boards)
    for failure in failures:
        print(f"Could not read {failure}", file=sys.stderr)
    if jobs.empty:
        print("No jobs collected; the existing file was left as it is.", file=sys.stderr)
        return 1
    if OUTPUT.exists():
        # Keep ads that have since closed, so the dataset grows with every run.
        earlier = pd.read_csv(OUTPUT, dtype=str)
        jobs = pd.concat([earlier, jobs.astype("string")]).drop_duplicates("job_id", keep="first")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    jobs.to_csv(OUTPUT, index=False)
    print(f"{len(jobs)} jobs in {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
