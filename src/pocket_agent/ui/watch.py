"""Watch a blocked fill's page and say when the user has fixed it, so the Desk can pick up by itself.

The page announces its own changes: a small tracker counts DOM changes and notes the time of the user's last
keystroke or click. The Desk waits on that counter, which the browser checks cheaply, and reads the whole page
only after something changed. Resuming is the same as clicking Continue, so nothing here clicks anything.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from pocket_agent.forms.engine import missing_required, validation_errors
from pocket_agent.forms.reader import extract_page

# Counts DOM changes, ignoring the filler's own data-pocket-* marks, and notes the last user input.
_TRACKER = r"""
() => {
  if (!window.__pocketWatch) {
    const watch = window.__pocketWatch = {changes: 0, inputAt: 0};
    const bump = () => { watch.changes += 1; };
    new MutationObserver((records) => {
      if (records.some((r) => !(r.type === "attributes" && (r.attributeName || "").startsWith("data-pocket")))) bump();
    }).observe(document.documentElement, {subtree: true, childList: true, attributes: true, characterData: true});
    for (const type of ["input", "change", "keydown", "click", "paste"]) {
      document.addEventListener(type, () => { watch.inputAt = Date.now(); bump(); }, true);
    }
    addEventListener("hashchange", bump);
    addEventListener("popstate", bump);
  }
  return window.__pocketWatch.changes;
}
"""
_CHANGED = "seen => !window.__pocketWatch || window.__pocketWatch.changes !== seen"
_SINCE_INPUT = "() => Date.now() - ((window.__pocketWatch || {}).inputAt || 0)"
_ACTED = "() => !!(window.__pocketWatch && window.__pocketWatch.inputAt)"
# Error text a form shows outside screen-reader alerts, such as Workday's errorMessage and error banners.
_ERRORS = r"""
() => [...document.querySelectorAll("[data-automation-id*=error i], [class*=error i]")]
  .filter((el) => el.getClientRects().length && getComputedStyle(el).visibility !== "hidden"
    && !el.querySelector("input, select, textarea") && (el.innerText || "").trim())
  .map((el) => el.innerText.replace(/\s+/g, " ").trim())
"""


class WatchEnded(Exception):
    """The watch is over for a reason the user should see (window closed, time ran out)."""


@dataclass(frozen=True)
class PageState:
    url: str
    progress: str
    gate: str
    problems: tuple[str, ...]
    labels: frozenset[str]


def read_state(page) -> PageState:
    snap = extract_page(page)
    alerts = [text.strip() for text in snap.alerts if text.strip()]
    shown = [text for text in page.evaluate(_ERRORS) if text not in alerts]
    problems = tuple(dict.fromkeys([*missing_required(snap), *alerts, *shown, *validation_errors(page)]))
    labels = frozenset(item.label for item in snap.fields if item.label)
    return PageState(page.url.split("#")[0], snap.progress, snap.gate, problems, labels)


class PageWatcher:
    """Call poll() in a loop on the thread that owns the page. It returns why to resume, or None to keep waiting."""

    def __init__(self, page, *, quiet_ms: int = 6000, settle_ms: int = 300, limit_s: float = 30 * 60, clock=time.monotonic):
        self.page = page
        self.quiet_ms, self.settle_ms = quiet_ms, settle_ms
        self.deadline = clock() + limit_s
        self.clock = clock
        self.seen = self._track()
        # Only input from now on counts. Typing before this block, the user's or the filler's, is not a fix.
        page.evaluate("() => { window.__pocketWatch.inputAt = 0; }")
        self.baseline = self.latest = read_state(page)
        self.seen = self._track()  # Reading the page is not a change by the user.

    def _track(self) -> int:
        return int(self.page.evaluate(_TRACKER))

    def poll(self, wait_ms: int = 500) -> str | None:
        from playwright.sync_api import Error, TimeoutError

        if self.page.is_closed():
            raise WatchEnded("the browser window closed")
        if self.clock() > self.deadline:
            raise WatchEnded("30 minutes passed without a fix")
        try:
            self.page.wait_for_function(_CHANGED, arg=self.seen, timeout=wait_ms, polling=250)
            changed = True
        except TimeoutError:
            changed = False
        except Error:
            changed = True  # The page navigated mid-wait.
        if changed:
            try:
                self.page.wait_for_timeout(self.settle_ms)
                self.page.wait_for_load_state("domcontentloaded")
                self._track()
                self.latest = read_state(self.page)
                self.seen = self._track()
            except Error:
                if self.page.is_closed():
                    raise WatchEnded("the browser window closed") from None
                return None  # Still navigating; the next poll reads the new page.
        return self._reason()

    def _reason(self) -> str | None:
        base, now = self.baseline, self.latest
        if base.gate and not now.gate:
            return f"the {base.gate} step is done"
        # A new step: another address, another step line, or none of the same questions on screen.
        if now.url != base.url or now.progress != base.progress or (base.labels and now.labels and not base.labels & now.labels):
            return "you moved on in the browser"
        # Fixed: none of what blocked the fill is left. Blanks the filler can still fill do not count.
        if base.problems and not set(base.problems) & set(now.problems) and not now.gate:
            if int(self.page.evaluate(_SINCE_INPUT)) < self.quiet_ms:
                return None  # Still typing, maybe.
            confirm = read_state(self.page)
            self.seen = self._track()
            if not set(base.problems) & set(confirm.problems) and not confirm.gate:
                return "the page's errors are fixed"
            self.latest = confirm
            return None
        # Nothing on the page says what is wrong (a step that just would not advance). Once the user has changed
        # something and stopped, try again. A new block becomes the new baseline, so this never loops by itself.
        if not base.problems and not now.gate and bool(self.page.evaluate(_ACTED)):
            if int(self.page.evaluate(_SINCE_INPUT)) >= self.quiet_ms:
                return "you changed the page"
        return None
