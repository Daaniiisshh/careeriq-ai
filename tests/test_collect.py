import pytest
import requests

from careeriq import collect


@pytest.mark.parametrize(
    ("title", "location", "wanted"),
    [
        ("Data Analyst", "Dubai", True),
        ("AI Engineer", "Abu Dhabi, UAE", True),
        ("Data Analyst", "London", False),
        ("Chef", "Dubai", False),
        ("Data Center Technician", "Dubai", False),
        ("Email Marketer", "Dubai", False),
    ],
)
def test_is_wanted(title, location, wanted):
    assert collect.is_wanted(title, location) is wanted


def test_html_to_text():
    html = "<p>Python &amp; SQL</p><ul><li>3+ years</li><li>Spark</li></ul>"
    assert collect.html_to_text(html) == "Python & SQL\n3+ years\nSpark"


def test_greenhouse_jobs_are_read_and_filtered(monkeypatch):
    def job(number, title, city):
        return {
            "id": number, "title": title, "location": {"name": city},
            "absolute_url": f"https://example.com/{number}",
            "first_published": "2026-12-01T09:00:00Z",
            "content": "&lt;p&gt;Python&lt;/p&gt;",
        }

    payload = {"jobs": [job(1, "Data Scientist", "Dubai"), job(2, "Data Scientist", "Cairo")]}
    monkeypatch.setattr(collect, "get_json", lambda url, **params: payload)
    jobs, failures = collect.collect([{"company": "Acme", "source": "greenhouse", "board": "acme"}])
    assert failures == []
    assert jobs["job_id"].tolist() == ["greenhouse-1"]
    assert jobs.loc[0, ["description", "date_posted"]].tolist() == ["Python", "2026-12-01"]


def test_one_failing_board_does_not_stop_the_rest(monkeypatch):
    def fail(url, **params):
        raise requests.HTTPError("404")

    monkeypatch.setattr(collect, "get_json", fail)
    jobs, failures = collect.collect([{"company": "Acme", "source": "lever", "board": "acme"}])
    assert jobs.empty
    assert failures == ["Acme (lever): 404"]
