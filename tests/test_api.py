import io
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from careeriq.api import MAX_TEXT, app
from careeriq.resume import MAX_BYTES

EXAMPLES = Path(__file__).parents[1] / "examples"
CV = (EXAMPLES / "cv.txt").read_text(encoding="utf-8")
JOB = (EXAMPLES / "job.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def word_file(text: str) -> bytes:
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_match_gives_the_same_score_as_the_app(client):
    response = client.post("/match", json={"resume": CV, "description": JOB})
    assert response.status_code == 200
    assert response.json()["score"] == 68
    assert "Python" in response.json()["required_matched"]


def test_a_word_file_scores_the_same_as_its_text(client):
    from_text = client.post("/match", json={"resume": CV, "description": JOB}).json()
    response = client.post(
        "/match/file", files={"resume": ("cv.docx", word_file(CV))}, data={"description": JOB}
    )
    assert response.status_code == 200
    assert response.json() == from_text


@pytest.mark.parametrize(
    "body",
    [
        {"resume": CV},
        {"resume": "", "description": JOB},
        {"resume": CV, "description": "x" * (MAX_TEXT + 1)},
        {"resume": CV, "description": "We sell fresh bread."},
    ],
)
def test_bad_requests_are_refused(client, body):
    assert client.post("/match", json=body).status_code == 422


@pytest.mark.parametrize(
    ("data", "message"),
    [(b"just some text", "not a PDF"), (b"%PDF" + b"0" * MAX_BYTES, "over 5 MB")],
)
def test_bad_files_are_refused_with_a_reason(client, data, message):
    response = client.post(
        "/match/file", files={"resume": ("cv.pdf", data)}, data={"description": JOB}
    )
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_demand_is_sorted_and_limited(client):
    counts = [row["jobs"] for row in client.get("/skills/demand?limit=5").json()]
    assert len(counts) == 5
    assert counts == sorted(counts, reverse=True)
    assert client.get("/skills/demand?limit=0").status_code == 422
