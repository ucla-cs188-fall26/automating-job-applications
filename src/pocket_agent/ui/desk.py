"""The Desk runs account fills for the local app, one at a time, in a visible Chromium window.

Phases: idle -> filling <-> asking -> idle. Every fill ends with exactly one `done` event.
The filler's browser outlives each fill so the user can review and submit it themselves.
"""
from __future__ import annotations

import asyncio
import queue
import re
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from pocket_agent.account.client import AccountClient
from pocket_agent.account.runner import AccountFill, account_fill
from pocket_agent.forms.answers import DraftFailed
from pocket_agent.forms.engine import Asked, UserAnswer, fill_form

Model = Literal["none", "builtin", "gemini", "gpt", "claude"]
# Apply, Apply Manually, Sign In or Create Account, and the fills between them. The terminal allows the same.
_ACCOUNT_STEPS = 20
_GATE_HELP = {
    "start": "This is the job posting, not the form. Click Apply in the browser window, then Continue on this page.",
    "login": "Sign in or create an account in the browser window, then click Continue on this page.",
}


# What the AI is doing, by the purpose its request names.
_AI_DOING = (("answer generation", "drafting an answer"), ("field matching", "matching a field to your profile"),
             ("status questions", "reading a question"), ("salary", "looking up a salary range"))


@dataclass(frozen=True)
class Status:
    """A line about the fill. The app shows notes on its live line and counts sections and filled fields there.
    "ai" says the AI is working on something now; "ai_done" says it finished. Details are for other clients."""
    text: str
    kind: Literal["note", "section", "filled", "ai", "ai_done", "detail", "blocked"] = "note"
    type: Literal["status"] = "status"


@dataclass(frozen=True)
class Ask:
    key: str
    label: str
    question: str
    kind: str
    options: list[str]
    sensitive: bool
    question_id: str = ""
    can_search: bool = False
    can_draft: bool = False  # The card offers "Ask AI for this".
    type: Literal["ask"] = "ask"


@dataclass(frozen=True)
class Draft:
    """The AI's draft for the question on the card. Empty value with the reason when it couldn't draft one."""
    question_id: str
    value: str
    error: str = ""
    type: Literal["draft"] = "draft"


@dataclass(frozen=True)
class ChoiceResults:
    question_id: str
    options: list[str]
    error: str = ""
    type: Literal["choice_results"] = "choice_results"


@dataclass(frozen=True)
class Error:
    message: str
    type: Literal["error"] = "error"


@dataclass(frozen=True)
class Done:
    status: Literal["review", "blocked", "stopped"]
    unresolved: list[str] = field(default_factory=list)
    type: Literal["done"] = "done"


@dataclass(frozen=True)
class Watch:
    """Whether the Desk is watching a blocked page, to pick up by itself once the user fixes it."""
    active: bool
    type: Literal["watch"] = "watch"


Event = Status | Ask | Draft | ChoiceResults | Error | Done | Watch


class _Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Start(_Message):
    type: Literal["start"]
    url: str = Field(max_length=4000)
    model: Model = "none"


class Continue(_Message):
    """Resume on the page already open, after the user cleared a sign-in or CAPTCHA step by hand."""
    type: Literal["continue"]
    model: Model = "none"


class Answer(_Message):
    type: Literal["answer"]
    value: str = Field(default="", max_length=20000)
    always_use: bool = False
    skip: bool = False
    question_id: str = ""


class DraftRequest(_Message):
    """The user clicked "Ask AI for this" on the question card."""
    type: Literal["draft"]
    question_id: str = ""


class ChoiceSearch(_Message):
    type: Literal["choice_search"]
    question_id: str
    query: str = Field(min_length=1, max_length=200)


class Stop(_Message):
    type: Literal["stop"]


class Unwatch(_Message):
    """Stop watching the blocked page. The browser stays open."""
    type: Literal["unwatch"]


@dataclass(frozen=True)
class _Resume:
    """The watched page was fixed: continue as if the user clicked Continue."""
    model: str


@dataclass(frozen=True)
class _EndWatch:
    pass


Message = TypeAdapter(Annotated[Start | Continue | Answer | DraftRequest | ChoiceSearch | Stop | Unwatch, Field(discriminator="type")])


class Phase(Enum):
    IDLE = "idle"
    FILLING = "filling"
    ASKING = "asking"


def visible_browser(playwright):
    return playwright.chromium.launch(headless=False).new_context()


class Desk:
    def __init__(self, account: Callable[[], AccountClient], *, launch=visible_browser) -> None:
        self._account = account
        self._launch = launch
        self._lock = threading.Lock()
        self._phase = Phase.IDLE
        self._asking: Ask | None = None
        self._last_url = ""
        self._commands: queue.Queue[Start | Continue] = queue.Queue()
        self._answers: queue.Queue[Answer | DraftRequest | ChoiceSearch] = queue.Queue()
        self._subscribers: dict[asyncio.Queue, asyncio.AbstractEventLoop] = {}
        self._worker: threading.Thread | None = None
        self._cancel = False
        self._workday = None  # The Workday account adapter for the URL being filled, kept across Continue.
        self._watching = False
        self._last_status = ""
        self._quiet_gates = False

    def subscribe(self) -> asyncio.Queue:
        """A queue of events for one websocket. A reconnecting tab gets the open question again."""
        events: asyncio.Queue = asyncio.Queue()
        with self._lock:
            self._subscribers[events] = asyncio.get_running_loop()
            if self._phase is Phase.FILLING:
                events.put_nowait(asdict(Status("A fill is running in the browser window.")))
            if self._asking is not None:
                events.put_nowait(asdict(self._asking))
            if self._watching:
                events.put_nowait(asdict(Watch(True)))
        return events

    def unsubscribe(self, events: asyncio.Queue) -> None:
        with self._lock:
            self._subscribers.pop(events, None)

    def publish(self, event: Event) -> None:
        payload = asdict(event)
        with self._lock:
            targets = list(self._subscribers.items())
        for events, loop in targets:
            if not loop.is_closed():
                loop.call_soon_threadsafe(events.put_nowait, payload)

    def handle(self, raw: object) -> None:
        try:
            message = Message.validate_python(raw)
        except ValidationError:
            self.publish(Error("Unknown message."))
            return
        mismatch = False
        idle_stop = False
        if isinstance(message, ChoiceSearch):
            with self._lock:
                asking = self._asking
            if asking and asking.can_search and message.question_id == asking.question_id:
                self._answers.put(message)
            return
        if isinstance(message, DraftRequest):
            with self._lock:
                asking = self._asking
            if asking is None or not asking.can_draft or (message.question_id and message.question_id != asking.question_id):
                self.publish(Error("No question here can be drafted by the AI."))
            else:
                self._answers.put(message)  # The fill's thread drafts it; the page belongs to that thread.
            return
        if isinstance(message, Unwatch):
            with self._lock:
                watching = self._watching
            if watching:
                self._commands.put(message)
            return
        with self._lock:
            phase = self._phase
            if isinstance(message, Answer) and phase is Phase.ASKING:
                if message.question_id and self._asking is not None and message.question_id != self._asking.question_id:
                    mismatch = True
                else:
                    self._phase, self._asking = Phase.FILLING, None
            elif isinstance(message, Stop):
                self._cancel = True
                self._last_url = ""
                if self._worker is None or not self._worker.is_alive():
                    self._phase, self._asking, self._cancel = Phase.IDLE, None, False
                    idle_stop = True
            elif not isinstance(message, Answer) and phase is Phase.IDLE:
                self._phase = Phase.FILLING
            else:
                phase = None
        if mismatch:
            self.publish(Error("That answer was for a different question."))
            return
        if idle_stop:
            return
        if phase is None:
            self.publish(Error("No question is waiting." if isinstance(message, Answer)
                               else "A fill is already running. Finish it before starting another."))
        elif isinstance(message, Answer):
            self._answers.put(message)
        else:
            self._ensure_worker()
            self._commands.put(message)

    def _ensure_worker(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._work, name="pocket-desk-fill", daemon=True)
            self._worker.start()

    def cancel(self) -> None:
        """Ask the worker to stop. Playwright is closed on the worker thread, which owns it."""
        with self._lock:
            asking = self._phase is Phase.ASKING
        self.handle({"type": "stop"})
        if asking:
            try:
                self._answers.put_nowait(Answer(value="", skip=True))
            except Exception:
                pass

    def _work(self) -> None:
        from playwright.sync_api import sync_playwright

        try:
            with sync_playwright() as playwright:
                context = page = None
                watcher = model = None
                while True:
                    command = self._commands.get() if watcher is None else self._watch_step(watcher, model)
                    if command is None:
                        continue
                    if watcher is not None:
                        watcher = None
                        self._set_watching(False)
                    if isinstance(command, (Unwatch, _EndWatch)):
                        if isinstance(command, Unwatch):
                            self.publish(Status("Stopped watching the browser. Click Continue on this page when it's ready."))
                        continue
                    if isinstance(command, _Resume):
                        command = Continue(type="continue", model=command.model)
                    try:
                        if isinstance(command, Stop):
                            if context is not None:
                                context.close()
                            context = page = None
                            self._cancel = False
                            self._finish(Done("stopped"))
                            continue
                        if context is None or not context.browser.is_connected():
                            context, page = self._launch(playwright), None
                        fresh = isinstance(command, Start) or page is None or page.is_closed()
                        if fresh:
                            page = context.new_page()
                        self._fill(page, command, navigate=fresh)
                        model = command.model
                        if self._last_status == "blocked" and not self._cancel:
                            watcher = self._start_watch(page)
                    except Exception as exc:  # noqa: BLE001 — every fill must end with done so the tab can recover
                        self.publish(Error(_describe(exc)))
                        self._finish(Done("stopped"))
        except Exception as exc:  # noqa: BLE001 — a browser that never starts must not leave the desk stuck filling
            self.publish(Error(_describe(exc)))
            self._finish(Done("stopped"))

    def _fill(self, page, command: Start | Continue, *, navigate: bool) -> None:
        from pocket_agent.forms.cloud import create_decider
        from pocket_agent.forms.memory import Memory
        from pocket_agent.forms.seed import seed_memory
        from pocket_agent.profile import load_profile
        from pocket_agent.resume import parse_resume

        url = command.url if isinstance(command, Start) else self._last_url
        if not url:
            raise ValueError("Paste an application URL and click Fill first.")
        self._last_url = url
        client = self._account()
        try:
            with account_fill(client, url) as run:
                profile = load_profile(run.home / "profile.yaml")
                memory = Memory(run.home / "forms.sqlite")
                try:
                    seed_memory(memory, profile, resume_path=str(run.resume))
                    resume_text = parse_resume(run.resume).get("text", "") if command.model != "none" else ""
                    decider = create_decider(command.model, profile, resume_text, home=run.home,
                                             log=self._ai_log)
                    self.publish(Status("Filling in the browser window. Nothing is submitted."))
                    accounts = self._workday_accounts(url, profile, fresh=isinstance(command, Start))
                    self._quiet_gates = accounts is not None

                    def fill(first: bool):
                        return fill_form(page, url, memory, run.resume, self._ask, decider,
                                         events=self._engine_event, navigate=navigate and first,
                                         preserve_existing=not (navigate and first), stop=lambda: self._cancel,
                                         review_drafts=True, profile=profile)

                    try:
                        result = fill(True)
                        result = self._account_steps(accounts, page, result, fill)
                    finally:
                        self._quiet_gates = False
                    if decider is not None:
                        self.publish(Status(decider.backend.summary(), "detail"))
                    done = _done(result, run)
                    if result.error:
                        self.publish(Error(result.error))
                finally:
                    memory.close()
        finally:
            client.close()
        if run.sync_error:
            self.publish(Error("Answers from this fill could not be saved to your account. " + run.sync_error))
        self._finish(done)

    def _workday_accounts(self, url: str, profile: dict, *, fresh: bool):
        """The Workday account adapter when the user turned it on and this is a Workday career site, else None."""
        from pocket_agent import workday_settings
        from pocket_agent.forms.workday import KeychainCredentials, WorkdayAccounts, account_scope

        if fresh:
            self._workday = None
        if not account_scope(url) or not workday_settings.enabled():
            return None
        if self._workday is not None and self._workday[0] == url:
            return self._workday[1]
        email = str(profile.get("email") or "")
        try:
            accounts = WorkdayAccounts(url, email, KeychainCredentials(), lambda _: self._ask_password(email),
                                       default_password=workday_settings.password() or None)
        except RuntimeError as exc:
            self.publish(Error(f"{exc} Sign in or create the account in the browser window yourself."))
            return None
        self._workday = (url, accounts)
        return accounts

    def _account_steps(self, accounts, page, result, fill):
        """Clear Workday's Apply, sign-in and sign-up pages, filling again after each one that moved."""
        outcomes = list(result.outcomes)
        said = False
        for _ in range(_ACCOUNT_STEPS):
            if accounts is None or not result.gate or result.error or result.submits or self._cancel:
                break
            step = accounts.step(page, result.gate)
            said = bool(step.message) and not step.progressed  # The page still needs the user; the message says how.
            if step.message:
                self.publish(Status(step.message, "note" if step.progressed else "blocked"))
            if not step.progressed:
                break
            result = fill(False)
            outcomes += result.outcomes
        if result.gate and accounts is not None and not said:
            self.publish(Status(_GATE_HELP.get(result.gate) or _gate_text(result.gate), "blocked"))
        result.outcomes = outcomes
        return result

    def _ask_password(self, email: str) -> str:
        """The existing account's password, asked on the question card. Never stored as a form answer."""
        import uuid

        question = Ask("workday_password", "Workday account",
                       f"An account for {email} already exists on this Workday site, and this computer does not have "
                       "its password. Enter it, or skip to sign in yourself in the browser window.",
                       "password", [], False, question_id=uuid.uuid4().hex)
        answer = self._wait(question)
        return "" if answer is None else answer.value

    def _finish(self, done: Done) -> None:
        with self._lock:
            self._phase, self._asking = Phase.IDLE, None
            self._last_status = done.status
        self.publish(done)

    def _set_watching(self, active: bool) -> None:
        with self._lock:
            self._watching = active
        self.publish(Watch(active))

    def _start_watch(self, page):
        """Watch a blocked page so filling picks up once the user fixes it. None if the page cannot be watched."""
        from pocket_agent.ui.watch import PageWatcher

        if page is None or page.is_closed():
            return None
        try:
            watcher = PageWatcher(page)
        except Exception:  # noqa: BLE001 — Continue still works without the watch
            return None
        self._set_watching(True)
        # The watch event already puts this on the page.
        self.publish(Status("Watching the browser. Fix the page there and filling picks up by itself.", "detail"))
        return watcher

    def _watch_step(self, watcher, model: str):
        """One short wait on the watched page. A user command wins; a fixed page becomes a Continue."""
        from pocket_agent.ui.watch import WatchEnded

        try:
            return self._commands.get_nowait()
        except queue.Empty:
            pass
        try:
            reason = watcher.poll()
        except WatchEnded as ended:
            self.publish(Status(f"Stopped watching: {ended}. Click Continue on this page when it's ready."))
            return _EndWatch()
        except Exception:  # noqa: BLE001 — a page that cannot be read is left to the Continue button
            self.publish(Status("Stopped watching: the page could not be read. Click Continue on this page when it's ready."))
            return _EndWatch()
        if reason is None:
            return None
        with self._lock:
            if self._phase is not Phase.IDLE or not self._commands.empty():
                return None  # The user just started something; their command comes next.
            self._phase = Phase.FILLING
        self.publish(Status(f"Picked up: {reason}."))
        return _Resume(model)

    def _ask(self, asked: Asked) -> UserAnswer:
        import uuid

        question = Ask(
            asked.key, asked.label, asked.question, asked.kind, list(asked.options), asked.sensitive,
            question_id=uuid.uuid4().hex, can_draft=asked.suggest is not None,
            can_search=asked.search is not None,
        )
        answer = self._wait(question, asked.suggest, asked.search)
        if answer is None:
            return UserAnswer("", skip=True)
        # Sensitive answers are remembered unless the ask card's "Don't remember this" box is checked.
        if asked.sensitive:
            return UserAnswer(answer.value, always_use=answer.always_use, forget=not answer.always_use)
        return UserAnswer(answer.value, always_use=False)

    def _wait(self, question: Ask, suggest=None, search=None) -> Answer | None:
        """Show a question and wait for its answer. None when skipped, cancelled, or left for 30 minutes.
        Asking the AI for a draft is answered here, on the fill's thread, and the question keeps waiting."""
        with self._lock:
            self._phase, self._asking = Phase.ASKING, question
        self.publish(question)
        while True:
            try:
                answer = self._answers.get(timeout=30 * 60)
            except queue.Empty:
                return None
            if isinstance(answer, ChoiceSearch):
                if search is None or answer.question_id != question.question_id:
                    continue
                try:
                    options = list(search(answer.query.strip()))
                    result = ChoiceResults(question.question_id, options)
                except Exception:
                    result = ChoiceResults(question.question_id, [], "Couldn't read Workday's choices. Try again or choose in Workday.")
                self.publish(result)
                continue
            if not isinstance(answer, DraftRequest):
                break
            value, error = "", ""
            try:
                value = suggest() if suggest is not None else ""
            except DraftFailed as failed:
                error = str(failed)
            except Exception as exc:  # noqa: BLE001 — a failed draft leaves the question to the user
                error = f"The AI couldn't draft this ({type(exc).__name__}). Try again, or type your own answer."
            if not value and not error:
                error = "The AI can't draft this question."
            self.publish(Draft(question.question_id, value, error))
        if answer.skip or self._cancel:
            return None
        return answer

    def _ai_log(self, text: str) -> None:
        """Keep the full AI log as details, and tell the app in plain words when the AI starts and stops."""
        self.publish(Status(text, "detail"))
        started = re.match(r"\[AI\] Request #\d+: .* — (.+)\.$", text)
        if started:
            purpose = started.group(1)
            doing = next((words for clue, words in _AI_DOING if clue in purpose), "working")
            self.publish(Status(f"Asking the AI: {doing}…", "ai"))
        elif re.match(r"\[AI\] (Response|Request) #\d+ (received|failed)", text):
            failed = " failed" in text
            self.publish(Status("The AI couldn't help here, so you'll be asked instead." if failed else "", "ai_done"))

    def _engine_event(self, event: dict) -> None:
        if event.get("type") == "step" and event.get("heading"):
            self.publish(Status(event["heading"], "section"))
        elif event.get("type") == "activity" and event.get("action") in {"fill", "ask"} and event.get("value"):
            self.publish(Status(f"{event['label']} (from {event['source']})", "filled"))
        elif event.get("type") == "gate" and not self._quiet_gates:
            # With Workday accounts on, the account step speaks after the gate instead.
            self.publish(Status(_gate_text(event["gate"])))


def _gate_text(gate: str) -> str:
    return f"This page needs you: {gate}. Finish that step in the browser window, then click Continue."


def _done(result, run: AccountFill) -> Done:
    status = "blocked" if result.error or result.gate or result.submits else result.status
    run.status, run.unresolved = status, list(dict.fromkeys(result.unresolved))
    return Done(status, run.unresolved)


def _describe(exc: Exception) -> str:
    from pocket_agent.account.client import AccountError

    if isinstance(exc, (AccountError, ValueError)):
        return str(exc)
    return f"The fill stopped ({type(exc).__name__}). Check the browser window and try again."
