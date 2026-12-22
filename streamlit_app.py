"""CareerIQ AI: compare a CV with a job description."""

from pathlib import Path

import pandas as pd
import streamlit as st

from careeriq.match import match, rank_jobs, skill_demand
from careeriq.resume import ResumeError, read_resume
from careeriq.skills import SkillExtractor

ROOT = Path(__file__).parent
UPLOAD, PASTE = "Upload a file", "Paste text"
MAX_TEXT = 30_000


@st.cache_resource
def load_extractor() -> SkillExtractor:
    return SkillExtractor.from_csv(ROOT / "data/reference/skills.csv")


@st.cache_data
def load_jobs() -> pd.DataFrame:
    return pd.read_csv(ROOT / "data/processed/jobs.csv")


def clear_result() -> None:
    st.session_state.pop("result", None)


def load_example() -> None:
    clear_result()
    st.session_state["cv_mode"] = PASTE
    st.session_state["cv_text"] = (ROOT / "examples/cv.txt").read_text(encoding="utf-8")
    st.session_state["job_text"] = (ROOT / "examples/job.txt").read_text(encoding="utf-8")


def compare(resume: str, description: str) -> None:
    result = match(resume, description, load_extractor())
    if result is None:
        st.error(
            "No known skills were found in the job description. "
            "Paste the full advert, including its requirements."
        )
        return
    st.session_state["result"] = (result, load_extractor().extract(resume))


def badges(skills: list[str], colour: str) -> str:
    return " ".join(f":{colour}-badge[{skill}]" for skill in skills) or "None"


def show_result() -> None:
    result, resume_skills = st.session_state["result"]
    jobs = load_jobs()
    required = len(result.required_matched) + len(result.required_missing)
    optional = len(result.optional_matched) + len(result.optional_missing)

    st.divider()
    st.subheader("Your result")
    with st.container(border=True):
        st.metric("Skill match", f"{result.score}%")
        st.progress(result.score / 100)
        counts = f"Your CV shows {len(result.required_matched)} of {required} required skills"
        if optional:
            counts += f" and {len(result.optional_matched)} of {optional} nice-to-have skills"
        st.write(f"{counts}.")
        st.caption(
            "This measures how many of the advert's skills appear in your CV. "
            "It is not your chance of being hired."
        )
    if not resume_skills:
        st.warning("No known skills were found in your CV. Check that the right text was read.")

    found, missing = st.columns(2)
    with found:
        st.markdown("**In your CV**")
        st.markdown(badges(result.required_matched + result.optional_matched, "primary"))
    with missing:
        st.markdown("**Missing, required**")
        st.markdown(badges(result.required_missing, "red"))
        if optional:
            st.markdown("**Missing, nice to have**")
            st.markdown(badges(result.optional_missing, "gray"))

    if result.required_missing or result.optional_missing:
        show_learning_order(result.required_missing, result.optional_missing, jobs)
    show_similar_jobs(resume_skills, jobs)


def show_learning_order(required: list[str], optional: list[str], jobs: pd.DataFrame) -> None:
    st.subheader("What to work on first")
    st.write(
        "Required skills come first, then the ones UAE employers ask for most. If you already "
        "have one of these, add it to your CV with an example of how you used it."
    )
    demand = skill_demand(jobs)
    table = pd.DataFrame(
        [(s, "Required", demand.get(s, 0)) for s in required]
        + [(s, "Nice to have", demand.get(s, 0)) for s in optional],
        columns=["Skill", "In this advert", "UAE jobs asking for it"],
    ).sort_values(["In this advert", "UAE jobs asking for it"], ascending=False)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "UAE jobs asking for it": st.column_config.ProgressColumn(
                format=f"%d of {len(jobs)}", min_value=0, max_value=len(jobs)
            )
        },
    )


def show_similar_jobs(resume_skills: list[str], jobs: pd.DataFrame) -> None:
    ranked = rank_jobs(resume_skills, jobs)
    if ranked.empty:
        return
    st.subheader("UAE jobs closest to your CV")
    st.dataframe(
        ranked[["score", "url", "title", "company", "city", "date_posted"]],
        hide_index=True,
        width="stretch",
        column_config={
            "score": st.column_config.NumberColumn("Match", format="%d%%"),
            "title": "Job",
            "company": "Company",
            "city": "City",
            "date_posted": "Posted",
            "url": st.column_config.LinkColumn("Advert", display_text="Open"),
        },
    )
    st.caption(
        f"From {len(jobs)} adverts collected up to {jobs['date_collected'].max()}. "
        "Some may have closed. Required and nice-to-have skills count the same here."
    )


st.set_page_config(page_title="CareerIQ AI", page_icon=":material/target:", layout="centered")
st.session_state.setdefault("cv_mode", UPLOAD)

st.title("CareerIQ AI")
st.write("See which skills in a job advert your CV already shows, and which are missing.")
st.button("Try it with an example", on_click=load_example, icon=":material/play_arrow:")

st.subheader("Your CV")
mode = st.segmented_control(
    "How to add your CV",
    [UPLOAD, PASTE],
    key="cv_mode",
    required=True,
    on_change=clear_result,
    label_visibility="collapsed",
)
upload, pasted = None, ""
if mode == UPLOAD:
    upload = st.file_uploader("CV as PDF or Word", type=["pdf", "docx"], on_change=clear_result)
else:
    pasted = st.text_area(
        "CV text", key="cv_text", height=220, max_chars=MAX_TEXT, on_change=clear_result
    )
st.caption("Your CV is read in memory to make this comparison. This app does not save it.")

st.subheader("Job description")
description = st.text_area(
    "Paste the full advert", key="job_text", height=220, max_chars=MAX_TEXT, on_change=clear_result
)

if st.button("Compare", type="primary", width="stretch"):
    clear_result()
    if upload is None and not pasted.strip():
        st.error("Add your CV first.")
    elif not description.strip():
        st.error("Paste a job description first.")
    else:
        try:
            compare(read_resume(upload.getvalue()) if upload else pasted, description)
        except ResumeError as error:
            st.error(str(error))

if "result" in st.session_state:
    show_result()
