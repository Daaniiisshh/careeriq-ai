"""Build the HTML for the parts of the page that Streamlit has no component for.

Advert titles and links come from employers' feeds, so everything is escaped here.
"""

from html import escape

import pandas as pd

from careeriq.match import Match

BACKDROP_ROWS = 7


def backdrop(skills: list[str], has: set[str]) -> str:
    """Rows of drifting skill names. The ones in the visitor's CV are highlighted."""
    rows = []
    for start in range(BACKDROP_ROWS):
        words = "".join(
            f'<span class="{"has" if skill in has else ""}">{escape(skill)}</span>'
            for skill in skills[start::BACKDROP_ROWS]
        )
        # An even number of copies lets the row loop at half its width without a jump.
        rows.append(f"<div>{words * 4}</div>")
    return f'<div class="backdrop" aria-hidden="true">{"".join(rows)}</div>'


def hero() -> str:
    return (
        '<p class="brand">CareerIQ AI</p>'
        '<h1 class="hero">See what your CV is <span class="marked">missing</span></h1>'
        '<p class="lead">Compare it with a job advert. You get the skills that match, the ones '
        "that don't, and how often UAE employers ask for them.</p>"
    )


def score(result: Match) -> str:
    required = len(result.required_matched) + len(result.required_missing)
    optional = len(result.optional_matched) + len(result.optional_missing)
    counts = f"Your CV shows {len(result.required_matched)} of {required} required skills"
    if optional:
        counts += f" and {len(result.optional_matched)} of {optional} nice-to-have skills"
    groups = _group("In your CV", result.required_matched + result.optional_matched, "found")
    groups += _group("Missing, required", result.required_missing)
    if optional:
        groups += _group("Missing, nice to have", result.optional_missing, "optional")
    return (
        f'<section class="score" role="status" style="--score:{result.score}"><h2>Skill match</h2>'
        f'<div class="number" role="img" aria-label="{result.score}%"></div>'
        f'<div class="track" aria-hidden="true"><i></i></div><p>{counts}.</p>'
        "<p class=\"note\">This measures how many of the advert's skills appear in your CV. "
        "It is not your chance of being hired.</p>"
        f'<div class="groups">{groups}</div></section>'
    )


def _group(title: str, skills: list[str], kind: str = "") -> str:
    items = "".join(f'<li style="--i:{i}">{escape(s)}</li>' for i, s in enumerate(skills))
    body = f'<ul class="chips {kind}">{items}</ul>' if skills else "<p>None</p>"
    return f"<div><h3>{title}</h3>{body}</div>"


def learning_order(result: Match, demand: pd.Series, total_jobs: int) -> str:
    rows = []
    for label, skills in (
        ("Required", result.required_missing),
        ("Nice to have", result.optional_missing),
    ):
        for skill in sorted(skills, key=lambda s: -demand.get(s, 0)):
            count = demand.get(skill, 0)
            rows.append(
                f"<li><div>{escape(skill)}<small>{label}</small></div>"
                f'<div class="track" style="--score:{100 * count / total_jobs:.0f}" '
                f'aria-hidden="true"><i></i></div>'
                f'<span class="count">{count} of {total_jobs} UAE jobs</span></li>'
            )
    return (
        '<section class="block"><h2>What to work on first</h2>'
        '<p class="note">Required skills come first, then the ones UAE employers ask for most. '
        "If you already have one of these, add it to your CV with an example of how you used "
        f'it.</p><ul class="rows demand">{"".join(rows)}</ul></section>'
    )


def similar_jobs(ranked: pd.DataFrame, jobs: pd.DataFrame) -> str:
    rows = "".join(
        f'<li><a href="{escape(job.url)}" target="_blank" rel="noopener noreferrer">'
        f"<b>{job.score}%</b><span><strong>{escape(job.title)}</strong>"
        f"<small>{escape(job.company)}, {escape(job.city)}. "
        f"<time>Posted {escape(job.date_posted)}</time>"
        '</small></span><span class="open">Open advert</span></a></li>'
        for job in ranked.itertuples()
        if job.url.startswith("https://")
    )
    return (
        f'<section class="block"><h2>UAE jobs closest to your CV</h2><ul class="rows jobs">{rows}'
        f'</ul><p class="note">From {len(jobs)} adverts collected up to '
        f"{escape(jobs['date_collected'].max())}. Some may have closed. Required and "
        "nice-to-have skills count the same here.</p></section>"
    )
