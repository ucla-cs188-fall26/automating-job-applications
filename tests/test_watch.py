"""The page watcher: a blocked fill picks up by itself once the user fixes the page. Fictional pages only."""
from __future__ import annotations

import pytest
from playwright.sync_api import sync_playwright

from pocket_agent.ui.watch import PageWatcher, WatchEnded

# A required field left blank with the form's error under it, and a Next that the user may click themselves.
STEP = """<p data-automation-id=progressBarActiveStep>Step 1 of 3</p><h2>Application Questions</h2>
<label for=years>Years of experience*</label><input id=years required>
<div role=alert id=error>Years of experience is required.</div>
<button type=button id=next onclick="document.querySelector('[data-automation-id=progressBarActiveStep]').textContent='Step 2 of 3'">Next</button>
<script>
document.getElementById('years').addEventListener('input', (event) => {
  document.getElementById('error').textContent = event.target.value ? '' : 'Years of experience is required.';
});
</script>"""


@pytest.fixture
def page():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.route("**/*", lambda route: route.fulfill(body=STEP, content_type="text/html"))
        page.goto("https://boards.example.test/apply")
        yield page
        browser.close()


def poll_until(watcher, polls=20):
    for _ in range(polls):
        reason = watcher.poll(200)
        if reason:
            return reason
    return None


def test_nothing_changed_keeps_waiting_and_reading_the_page_is_not_a_change(page):
    watcher = PageWatcher(page, settle_ms=0)
    assert [watcher.poll(150) for _ in range(4)] == [None] * 4
    assert watcher.baseline.problems  # The blank field and its error are what the user has to fix.


def test_moving_to_the_next_step_resumes_right_away(page):
    watcher = PageWatcher(page, settle_ms=0)
    page.click("#next")
    assert watcher.poll(1000) == "you moved on in the browser"


def test_a_fixed_page_resumes_only_after_the_user_stops_typing(page):
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=1200)
    page.fill("#years", "4")
    page.dispatch_event("#years", "input")
    assert watcher.poll(300) is None  # Fixed, but the user typed a moment ago.
    page.wait_for_timeout(1300)
    assert poll_until(watcher) == "the page's errors are fixed"


def test_a_page_still_wrong_does_not_resume(page):
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=0)
    page.fill("#years", "4")
    page.fill("#years", "")
    page.dispatch_event("#years", "input")
    assert poll_until(watcher, polls=5) is None


def test_a_cleared_sign_in_gate_resumes(page):
    page.set_content("<h2>Sign In</h2><label>Email<input type=email></label><label>Password<input type=password></label>"
                     "<button type=submit>Sign In</button>")
    watcher = PageWatcher(page, settle_ms=0)
    assert watcher.baseline.gate == "login"
    page.evaluate("() => { document.body.innerHTML = '<h2>My Information</h2><label>First Name<input></label>'; }")
    assert watcher.poll(1000) == "the login step is done"


def test_a_navigation_resumes(page):
    watcher = PageWatcher(page, settle_ms=0)
    page.goto("https://boards.example.test/apply/next")
    assert poll_until(watcher, polls=5) == "you moved on in the browser"


def test_a_closed_window_or_the_time_limit_ends_the_watch(page):
    now = [0.0]
    watcher = PageWatcher(page, settle_ms=0, limit_s=60, clock=lambda: now[0])
    now[0] = 61
    with pytest.raises(WatchEnded, match="30 minutes"):
        watcher.poll(100)
    watcher = PageWatcher(page, settle_ms=0)
    page.close()
    with pytest.raises(WatchEnded, match="closed"):
        watcher.poll(100)


def test_a_new_step_without_a_step_line_counts_as_moving_on(page):
    page.set_content("<h2>Questions</h2><label for=a>Team name*</label><input id=a required><div role=alert>Required.</div>")
    watcher = PageWatcher(page, settle_ms=0)
    # The next step has its own blank required field. That is the filler's job, not a reason to keep waiting.
    page.evaluate("() => { document.body.innerHTML = '<h2>Contact</h2><label for=b>Last Name*</label><input id=b required>'; }")
    assert watcher.poll(1000) == "you moved on in the browser"


def test_a_partial_fix_keeps_waiting(page):
    page.set_content("<label for=a>Team name*</label><input id=a required><div role=alert id=e>Team name is required.</div>"
                     "<label for=b>Nickname*</label><input id=b required>"
                     "<script>document.getElementById('a').oninput = () => { document.getElementById('e').textContent = ''; };</script>")
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=0)
    page.fill("#a", "Moonrise")
    assert poll_until(watcher) is None  # Nickname was blank from the start, so it is still one of the problems.


def test_a_form_error_outside_screen_reader_alerts_counts_and_clears(page):
    # A page-level error the form shows in its own error element, with nothing marked on the field.
    page.set_content("<label for=p>Phone Number*</label><input id=p required value=12>"
                     "<div data-automation-id=errorMessage id=e>Errors Found. Check the page.</div>"
                     "<script>document.getElementById('p').oninput = () => { document.getElementById('e').textContent = ''; };</script>")
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=0)
    assert watcher.baseline.problems == ("Errors Found. Check the page.",)
    page.fill("#p", "5555550123")
    assert poll_until(watcher) == "the page's errors are fixed"


def test_with_nothing_to_go_on_a_change_then_a_pause_resumes(page):
    # The step would not advance and the page says nothing about why.
    page.set_content("<label for=p>Phone Number*</label><input id=p required value=12><button>Save and Continue</button>")
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=800)
    assert watcher.baseline.problems == () and [watcher.poll(150) for _ in range(3)] == [None] * 3
    page.fill("#p", "5555550123")
    page.dispatch_event("#p", "input")
    assert watcher.poll(300) is None  # Not while the user may still be typing.
    page.wait_for_timeout(900)
    assert poll_until(watcher) == "you changed the page"


def test_input_before_the_watch_started_does_not_count(page):
    page.set_content("<label for=p>Phone Number*</label><input id=p required value=12><button>Save and Continue</button>")
    page.fill("#p", "5555550123")  # Typed during an earlier watch, or by the filler.
    page.dispatch_event("#p", "input")
    PageWatcher(page, settle_ms=0, quiet_ms=0)
    watcher = PageWatcher(page, settle_ms=0, quiet_ms=0)  # A new block starts a new watch.
    assert poll_until(watcher, polls=5) is None
