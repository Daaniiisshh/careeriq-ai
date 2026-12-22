from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def app():
    path = Path(__file__).parents[1] / "streamlit_app.py"
    return AppTest.from_file(str(path), default_timeout=30).run()


def click(app, label):
    next(button for button in app.button if button.label == label).click()
    return app.run()


def page_html(app):
    return "".join(element.proto.body for element in app.get("html"))


def test_example_gives_a_score(app):
    click(click(app, "Try it with an example"), "Compare")
    assert not app.exception and not app.error
    assert 'aria-label="68%"' in page_html(app)  # (9 + 0.5) of (12 + 2) points


def test_compare_without_a_cv_asks_for_one(app):
    click(app, "Compare")
    assert app.error[0].value == "Add your CV first."


def test_old_result_disappears_when_the_advert_changes(app):
    click(click(app, "Try it with an example"), "Compare")
    app.text_area(key="job_text").set_value("Python").run()
    assert "Skill match" not in page_html(app)


def test_advert_without_skills_is_explained(app):
    click(app, "Try it with an example")
    app.text_area(key="job_text").set_value("We need a friendly chef.").run()
    click(app, "Compare")
    assert "No known skills" in app.error[0].value
