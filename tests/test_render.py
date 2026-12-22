import pandas as pd

from careeriq import render


def ranked_jobs(**changes):
    job = {
        "title": "Analyst", "company": "Acme", "city": "Dubai", "score": 50,
        "date_posted": "2026-12-01", "date_collected": "2026-12-22", "url": "https://example.com",
    }
    return pd.DataFrame([job | changes])


def test_advert_text_is_escaped():
    jobs = ranked_jobs(title="<script>alert(1)</script>")
    html = render.similar_jobs(jobs, jobs)
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_only_https_links_are_shown():
    jobs = ranked_jobs(url="javascript:alert(1)")
    assert "javascript:" not in render.similar_jobs(jobs, jobs)


def test_backdrop_highlights_only_the_skills_in_the_cv():
    html = render.backdrop(["Python", "C#"], {"Python"})
    assert '<span class="has">Python</span>' in html
    assert '<span class="">C#</span>' in html
