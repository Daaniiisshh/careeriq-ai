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
- "Power BI or Tableau" is met by either skill, but only when the two names, as written in
  `skills.csv`, stand on each side of "or". Longer lists and other spellings are not covered.
- A skill counts wherever it is named, whatever the level or years of experience.
- The list of closest jobs compares skills only and ignores seniority.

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
pytest
```

Ads found by hand can be added as rows in `data/raw/jobs.csv`, using the same columns.
