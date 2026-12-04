"""The real local app on uvicorn, driven in Chromium: restore the shared session, Fill, answer inline, reach Review.

Supabase and Keychain are in-memory fakes. The Desk's filler Chromium is the real engine on the fictional demo
form, served at an HTTPS origin because account fills refuse plain HTTP. The check attaches to that filler over
CDP to read its page. Set POCKET_E2E_HEADED=1 to watch it.

The demo's last step is headed "Review" but its progress reads "Step 4 of 4", and the engine reports "review"
only when the progress names it, so the run's recorded status is "stopped".
"""
from __future__ import annotations

import os
import socket
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

from account_fakes import EMAIL, FORMS_ORIGIN, https_forms, install, ready_profile
from pocket_agent.demo import DEMO
from pocket_agent.forms.server import FormServer
from pocket_agent.ui.app import create_app

ARTIFACTS = Path(__file__).resolve().parents[1] / ".pytest_cache" / "ui-artifacts"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_http(url: str) -> None:
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("app did not start")


def answer_until_done(page) -> list[str]:
    answered = []
    for _ in range(12):
        page.wait_for_function("() => !document.querySelector('#askCard').hidden || document.querySelector('#fillResult').textContent", timeout=60000)
        if page.locator("#fillResult").inner_text():
            return answered
        question = page.locator("#askQuestion").inner_text()
        answered.append(question)
        if len(answered) == 1:
            page.screenshot(path=str(ARTIFACTS / "app-ask.png"), full_page=True)
        field = page.locator("#askValue")
        tag = field.evaluate("el => el.tagName.toLowerCase() + '/' + (el.type || '')")
        if tag.startswith("select"):
            options = [option for option in field.locator("option").all_text_contents() if option != "Choose one"]
            field.select_option("Referral" if "Referral" in options else options[0])
        elif tag.endswith("/date"):
            field.fill("2026-06-15")
        else:
            field.fill("80000" if "salary" in question.lower() else "Sam Rivera")
        page.locator("#askSend").click()
    raise AssertionError("fill did not finish: " + ", ".join(answered))


def filler_page(playwright, debug_port: int):
    browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
    pages = [page for context in browser.contexts for page in context.pages if page.url.startswith(FORMS_ORIGIN)]
    assert len(pages) == 1, [page.url for context in browser.contexts for page in context.pages]
    return pages[0]


def test_signed_in_fill_with_inline_questions_reaches_review(tmp_path, monkeypatch) -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("POCKET_AGENT_HOME", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "https://project.test")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test")
    state, ring = install(monkeypatch.setattr, signed_in=True, profile=ready_profile())
    forms = FormServer((DEMO,))
    forms.start()
    port, debug_port = _free_port(), _free_port()
    headed = os.environ.get("POCKET_E2E_HEADED") == "1"
    app = create_app(port=port, launch=https_forms(forms.base, headless=not headed, debug_port=debug_port))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    threading.Thread(target=server.run, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    _wait_http(base + "/")
    env_before = dict(os.environ)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(base + "/")
            expect(page.locator("#identity")).to_have_text(EMAIL)
            page.reload()
            expect(page.locator("#identity")).to_have_text(EMAIL)
            expect(page.locator("#apply")).to_be_visible()
            page.screenshot(path=str(ARTIFACTS / "app-signed-in.png"), full_page=True)

            page.locator("#jobUrl").fill(FORMS_ORIGIN + "/form/prototype-demo")
            page.locator("#fill").click()
            expect(page.locator("#fill")).to_be_disabled()
            answered = answer_until_done(page)
            page.screenshot(path=str(ARTIFACTS / "app-review.png"), full_page=True)

            assert page.locator("#fillResult").get_attribute("data-status") == "stopped", page.locator("#fillNow").inner_text()
            assert len(answered) == 2 and "Phone Device Type" in answered[0] and "How Did You Hear" in answered[1]
            expect(page.locator("#runList")).to_contain_text(FORMS_ORIGIN + "/form/prototype-demo")
            expect(page.locator("#fill")).to_be_enabled()

            filler = filler_page(playwright, debug_port)
            filler.screenshot(path=str(ARTIFACTS / "filler-review.png"), full_page=True)
            assert filler.locator(".step.active h2").inner_text() == "Review"
            assert filler.get_by_label("First Name", exact=True).input_value() == "Jordan"
            assert filler.get_by_label("Resume", exact=True).evaluate("el => el.files.length") == 1
            assert filler.evaluate("() => window.__pocketSubmits") == 0
            assert "/submitted" not in filler.url
            browser.close()
    finally:
        server.should_exit = True
        forms.stop()
    assert [record[1:3] for record in state.records] == [(FORMS_ORIGIN + "/form/prototype-demo", "stopped")]
    assert "how_did_you_hear" in {key for key, *_ in state.saved_answers}
    assert ring.entries["refresh"] in state.refresh
    assert dict(os.environ) == env_before


WIDGET_PICKS = {
    "Which team interests you most?": "Data",
    "Preferred office": "Austin",
    "Can you work on-site three days a week?": "Yes",
    "Which shift do you prefer?": "Evening",
    "Which languages have you used? Select all that apply.": "Python\nRust",
    "Date of your last campus visit": "2026-05-04",
    "Why do you want to work here?": "I like building tools people can trust.",
    "I acknowledge the privacy policy": "Yes",
}


def answer_with_form_controls(page) -> dict[str, tuple[str, list[str]]]:
    """Answer each question with the control the ask card shows, and record what it showed."""
    shown = {}
    for _ in range(16):
        page.wait_for_function("() => !document.querySelector('#askCard').hidden || document.querySelector('#fillResult').textContent", timeout=60000)
        if page.locator("#fillResult").inner_text():
            return shown
        label = page.locator("#askSection").inner_text()
        pick = WIDGET_PICKS[label]
        box = page.locator("#askControl")
        if box.locator("select").count():
            shown[label] = ("select", box.locator("option").all_text_contents())
            box.locator("select").select_option(pick)
        elif box.locator("[role=radio]").count():
            shown[label] = ("buttons", box.locator("[role=radio]").all_text_contents())
            box.locator(f'[role=radio][data-value="{pick}"]').click()
        elif box.locator("input[type=radio]").count():
            shown[label] = ("radio", box.locator("label").all_text_contents())
            box.locator(f'input[type=radio][value="{pick}"]').check()
        elif box.locator("input[type=checkbox]").count():
            shown[label] = ("checkboxes", box.locator("label").all_text_contents())
            for value in pick.split("\n"):
                box.locator(f'input[type=checkbox][value="{value}"]').check()
        elif box.locator("input[type=date]").count():
            shown[label] = ("date", [])
            box.locator("input").fill(pick)
        elif box.locator("textarea").count():
            shown[label] = ("textarea", [])
            box.locator("textarea").fill(pick)
        else:
            shown[label] = ("text", [])
            box.locator("input").fill(pick)
        page.locator("#askSend").click()
    raise AssertionError("fill did not finish: " + ", ".join(shown))


def test_questions_use_the_form_controls_and_the_picks_reach_the_page(tmp_path, monkeypatch) -> None:
    from pocket_agent.forms.hard_catalog import WIDGET_FORM

    monkeypatch.setenv("POCKET_AGENT_HOME", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "https://project.test")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test")
    state, _ring = install(monkeypatch.setattr, signed_in=True, profile=ready_profile())
    forms = FormServer((WIDGET_FORM,))
    forms.start()
    port, debug_port = _free_port(), _free_port()
    headed = os.environ.get("POCKET_E2E_HEADED") == "1"
    app = create_app(port=port, launch=https_forms(forms.base, headless=not headed, debug_port=debug_port))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    threading.Thread(target=server.run, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    _wait_http(base + "/")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(base + "/")
            expect(page.locator("#apply")).to_be_visible()
            page.locator("#jobUrl").fill(FORMS_ORIGIN + "/form/ask-widgets")
            page.locator("#fill").click()
            shown = answer_with_form_controls(page)
            filler = filler_page(playwright, debug_port)
            values = filler.evaluate("""() => ({
                team: document.querySelector('select').value,
                office: [...document.querySelectorAll('.select__single-value')].map(el => el.textContent),
                radios: [...document.querySelectorAll('input[type=radio]:checked')].map(el => el.value).sort(),
                languages: [...document.querySelectorAll('fieldset input[type=checkbox]:checked')].map(el => el.value),
                date: document.querySelector('input[type=date]').value,
                essay: document.querySelector('textarea').value,
                consent: [...document.querySelectorAll('input[type=checkbox]')].filter(el => !el.closest('fieldset')).map(el => el.checked),
                submits: window.__pocketSubmits || 0,
            })""")
            browser.close()
    finally:
        server.should_exit = True
        forms.stop()
    assert shown == {
        "Which team interests you most?": ("select", ["Choose one", "Platform", "Data", "Mobile"]),
        # A react-select menu that only exists once opened still reaches the user as a dropdown.
        "Preferred office": ("select", ["Choose one", "Austin", "Remote", "New York"]),
        "Can you work on-site three days a week?": ("buttons", ["Yes", "No"]),
        "Which shift do you prefer?": ("radio", ["Morning", "Afternoon", "Evening"]),
        "Which languages have you used? Select all that apply.": ("checkboxes", ["Python", "Go", "TypeScript", "Rust"]),
        "Date of your last campus visit": ("date", []),
        "Why do you want to work here?": ("textarea", []),
        "I acknowledge the privacy policy": ("buttons", ["Yes, tick it", "No, leave it unticked"]),
    }
    assert values == {
        "team": "Data", "office": ["Austin"], "radios": ["Evening", "Yes"], "languages": ["Python", "Rust"],
        "date": "2026-05-04", "essay": WIDGET_PICKS["Why do you want to work here?"], "consent": [True], "submits": 0,
    }
    assert [record[1] for record in state.records] == [FORMS_ORIGIN + "/form/ask-widgets"]
