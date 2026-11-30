"""Each page fills everything already known before asking, then asks in page order. Fictional pages only."""

from __future__ import annotations

from playwright.sync_api import sync_playwright

from pocket_agent.forms.engine import UserAnswer, fill_form
from pocket_agent.forms.memory import Memory

PAGE = """
<h2>Questions</h2>
<p><label>Referrer name<input id=ref required></label></p>
<p><label>First name<input id=first required></label></p>
<p><label>Why do you want to work here?<textarea id=why required></textarea></label></p>
<p><label>Email<input id=email required></label></p>
<div id=more hidden><label>Phone number<input id=phone required></label></div>
<label>Have you previously worked for this company?<select id=before required><option value=""></option><option>Yes</option><option>No</option></select></label>
<button type=submit>Submit application</button>
<script>
document.getElementById('ref').addEventListener('input', () => { document.getElementById('more').hidden = false; });
</script>
"""


def _memory(tmp_path) -> Memory:
    memory = Memory(tmp_path / "memory.sqlite")
    for key, value in (("first_name", "Jordan"), ("email", "jordan.hale@example.com"), ("phone", "512-555-0100")):
        memory.put(key, value, source="profile")
    return memory


def _fill(memory: Memory, ask):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.route("**/*", lambda route: route.fulfill(body=PAGE, content_type="text/html"))
            seen = []

            def asking(item):
                values = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('input,textarea,select')].map(el => [el.id, el.value]))")
                seen.append((item.label, values))
                return ask(item)

            run = fill_form(page, "https://jobs.example.test/apply", memory, None, asking)
            final = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('input,textarea,select')].map(el => [el.id, el.value]))")
            submits = page.evaluate("() => window.__pocketSubmits || 0")
            return run, seen, final, submits
        finally:
            browser.close()


def test_known_fields_are_filled_before_the_first_question(tmp_path):
    answers = {"Referrer name": "Sam Rivera", "Why do you want to work here?": "I like reliable tools."}
    run, seen, final, submits = _fill(_memory(tmp_path), lambda item: UserAnswer(answers[item.label]))
    assert [label for label, _ in seen] == ["Referrer name", "Why do you want to work here?"]
    first = seen[0][1]
    # Everything known on the page was already filled when the first question appeared.
    assert first["first"] == "Jordan" and first["email"] == "jordan.hale@example.com" and first["before"] == "No"
    assert first["ref"] == "" and first["why"] == ""
    # The answer revealed a known field. It was filled before the next question, not asked.
    second = seen[1][1]
    assert second["ref"] == "Sam Rivera" and second["phone"] == "512-555-0100" and second["why"] == ""
    assert final["why"] == "I like reliable tools."
    assert submits == 0 and run.submits == 0
    filled_order = [item.label for item in run.outcomes]
    assert filled_order.index("Email") < filled_order.index("Referrer name")


def test_a_skipped_question_still_leaves_the_known_fields_filled(tmp_path):
    run, seen, final, submits = _fill(_memory(tmp_path), lambda item: UserAnswer("", skip=True))
    # A skipped required field is still invalid, so it is offered again (at most three more times) before moving on.
    assert list(dict.fromkeys(label for label, _ in seen)) == ["Referrer name", "Why do you want to work here?"]
    assert seen[0][1]["first"] == "Jordan" and seen[0][1]["email"] == "jordan.hale@example.com"
    assert final["first"] == "Jordan" and final["email"] == "jordan.hale@example.com"
    assert final["ref"] == "" and final["why"] == ""
    assert submits == 0
    assert run.status == "blocked"  # Required answers are still missing; nothing moved on.


def test_one_answer_settles_a_later_question_with_the_same_fact(tmp_path):
    page = PAGE.replace("<label>Email", "<label>Name of your referrer<input id=ref2 required></label></p><p><label>Email")
    memory = _memory(tmp_path)
    asked = []

    def ask(item):
        asked.append(item.label)
        return UserAnswer("Sam Rivera", always_use=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            tab = browser.new_page()
            tab.route("**/*", lambda route: route.fulfill(body=page, content_type="text/html"))
            fill_form(tab, "https://jobs.example.test/apply", memory, None, ask)
            ref2 = tab.locator("#ref2").input_value()
        finally:
            browser.close()
    # "Referrer name" and "Name of your referrer" are the same fact; the second reuses the first answer.
    assert asked.count("Name of your referrer") == 0 and ref2 == "Sam Rivera"
