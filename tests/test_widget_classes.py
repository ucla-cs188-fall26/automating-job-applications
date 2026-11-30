"""General widget classes: upload state, react-select and autocomplete values, consent boxes, posting pages,
place and degree lists. Small fictional forms only; no employer markup or wording. Nothing is submitted.
"""

from __future__ import annotations

import time

from playwright.sync_api import sync_playwright

from pocket_agent.forms.engine import Asked, UserAnswer, _dropdown_queries, fill_form
from pocket_agent.forms.memory import Memory
from pocket_agent.forms.reader import extract_page
from pocket_agent.forms.values import resolve_option


def _open(html: str):
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page()
    page.route("**/*", lambda route: route.fulfill(body=html, content_type="text/html"))
    return playwright, browser, page


def _resume(tmp_path):
    path = tmp_path / "resume.pdf"
    path.write_bytes(b"%PDF-1.4 fictional\n")
    return path


def _memory(tmp_path) -> Memory:
    memory = Memory(tmp_path / "memory.sqlite")
    memory.put("first_name", "Jordan", source="profile")
    memory.put("resume", str(_resume(tmp_path)), source="resume")
    return memory


# An upload widget that fails a file with a script error, leaves the file in the input, and shows the error
# under it. A later try is taken and the input is replaced by the file name.
_FLAKY_UPLOAD = """
<h2>Apply for this job</h2>
<label for=first>First Name*</label><input id=first required>
<div class=field-wrapper><div class=label>Resume/CV*</div>
  <div class=upload><button type=button>Attach</button><input type=file id=resume required style="display:none"></div>
  <p class=error></p></div>
<button type=submit>Submit application</button>
<script>
window.tries = 0;
document.getElementById('resume').addEventListener('change', (event) => {
  if (!event.target.files.length) return;
  window.tries += 1;
  const wrapper = event.target.closest('.field-wrapper');
  if (window.tries < FAIL_TIMES + 1) {
    wrapper.querySelector('.error').textContent = "Cannot read properties of undefined (reading 'send')";
    return;
  }
  wrapper.querySelector('.upload').innerHTML = '<span>' + event.target.files[0].name + '</span><button type=button>Remove</button>';
  wrapper.querySelector('.error').textContent = '';
});
</script>
"""


def _upload_run(tmp_path, fail_times: int):
    playwright, browser, page = _open(_FLAKY_UPLOAD.replace("FAIL_TIMES", str(fail_times)))
    try:
        run = fill_form(page, "https://boards.example.test/upload", _memory(tmp_path), _resume(tmp_path), lambda item: UserAnswer("", skip=True))
        state = page.evaluate("() => ({tries: window.tries, shown: document.querySelector('.field-wrapper').innerText, submits: window.__pocketSubmits || 0})")
    finally:
        browser.close()
        playwright.stop()
    return run, state


def test_a_failed_upload_is_retried_and_then_reported_as_uploaded(tmp_path):
    run, state = _upload_run(tmp_path, fail_times=1)
    assert state["tries"] == 2
    assert "resume.pdf" in state["shown"] and "Cannot read" not in state["shown"]
    resume = [item for item in run.outcomes if item.label == "Resume/CV"]
    assert [(item.action, item.value) for item in resume] == [("fill", "uploaded")]
    assert run.error is None and run.status == "review" and state["submits"] == 0


def test_an_upload_the_page_keeps_failing_blocks_instead_of_claiming_review(tmp_path):
    run, state = _upload_run(tmp_path, fail_times=5)
    assert state["tries"] == 2
    assert run.error == "Resume upload did not complete; stopped before advancing."
    assert run.status == "blocked" and state["submits"] == 0


# A resume-autofill card sits after a side-pane heading. The resume slot keeps a hidden "Parsing" status layer
# in the page (opacity 0), clears its input after taking the file, and shows the file name instead.
_CLEARED_INPUT = """
<div class=side><h2>Team notes</h2><p>Fictional side pane.</p></div>
<div class=pane><div class=autofill><input type=file id=autofill style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">
  <div><h3>Fill in from a resume</h3><p>Fictional autofill card.</p><button type=button>Choose file</button></div></div></div>
<div class=form><h2>About You</h2>
<div class=field-entry><label for=resume>Resume*</label>
  <div class=drop><input type=file id=resume style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">
  <span class=name>Upload File</span><span>or drag and drop here</span></div>
  <div class=pending data-state=hidden style="opacity:0"><span role=progressbar></span><span>Parsing the file...</span></div></div>
<label for=name>First Name*</label><input id=name required>
</div>
<button type=submit>Submit Application</button>
<script>
window.uploads = 0;
document.getElementById('resume').addEventListener('change', (event) => {
  window.uploads += 1;
  const name = event.target.files[0].name;
  event.target.value = '';
  document.querySelector('.name').textContent = name + ' Replace';
});
</script>
"""


def test_an_upload_slot_reads_as_uploaded_when_it_shows_the_file_not_the_input(tmp_path):
    playwright, browser, page = _open(_CLEARED_INPUT)
    try:
        page.goto("https://jobs.example.test/cleared-input")
        labels = {field.label: field.kind for field in extract_page(page).fields}
        assert labels.get("Fill in from a resume") == "file"
        assert "Team notes" not in labels
        memory = _memory(tmp_path)
        started = time.monotonic()
        run = fill_form(page, "https://jobs.example.test/cleared-input", memory, _resume(tmp_path), lambda item: UserAnswer("", skip=True), navigate=False)
        # The hidden "Parsing" layer used to hold the upload for 20 s and then fail it.
        assert time.monotonic() - started < 15
        resume = next(field for field in extract_page(page).fields if field.label == "Resume")
        assert resume.value == "uploaded"
        assert run.error is None and run.status == "review"
        assert page.evaluate("() => window.uploads") == 1
        assert page.evaluate("() => window.__pocketSubmits || 0") == 0
    finally:
        browser.close()
        playwright.stop()


_STATIC = """
<h2>Apply</h2>
<div class=select-shell><div class=select__control><div class="select__value-container select__value-container--is-multi">
  <div class=select__multi-value><div class=select__multi-value__label>Freedonia</div></div>
  <label for=cit>Country of citizenship*</label><input id=cit role=combobox aria-autocomplete=list aria-required=true value=""></div></div></div>
<label for=place>Location</label><div><input id=place role=combobox aria-autocomplete=list aria-haspopup=listbox value="Austin, Texas, United States"></div>
<div class=field-wrapper><fieldset><legend>By applying, I confirm the information I give is true.*</legend>
  <div><input type=checkbox id=agree required><label for=agree>I agree</label></div></fieldset></div>
<div class=field-wrapper><div class=label>Cover letter</div><div><input type=file id=cover style="display:none"><button type=button>Attach</button></div>
  <p role=alert>Upload failed, please try again.</p></div>
<button type=submit>Submit application</button>
"""


def test_reader_sees_chips_autocomplete_picks_lone_agreements_and_failed_uploads(tmp_path):
    playwright, browser, page = _open(_STATIC)
    try:
        page.goto("https://jobs.example.test/static")
        fields = {field.label: field for field in extract_page(page).fields}
    finally:
        browser.close()
        playwright.stop()
    assert fields["Country of citizenship"].value == "Freedonia"
    assert fields["Location"].value == "Austin, Texas, United States"
    agree = fields["By applying, I confirm the information I give is true."]
    assert agree.kind == "checkbox" and agree.required and agree.value == "No"
    assert "I agree" not in fields
    assert fields["Cover letter"].value == ""


def test_a_skipped_required_box_is_asked_once_not_four_times(tmp_path):
    html = """<h2>Apply</h2><fieldset><legend>I confirm this fictional statement.*</legend>
      <input type=checkbox id=a required><label for=a>I agree</label></fieldset><button type=submit>Submit</button>"""
    playwright, browser, page = _open(html)
    asked: list[Asked] = []
    try:
        run = fill_form(page, "https://jobs.example.test/agree", _memory(tmp_path), None, lambda item: asked.append(item) or UserAnswer("", skip=True))
    finally:
        browser.close()
        playwright.stop()
    assert [(item.label, item.kind, item.options) for item in asked] == [("I confirm this fictional statement.", "checkbox", ("Yes", "No"))]
    assert run.status == "blocked"


def test_a_job_description_with_only_an_apply_button_is_not_review(tmp_path):
    html = "<h1>Fictional Engineer</h1><p>About the role.</p><button>Apply for this Job</button>"
    playwright, browser, page = _open(html)
    try:
        run = fill_form(page, "https://jobs.example.test/posting", _memory(tmp_path), None, lambda item: UserAnswer("", skip=True))
    finally:
        browser.close()
        playwright.stop()
    assert run.gate == "start" and run.status != "review"


def test_a_posting_page_opens_its_application_tab_link(tmp_path):
    pages = {
        "/posting": "<h1>Fictional Engineer</h1><nav role=tablist><a role=tab href=/posting>Overview</a>"
                    "<a role=tab href=/posting/application>Application</a></nav><button>Apply for this Job</button>",
        "/posting/application": "<h2>Apply</h2><label for=f>First Name*</label><input id=f required>"
                                "<button type=submit>Submit Application</button>",
    }
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page()
    page.route("**/*", lambda route: route.fulfill(body=pages.get(route.request.url.split("example.test")[1], ""), content_type="text/html"))
    try:
        run = fill_form(page, "https://jobs.example.test/posting", _memory(tmp_path), None, lambda item: UserAnswer("", skip=True))
        landed = page.url
    finally:
        browser.close()
        playwright.stop()
    assert landed == "https://jobs.example.test/posting/application"
    assert run.status == "review" and run.submits == 0


def test_place_and_degree_options_match_by_meaning():
    places = ["Austin, Texas, United States", "Austintown, Ohio, United States", "Austin, Minnesota, United States"]
    assert resolve_option("Austin, TX", places, key="city") == "Austin, Texas, United States"
    assert resolve_option("Austin, Texas", places, key="city") == "Austin, Texas, United States"
    assert resolve_option("Austin", places, key="city") is None
    assert "Austin" in _dropdown_queries("Austin, TX")
    degrees = ["Associate's Degree", "Bachelor's Degree", "Master's Degree", "Other"]
    assert resolve_option("BS", degrees, key="degree") == "Bachelor's Degree"
    assert resolve_option("Master's", degrees, key="degree") == "Master's Degree"


def test_a_required_checkbox_group_with_one_box_ticked_is_not_a_validation_error(tmp_path):
    # Greenhouse marks every box of a required group "required"; the unticked one still reads :invalid.
    html = """<h2>Apply</h2><fieldset><legend>May a fictional note-taker join the interview?*</legend>
      <input type=checkbox name="q[]" id=y required value=1><label for=y>Yes, I consent.</label>
      <input type=checkbox name="q[]" id=n required value=2><label for=n>No, thank you.</label></fieldset>
      <button type=submit>Submit application</button>"""
    playwright, browser, page = _open(html)
    try:
        run = fill_form(page, "https://jobs.example.test/group", _memory(tmp_path), None, lambda item: UserAnswer("Yes, I consent."))
        ticked = page.evaluate("() => [...document.querySelectorAll('input:checked')].map(el => el.value)")
    finally:
        browser.close()
        playwright.stop()
    assert ticked == ["1"]
    assert run.validation_errors == [] and run.status == "review"


def test_a_start_window_picked_from_the_form_is_written_and_the_saved_date_kept(tmp_path):
    html = """<h2>Apply</h2><label for=s>When would you be available to start?*</label>
      <select id=s required><option value=""></option><option>Within two weeks of accepting.</option>
      <option>More than two weeks after accepting.</option></select><button type=submit>Submit application</button>"""
    memory = _memory(tmp_path)
    memory.put("available_start", "2026-06-15", always_use=True, source="profile")
    asked: list[Asked] = []
    playwright, browser, page = _open(html)
    try:
        run = fill_form(page, "https://jobs.example.test/start", memory, None,
                        lambda item: asked.append(item) or UserAnswer("Within two weeks of accepting.", always_use=True))
        chosen = page.locator("select").input_value()
    finally:
        browser.close()
        playwright.stop()
    assert [item.options for item in asked] == [("Within two weeks of accepting.", "More than two weeks after accepting.")]
    assert chosen == "Within two weeks of accepting."
    assert memory.get("available_start").value == "2026-06-15"
    assert run.status == "review"


# A second variant, written after the fixes and never tuned against: list-item layout, the error in a role=alert,
# the name shown in a sibling chip, an "I accept" box, a Portland place list, and a native degree select.
_VARIANT = """
<h2>Application</h2><ul>
<li><label for=first>First name*</label><input id=first required></li>
<li><span class=q-title>CV*</span><input type=file id=cv aria-label="CV" required><span class=chip></span><span role=alert></span></li>
<li><fieldset><legend>I have read the fictional data notice.*</legend><input type=checkbox id=ok required><label for=ok>I accept</label></fieldset></li>
<li><label for=deg>Highest degree</label><select id=deg><option value=""></option><option>Associate's Degree</option>
  <option>Bachelor's Degree</option><option>Master's Degree</option></select></li>
</ul><button type=submit>Send application</button>
<script>
window.tries = 0;
document.getElementById('cv').addEventListener('change', (event) => {
  if (!event.target.files.length) return;
  window.tries += 1;
  const item = event.target.closest('li');
  if (window.tries === 1) { item.querySelector('[role=alert]').textContent = 'Upload failed, please try again.'; return; }
  item.querySelector('[role=alert]').textContent = '';
  item.querySelector('.chip').textContent = event.target.files[0].name;
});
</script>
"""


def test_an_untuned_variant_of_each_class_fills_the_same_way(tmp_path):
    memory = _memory(tmp_path)
    memory.put("degree", "BS", source="resume")
    asked: list[Asked] = []
    playwright, browser, page = _open(_VARIANT)
    try:
        run = fill_form(page, "https://jobs.example.test/variant", memory, _resume(tmp_path),
                        lambda item: asked.append(item) or UserAnswer("Yes"))
        state = page.evaluate("() => ({tries: window.tries, chip: document.querySelector('.chip').textContent,"
                              " ok: document.getElementById('ok').checked, deg: document.getElementById('deg').value,"
                              " submits: window.__pocketSubmits || 0})")
    finally:
        browser.close()
        playwright.stop()
    assert state["tries"] == 2 and state["chip"] == "resume.pdf"
    assert [(item.label, item.kind) for item in asked] == [("I have read the fictional data notice.", "checkbox")]
    assert state["ok"] is True and state["deg"] == "Bachelor's Degree"
    assert run.status == "review" and state["submits"] == 0
    places = ["Portland, Oregon, USA", "Portland, Maine, USA", "South Portland, Maine, USA"]
    assert resolve_option("Portland, ME", places, key="city") == "Portland, Maine, USA"
