"""CareerIQ AI: compare a CV with a job description."""

from pathlib import Path

import pandas as pd
import streamlit as st

from careeriq import render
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
            "Paste the full advert, including its requirements.",
            icon=":material/error:",
        )
        return
    st.session_state["result"] = (result, load_extractor().extract(resume))


def show_result() -> None:
    result, resume_skills = st.session_state["result"]
    jobs = load_jobs()
    st.html(render.score(result))
    if not resume_skills:
        st.warning("No known skills were found in your CV. Check that the right text was read.")
    if result.required_missing or result.optional_missing:
        st.html(render.learning_order(result, skill_demand(jobs), len(jobs)))
    ranked = rank_jobs(resume_skills, jobs)
    if not ranked.empty:
        st.html(render.similar_jobs(ranked, jobs))


st.set_page_config(page_title="CareerIQ AI", page_icon=":material/ink_highlighter:", layout="wide")
st.session_state.setdefault("cv_mode", UPLOAD)

st.html(ROOT / "assets/style.css")
background = st.empty()
st.html(render.hero())
st.button(
    "Try it with an example", key="example", on_click=load_example, icon=":material/play_arrow:"
)

cv_column, job_column = st.columns(2, gap="medium")
upload, pasted = None, ""
with cv_column, st.container(key="cv_panel"):
    st.subheader("Your CV")
    mode = st.segmented_control(
        "How to add your CV",
        [UPLOAD, PASTE],
        key="cv_mode",
        required=True,
        on_change=clear_result,
        label_visibility="collapsed",
    )
    if mode == UPLOAD:
        upload = st.file_uploader("CV as PDF or Word", type=["pdf", "docx"], on_change=clear_result)
    else:
        pasted = st.text_area(
            "CV text", key="cv_text", height=220, max_chars=MAX_TEXT, on_change=clear_result
        )
    st.caption("Your CV is read in memory to make this comparison. This app does not save it.")
with job_column, st.container(key="job_panel"):
    st.subheader("Job description")
    description = st.text_area(
        "Paste the full advert",
        key="job_text",
        height=300,
        max_chars=MAX_TEXT,
        on_change=clear_result,
    )

if st.button("Compare", type="primary", width="stretch"):
    clear_result()
    if upload is None and not pasted.strip():
        st.error("Add your CV first.", icon=":material/error:")
    elif not description.strip():
        st.error("Paste a job description first.", icon=":material/error:")
    else:
        try:
            compare(read_resume(upload.getvalue()) if upload else pasted, description)
        except ResumeError as error:
            st.error(str(error), icon=":material/error:")

resume_skills = st.session_state["result"][1] if "result" in st.session_state else []
background.html(render.backdrop(list(skill_demand(load_jobs()).index[:63]), set(resume_skills)))
if "result" in st.session_state:
    show_result()
