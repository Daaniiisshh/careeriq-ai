# CareerIQ AI

UAE job market and resume intelligence. Work in progress: the data layer comes first,
then a CV-to-job match page.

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
python -m careeriq.collect      # adds new ads to data/raw/jobs.csv
python -m careeriq.clean        # writes data/processed/jobs.csv
pytest
```

Ads found by hand can be added as rows in `data/raw/jobs.csv`, using the same columns.
