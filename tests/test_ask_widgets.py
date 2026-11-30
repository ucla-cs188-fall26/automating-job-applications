"""A question reaches the user with the form's own control and options, and the pick is what lands on the page.

Fictional form only (hard_catalog.WIDGET_FORM). Nothing is submitted.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import sync_playwright

from pocket_agent.cli import choice_answer, choice_lines
from pocket_agent.forms.engine import Asked, UserAnswer, fill_form
from pocket_agent.forms.hard_catalog import WIDGET_FORM
from pocket_agent.forms.memory import Memory
from pocket_agent.forms.server import FormServer

PICKS = {
    "Which team interests you most?": "Data",
    "Preferred office": "Austin",
    "Can you work on-site three days a week?": "Yes",
    "Which shift do you prefer?": "Evening",
    "Which languages have you used? Select all that apply.": "Python\nRust",
    "Date of your last campus visit": "2026-05-04",
    "Why do you want to work here?": "I like building tools people can trust.",
    "I acknowledge the privacy policy": "Yes",
}


def _fill(tmp_path, answer):
    memory = Memory(tmp_path / "memory.sqlite")
    memory.put("first_name", "Jordan", source="profile")
    asked: list[Asked] = []
    server = FormServer((WIDGET_FORM,))
    server.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()

            def ask(item: Asked) -> UserAnswer:
                asked.append(item)
                return answer(item)

            run = fill_form(page, server.url(WIDGET_FORM.id), memory, None, ask)
            state = page.evaluate("""() => ({
                team: [...document.querySelectorAll('select')].map(el => el.value),
                office: [...document.querySelectorAll('.select__single-value')].map(el => el.textContent),
                radios: [...document.querySelectorAll('input[type=radio]:checked')].map(el => el.value),
                languages: [...document.querySelectorAll('fieldset input[type=checkbox]:checked')].map(el => el.value),
                date: document.querySelector('input[type=date]').value,
                essay: document.querySelector('textarea').value,
                consent: [...document.querySelectorAll('input[type=checkbox]')].filter(el => !el.closest('fieldset')).map(el => el.checked),
                submits: window.__pocketSubmits || 0,
            })""")
            browser.close()
    finally:
        server.stop()
    return run, asked, state


def test_every_question_carries_the_form_control_and_real_options(tmp_path):
    run, asked, state = _fill(tmp_path, lambda item: UserAnswer(PICKS[item.label]))
    shown = {item.label: (item.kind, item.options) for item in asked}
    assert shown == {
        "Which team interests you most?": ("select", ("Platform", "Data", "Mobile")),
        # The react-select builds its menu only when opened; it was opened, read, and closed.
        "Preferred office": ("dropdown", ("Austin", "Remote", "New York")),
        "Can you work on-site three days a week?": ("radio", ("Yes", "No")),
        "Which shift do you prefer?": ("radio", ("Morning", "Afternoon", "Evening")),
        "Which languages have you used? Select all that apply.": ("multicheck", ("Python", "Go", "TypeScript", "Rust")),
        "Date of your last campus visit": ("date", ()),
        "Why do you want to work here?": ("textarea", ()),
        "I acknowledge the privacy policy": ("checkbox", ("Yes", "No")),
    }
    consent = next(item for item in asked if item.kind == "checkbox")
    assert consent.question == 'Should I tick "I acknowledge the privacy policy"?'
    # Each asked once; the known first name was never a question.
    assert sorted(item.label for item in asked) == sorted(PICKS)
    assert state["team"] == ["Data"]
    assert state["office"] == ["Austin"]
    assert sorted(state["radios"]) == ["Evening", "Yes"]
    assert state["languages"] == ["Python", "Rust"]
    assert state["date"] == "2026-05-04"
    assert state["essay"] == PICKS["Why do you want to work here?"]
    assert state["consent"] == [True]
    assert state["submits"] == 0 and run.submits == 0


def test_answering_no_to_a_consent_box_leaves_it_unticked(tmp_path):
    picks = dict(PICKS, **{"I acknowledge the privacy policy": "No"})
    _, asked, state = _fill(tmp_path, lambda item: UserAnswer(picks[item.label]))
    assert state["consent"] == [False]
    assert state["submits"] == 0


def test_a_single_pick_with_a_comma_in_its_label_stays_whole():
    from types import SimpleNamespace

    from pocket_agent.forms.engine import _apply_multicheck

    calls = []
    page = SimpleNamespace(locator=lambda selector: SimpleNamespace(set_checked=lambda on: calls.append((selector, on))))
    field = SimpleNamespace(options=[{"label": "Yes, I agree", "uid": "a"}, {"label": "No", "uid": "b"}], label="Agree?")
    assert _apply_multicheck(page, field, "Yes, I agree", None) == "Yes, I agree"
    assert calls == [('[data-pocket-uid="a"]', True), ('[data-pocket-uid="b"]', False)]


CHOICE = Asked("q.team", "Team", "Which team?", kind="select", options=("Platform", "Data", "Mobile"))
MULTI = Asked("q.langs", "Languages", "Which?", kind="multicheck", options=("Python", "Go", "Rust, systems"))
TICK = Asked("q.consent", "I agree", 'Should I tick "I agree"?', kind="checkbox", options=("Yes", "No"))


def test_cli_lists_choices_as_numbers():
    assert choice_lines(CHOICE) == ["  1. Platform", "  2. Data", "  3. Mobile"]
    assert choice_lines(TICK) == ["  1. Yes, tick it", "  2. No, leave it unticked"]
    assert choice_lines(Asked("q.x", "Name", "Name?")) == []


@pytest.mark.parametrize(("asked", "typed", "expected"), [
    (CHOICE, "2", "Data"), (CHOICE, " data ", "Data"), (CHOICE, "4", None), (CHOICE, "Engineering", None), (CHOICE, "", None),
    (MULTI, "1, 3", "Python\nRust, systems"), (MULTI, "2", "Go"), (MULTI, "1, 9", None),
    (TICK, "1", "Yes"), (TICK, "2", "No"), (TICK, "yes", "Yes"), (TICK, "n", "No"),
    (Asked("q.x", "Name", "Name?"), "Sam Rivera", "Sam Rivera"),
])
def test_cli_choice_answers(asked, typed, expected):
    assert choice_answer(asked, typed) == expected
