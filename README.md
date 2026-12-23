# CareerIQ AI

Compare a CV with a job description: see the match, the missing skills, which of them UAE
employers ask for most, and the collected UAE jobs closest to the CV.

## How the match works

1. `resume.py` reads the text of a PDF or Word CV in memory. Nothing is saved.
2. `skills.py` finds known skills and their other spellings in both texts.
3. `match.py` separates the advert's required skills from its nice-to-have ones, using its
   headings and phrases such as "is a plus".
4. The score is the share of the advert's skills found in the CV. A nice-to-have skill counts
   half. It is a measure of overlap, not a chance of being hired.

Known limits:

- Skills outside `skills.csv` are not seen.
- One skill from a list such as "Excel, SQL or Python" or "(e.g. Tableau, Power BI)" is enough.
  If the CV has none of them, each one still counts as missing.
- A skill counts wherever it is named, whatever the level or years of experience.
- The list of closest jobs compares skills only and ignores seniority.

## Use it as an API

`api.py` offers the same matching to other programs.

| Request | What it returns |
|---|---|
| `POST /match` | The match for a CV and a job description, both sent as text |
| `POST /match/file` | The same, for a CV sent as a PDF or Word file |
| `GET /skills/demand` | The skills that the most collected adverts mention |
| `GET /health` | Whether the service is running |

It has no login and no rate limit yet, so it should not be put on the internet as it is.

## How accurate it is

Not measured yet. `accuracy.py` picks 30 random adverts and writes a page where a person marks
the skills by hand, without seeing the program's answers. It then reports:

- Precision: of the skills the program reported, how many the person also marked.
- Recall: of the skills the person marked, how many the program found.

The skills list was improved using adverts from this same dataset, so the first score
will be higher than it would be on new adverts.

## Data

| File | What it is |
|---|---|
| `data/reference/boards.csv` | Employers whose public job boards are read |
| `data/reference/skills.csv` | Hand-written list of data and AI skills, with other spellings |
| `data/raw/jobs.csv` | Collected ads with full text. Not committed, because the text belongs to the employers |
| `data/processed/jobs.csv` | Cleaned jobs with extracted skills and no ad text |

Jobs come from the public feeds of Greenhouse, Lever, Ashby, SmartRecruiters and Workable.
Nothing is scraped from LinkedIn, Bayt or other job sites. The dataset therefore leans
towards employers that use those five systems and is not a full picture of the UAE market.

## Run it

```
python -m venv .venv
.venv\Scripts\activate          # macOS or Linux: source .venv/bin/activate
pip install -e ".[dev]"
streamlit run streamlit_app.py  # opens the app
python -m careeriq.collect      # adds new ads to data/raw/jobs.csv
python -m careeriq.clean        # writes data/processed/jobs.csv
uvicorn careeriq.api:app --reload      # API, with a test page at http://127.0.0.1:8000/docs
python -m careeriq.accuracy page       # writes data/raw/mark_the_skills.html
python -m careeriq.accuracy score my_marks.json
pytest
```

Ads found by hand can be added as rows in `data/raw/jobs.csv`, using the same columns.
