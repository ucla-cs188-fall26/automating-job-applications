"""Before asking, the filler searches the profile and saved answers for the question, one value at a time."""
from playwright.sync_api import sync_playwright

from pocket_agent.forms.engine import fill_form
from pocket_agent.forms.memory import Memory

PROFILE = {"name": "Jordan Hale", "links": {"twitter": "https://x.com/jordanhale"},
           "personal": {"preferred_pronouns": "they/them"}, "preferences": {"t_shirt_size": "M"},
           "education": [{"school": "Northwind University", "minor": "Statistics"}]}


def _fill(tmp_path, html, *, profile=PROFILE, answers=None):
    memory = Memory(tmp_path / "answers.sqlite")
    for key, (value, label) in (answers or {}).items():
        memory.put(key, value, always_use=True, source="answer", label=label)
    asked = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.route("**/*", lambda route: route.fulfill(body=html, content_type="text/html"))

                def ask(item):
                    from pocket_agent.forms.engine import UserAnswer
                    asked.append(item.label)
                    return UserAnswer("", skip=True)

                result = fill_form(page, "https://example.test", memory, None, ask, None, profile=profile)
                values = page.eval_on_selector_all("input, select", "els => Object.fromEntries(els.map(e => [e.id, e.value]))")
                return result, asked, values
            finally:
                browser.close()
    finally:
        memory.close()


def test_profile_values_fill_questions_the_rules_do_not_know(tmp_path):
    html = """<p>Step 1 of 2</p><h2>Questions</h2>
    <label>Twitter<input id=tw required></label>
    <label>Minor<input id=minor required></label>
    <label>T-shirt size<select id=size required><option value=''>Select</option><option>S</option><option>M</option><option>L</option></select></label>
    <button type=button>Next</button>"""
    result, asked, values = _fill(tmp_path, html)
    assert values["tw"] == "https://x.com/jordanhale" and values["minor"] == "Statistics" and values["size"] == "M"
    assert not asked and result.submits == 0


def test_a_saved_answer_to_a_differently_worded_question_is_reused(tmp_path):
    html = """<p>Step 1 of 2</p><h2>Questions</h2>
    <label>Which team are you most excited to join?<input id=team required></label><button type=button>Next</button>"""
    _, asked, values = _fill(tmp_path, html, answers={"q.team": ("Platform", "Which team are you most excited to join")})
    assert values["team"] == "Platform" and not asked


def test_questions_about_someone_else_and_demographics_are_still_asked(tmp_path):
    html = """<p>Step 1 of 2</p><h2>Questions</h2>
    <label>Reference name<input id=ref required></label>
    <label>Pronouns<input id=pro required></label><button type=button>Next</button>"""
    _, asked, values = _fill(tmp_path, html)
    assert values["ref"] == "" and values["pro"] == ""
    assert len(asked) == 2
