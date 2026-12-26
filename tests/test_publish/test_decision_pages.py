"""A published decision page (PP-332): its title once, its status coloured."""

from __future__ import annotations

from c4studio.models.documentation import Decision
from c4studio.publish.sections import status_pill
from c4studio.publish.sections.decisions import _without_heading


def test_an_adr_tools_title_and_date_line_are_not_repeated() -> None:
    decision = Decision(
        id="3",
        title="Use events",
        date="2026-01-02",
        content="# 3. Use events\n\nDate: 2026-01-02\n\n## Status\n\nAccepted\n",
    )
    assert _without_heading(decision, "Use events") == "## Status\n\nAccepted\n"


def test_a_madr_title_goes_without_a_number() -> None:
    decision = Decision(id="1", title="Use MADR", content="# Use MADR\n\nBody.\n")
    assert _without_heading(decision, "Use MADR") == "Body.\n"


def test_a_date_line_stays_when_the_page_shows_no_date() -> None:
    decision = Decision(id="1", title="T", content="# T\n\nDate: soon\n\nBody.\n")
    assert _without_heading(decision, "T") == "Date: soon\n\nBody.\n"


def test_a_record_opening_with_something_else_is_left_alone() -> None:
    content = "# Background\n\nThe title is elsewhere.\n"
    decision = Decision(id="1", title="Use events", content=content)
    assert _without_heading(decision, "Use events") == content


def test_the_pill_takes_the_dashboards_tone() -> None:
    assert status_pill("Accepted") == '<span class="status tone-good">Accepted</span>'
    assert status_pill("Proposed") == '<span class="status tone-warn">Proposed</span>'
    assert (
        status_pill("Superseded by [3. Use events](#3)")
        == '<span class="status tone-bad">Superseded by 3. Use events</span>'
    )
    assert status_pill("Pondering") == '<span class="status">Pondering</span>'
