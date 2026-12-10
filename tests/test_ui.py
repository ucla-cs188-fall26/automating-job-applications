"""The local app: loopback guards, the shared Keychain session, account API, and the Desk fill protocol."""
from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from account_fakes import EMAIL, USER, FakeAccount, install, ready_profile
from pocket_agent.forms.engine import FieldOutcome, FormRun, activity_source, review_counts
from pocket_agent.forms.memory import MemoryEntry
from pocket_agent.ui import app as ui
from pocket_agent.ui import desk as desk_module

BASE = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000/ws"
SAME = {"Origin": BASE}
PROFILE = {"name": "Example Person", "education": [{"school": "Example University", "degree": "BS"}],
           "citizenship": {"authorized_to_work": ["US"], "requires_sponsorship": False},
           "skills": ["Python"], "preferences": {"roles": ["Engineer"]}}


class FakeContext:
    browser = SimpleNamespace(is_connected=lambda: True)

    def new_page(self):
        return SimpleNamespace(is_closed=lambda: False)


def make_client(monkeypatch, tmp_path, *, signed_in=True, profile=None):
    monkeypatch.setenv("POCKET_AGENT_HOME", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "https://project.test")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test")
    state, ring = install(monkeypatch.setattr, signed_in=signed_in, profile=profile)
    monkeypatch.setattr(ui, "extract_resume", lambda _, **__: {"profile": {"name": "Resume Person", "skills": ["Python"]},
        "warnings": [], "extracted_fields": ["name", "skills.0"], "parser": "pypdf + Ollama"})
    client = TestClient(ui.create_app(port=8000, launch=lambda _: FakeContext()), base_url=BASE, headers=SAME)
    client.state, client.ring = state, ring
    return client


@pytest.fixture
def client(monkeypatch, tmp_path):
    with make_client(monkeypatch, tmp_path) as test:
        test.bearer = {"Authorization": "Bearer " + test.post("/api/session").json()["access_token"]}
        yield test


def test_review_counts_keep_asks_out_of_the_filled_total() -> None:
    outcomes = [
        FieldOutcome("Email", "contact", 0, "email", "fill", "a@example.com", False, True),
        FieldOutcome("Salary", "questions", 0, "salary_expectation", "ask", "80000", True, False),
        FieldOutcome("Cover letter", "questions", 0, "cover_letter", "skip", "", False, False),
    ]
    assert review_counts(outcomes) == {"filled": 1, "asked": 1, "skipped": 1}


def test_activity_source_labels() -> None:
    memory = type("M", (), {})()
    memory.get = lambda key: MemoryEntry(key, "x", False, False, "resume") if key == "email" else None
    filled = FieldOutcome("Email", "", 0, "email", "fill", "x", False, True, False)
    modeled = FieldOutcome("City", "", 0, "city", "fill", "Austin", False, True, True)
    asked = FieldOutcome("Salary", "", 0, "salary_expectation", "ask", "1", True, False, False)
    assert activity_source(memory, filled) == "resume"  # type: ignore[arg-type]
    assert activity_source(memory, modeled) == "model"  # type: ignore[arg-type]
    assert activity_source(memory, asked) == "answer"  # type: ignore[arg-type]


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1:9999", "attacker.test:8000", ""])
def test_other_host_names_are_rejected(client, host):
    # A DNS-rebinding page reaches 127.0.0.1 under its own name, so Host is the only tell.
    assert client.get("/", headers={"Host": host}).status_code == 403
    assert client.post("/api/session", headers={"Host": host, "Origin": "http://" + host}).status_code == 403
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(WS, headers={"Host": host, "Origin": "http://" + host}):
            pass
    assert closed.value.code == 1008


def test_localhost_name_is_accepted(client):
    assert client.get("/", headers={"Host": "localhost:8000"}).status_code == 200


@pytest.mark.parametrize("origin", ["https://evil.example", "http://127.0.0.1:9999", "null", None])
def test_cross_site_websocket_is_rejected(client, origin):
    headers = {"Origin": origin} if origin else {}
    if origin is None:
        client.headers.pop("Origin")
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(WS, headers=headers):
            pass
    assert closed.value.code == 1008


def test_session_and_writes_require_same_origin(client):
    client.headers.pop("Origin")
    assert client.post("/api/session").status_code == 403
    assert client.post("/api/session", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/session", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post("/api/session", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert client.post("/api/auth/logout", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.delete("/api/account", headers={**client.bearer, "Origin": "https://evil.example"}).status_code == 403
    assert client.state.logouts == 0 and client.state.wiped is False


def test_exchange_saves_the_refresh_token_to_keychain_and_never_returns_it(monkeypatch, tmp_path):
    with make_client(monkeypatch, tmp_path, signed_in=False) as client:
        assert client.post("/api/session").status_code == 401
        response = client.post("/api/auth/google/exchange", json={"code": "one-time-code", "verifier": "v" * 43})
        assert response.status_code == 200
        body = response.json()
        assert set(body) == {"access_token", "expires_in", "email"} and body["email"] == EMAIL
        assert "refresh" not in response.text
        assert client.ring.entries["refresh"] in client.state.refresh
        assert "supabase_url: https://project.test" in (tmp_path / "config.yaml").read_text()
        assert client.get("/api/account", headers={"Authorization": "Bearer " + body["access_token"]}).status_code == 200


def test_reload_restores_the_session_from_keychain(client):
    first = client.ring.entries["refresh"]
    restored = client.post("/api/session")
    assert restored.status_code == 200
    assert set(restored.json()) == {"access_token"}
    assert client.ring.entries["refresh"] != first  # Supabase rotates refresh tokens on every use.
    headers = {"Authorization": "Bearer " + restored.json()["access_token"]}
    assert client.get("/api/account", headers=headers).json()["user"]["email"] == EMAIL


def test_sign_out_revokes_and_clears_keychain(client):
    assert client.post("/api/auth/logout").json() == {"ok": True}
    assert client.state.logouts == 1
    assert client.ring.entries == {}
    assert client.post("/api/session").status_code == 401


def test_google_start_returns_to_this_origin(client):
    response = client.post("/api/auth/google/start", json={"challenge": "a" * 43, "state": "b" * 43})
    redirect = parse_qs(urlsplit(response.json()["url"]).query)["redirect_to"]
    assert redirect == [BASE + "/auth/callback?pa_state=" + "b" * 43]
    assert "Continue with Google" in client.get("/auth/callback").text
    assert client.post("/api/auth/google/start", json={"challenge": "bad", "state": "bad"}).status_code == 422
    assert client.post("/api/auth/google/exchange", json={"code": "one-time-code", "verifier": "bad"}).status_code == 422


def test_account_api_requires_a_verified_bearer(client):
    assert client.get("/api/account").status_code == 401
    response = client.get("/api/account", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401 and "secret" not in response.text
    assert client.get("/api/account", headers=client.bearer).json()["user"]["id"] == USER


@pytest.mark.parametrize("path", ["login", "signup", "verify", "link", "code"])
def test_password_and_email_sign_in_endpoints_are_gone(client, path):
    # Password sign-up with auto-confirmed email let anyone pre-register someone else's address
    # and inherit their later Google sign-in through Supabase identity linking.
    assert client.post("/api/auth/" + path, json={"email": "test@example.com", "password": "x"}).status_code in {404, 405}
    assert "/api/auth/" + path not in client.get("/app.js").text


def test_old_local_desk_endpoints_are_gone(client):
    for path in ("/api/settings", "/api/memory", "/api/profile", "/api/resume", "/docs", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_safe_diagnostic_reaches_browser(client, monkeypatch):
    from pocket_agent.account.client import AccountError

    def fail(self, code, verifier):
        raise AccountError("secret upstream response", 500, reason="auth_service_error")
    monkeypatch.setattr(FakeAccount, "exchange_oauth_code", fail)
    response = client.post("/api/auth/google/exchange", json={"code": "one-time-code", "verifier": "v" * 43})
    assert response.status_code == 502
    assert "Authentication logs" in response.json()["detail"] and "secret" not in response.text
    for path in ("/favicon.ico", "/logo.png"):
        logo = client.get(path)
        assert logo.status_code == 200 and logo.headers["content-type"] == "image/png" and logo.content.startswith(b"\x89PNG")


def test_restore_session_shows_a_keychain_error_and_stays_quiet_when_signed_out():
    """A 503 from POST /api/session is a setup failure. A 401 is just signed out."""
    import json
    from playwright.sync_api import sync_playwright

    root = Path(__file__).resolve().parents[1] / "src" / "pocket_agent" / "ui" / "static"
    html = (root / "index.html").read_text(encoding="utf-8").replace('<script defer src="/app.js"></script>', "")
    html = html.replace("<head>", '<head><base href="http://127.0.0.1:8000/">', 1)
    script = (root / "app.js").read_text(encoding="utf-8")
    page_html = html.replace(
        "</body>",
        "<script>window.__sessions=[]; const _fetch=window.fetch; window.fetch=async function(url, options){"
        " const response=await _fetch(url, options);"
        " if (String(url).includes('/api/session')) window.__sessions.push(response.status);"
        " return response;};</script><script>" + script + "</script></body>",
    )
    keychain = "Account login requires macOS Keychain. Install pocket-agent[accounts]."

    def fulfill(status, detail):
        def handle(route):
            if route.request.method == "POST" and route.request.url.endswith("/api/session"):
                route.fulfill(status=status, content_type="application/json", body=json.dumps({"detail": detail}))
            else:
                route.fulfill(status=404, body="", content_type="text/plain")
        return handle

    def open_page(browser, status, detail):
        page = browser.new_page()
        page.route("**/*", fulfill(status, detail))
        page.set_content(page_html)
        page.wait_for_function("() => window.__sessions.length > 0")
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        return page

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            broken = open_page(browser, 503, keychain)
            assert broken.locator("#notice").inner_text() == keychain
            assert broken.locator("#notice").get_attribute("data-error") == "true"
            assert broken.locator("#auth").is_visible()
            assert broken.locator("#workspace").is_hidden()
            signed_out = open_page(browser, 401, "Sign in to continue.")
            assert signed_out.locator("#notice").inner_text() == ""
            assert signed_out.locator("#auth").is_visible()
            assert signed_out.locator("#workspace").is_hidden()
        finally:
            browser.close()


def test_pages_do_not_cache_or_expose_tokens(client):
    page = client.get("/")
    assert page.headers["Cache-Control"] == "no-store"
    policy = page.headers["Content-Security-Policy"]
    assert "script-src 'self';" in policy and "frame-ancestors 'none'" in policy and "ws://127.0.0.1:8000" in policy
    assert "click Submit yourself" in page.text and "terminal" not in page.text
    assert 'id="googleLogin"' in page.text and 'id="fill"' in page.text and "<script>" not in page.text
    script = client.get("/app.js").text
    assert "innerHTML" not in script
    assert script.count("localStorage.setItem(") == 1 and "localStorage.setItem('pocketAI'" in script


def test_profile_conflicts_and_validation(client):
    response = client.put("/api/account/profile", headers=client.bearer, json={"data": deepcopy(PROFILE), "expected_revision": 0})
    assert response.status_code == 200 and response.json()["revision"] == 1
    assert client.put("/api/account/profile", headers=client.bearer, json={"data": deepcopy(PROFILE), "expected_revision": 0}).status_code == 409
    for name, value in [("skills", 7), ("preferences", []), ("location", []), ("experience", ["bad"]), ("form_answers", {})]:
        data = deepcopy(PROFILE)
        data[name] = value
        assert client.put("/api/account/profile", headers=client.bearer, json={"data": data, "expected_revision": 1}).status_code == 422
    for path in (f"{uuid4()}/{uuid4()}.pdf", f"{USER}/../other.pdf", f"{USER}/resume.pdf", f"{USER}/{uuid4()}.pdf/extra", 42):
        data = {**PROFILE, "resume_object": path}
        assert client.put("/api/account/profile", headers=client.bearer, json={"data": data, "expected_revision": 1}).status_code == 422
    data = {**PROFILE, "resume_object": f"{USER}/{uuid4()}.pdf"}
    assert client.put("/api/account/profile", headers=client.bearer, json={"data": data, "expected_revision": 1}).status_code == 200


def test_resume_upload_limits_and_first_upload_draft(client):
    files = lambda content: {"file": ("resume.pdf", content, "application/pdf")}
    assert client.post("/api/account/resume", headers=client.bearer, files=files(b"not a pdf")).status_code == 422
    assert client.post("/api/account/resume", headers=client.bearer, files=files(b"%PDF-" + b"x" * ui.MAX_RESUME)).status_code == 413
    response = client.post("/api/account/resume", headers=client.bearer, files=files(b"%PDF-fictional"))
    data = response.json()
    assert data["profile"]["revision"] == 1 and data["profile"]["data"]["name"] == "Resume Person"
    assert data["profile"]["data"]["resume_object"] == data["object_path"] and data["object_path"].startswith(USER + "/")
    assert "citizenship.requires_sponsorship" in data["missing_fields"]
    conflict = client.post("/api/account/resume", headers=client.bearer, data={"expected_revision": "7"}, files=files(b"%PDF-x"))
    assert conflict.status_code == 409


def test_replacing_resume_deletes_the_old_pdf_and_failed_save_deletes_the_new_one(client):
    old = f"{USER}/{uuid4()}.pdf"
    client.state.profile = {"data": {"name": "Resume Person", "resume_object": old}, "revision": 3}
    files = {"file": ("resume.pdf", b"%PDF-new", "application/pdf")}
    assert client.post("/api/account/resume", headers=client.bearer, data={"expected_revision": "3"}, files=files).status_code == 200
    assert client.state.deleted_resumes == [old]
    client.state.fail_save = True
    assert client.post("/api/account/resume", headers=client.bearer, data={"expected_revision": "4"}, files=files).status_code == 409
    assert len(client.state.deleted_resumes) == 2 and client.state.deleted_resumes[1].startswith(USER + "/")


def test_answers_require_known_keys_and_are_always_reused(client):
    assert client.put("/api/account/answers/not_a_key", headers=client.bearer, json={"value": "x"}).status_code == 422
    assert client.put("/api/account/answers/gender", headers=client.bearer, json={"value": "Prefer not to say", "label": "Gender"}).status_code == 200
    assert client.state.saved_answers[-1] == ("gender", "decline", True, "Gender")
    assert client.put("/api/account/answers/gender", headers=client.bearer, json={"value": "x", "always_use": False}).status_code == 422
    client.state.answers.append({"key": "learned_key", "value": "old", "label": "Learned"})
    assert client.put("/api/account/answers/learned_key", headers=client.bearer, json={"value": "new"}).status_code == 200
    assert client.delete("/api/account/answers/learned_key", headers=client.bearer).status_code == 200
    # A cleared learned q.* answer can be typed again even after it leaves the snapshot.
    assert client.put("/api/account/answers/q.abcdef123456", headers=client.bearer, json={"value": "again", "label": "Explain your answer"}).status_code == 200


def test_delete_my_data_requires_sign_in(client):
    assert client.delete("/api/account").status_code == 401
    assert client.delete("/api/account", headers=client.bearer).json() == {"ok": True}
    assert client.state.wiped is True


def scripted_fill(asks, seen):
    """Stands in for the engine: asks each question, stores answers the way the engine does, reaches Review."""

    def fill_form(page, url, memory, resume, ask, decider, **options):
        seen.append({"url": url, "resume": resume.read_bytes()[:5], "env": dict(os.environ), "options": options})
        for asked in asks:
            answer = ask(asked)
            if not answer.skip:
                memory.put(asked.key, answer.value, always_use=answer.always_use, sensitive=asked.sensitive,
                           source="answer", label=asked.label)
        return FormRun(url=url, status="review")

    return fill_form


def receive_until(socket, kind):
    events = []
    while not events or events[-1]["type"] != kind:
        events.append(socket.receive_json())
    return events


def test_desk_fill_asks_inline_syncs_answers_and_records_the_run(monkeypatch, tmp_path):
    from pocket_agent.forms.engine import Asked

    seen = []
    asks = [Asked("referrer_name", "Referrer name", "Who referred you?"),
            Asked("gender", "Gender", "Gender?", kind="dropdown", options=("Woman", "Man"), sensitive=True)]
    monkeypatch.setattr(desk_module, "fill_form", scripted_fill(asks, seen))
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        env_before = dict(os.environ)
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "answer", "value": "early"})
            assert socket.receive_json() == {"type": "error", "message": "No question is waiting."}
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply", "model": "none"})
            ask = receive_until(socket, "ask")[-1]
            assert ask.pop("question_id")
            assert ask == {"type": "ask", "key": "referrer_name", "label": "Referrer name", "question": "Who referred you?",
                           "kind": "text", "options": [], "sensitive": False, "can_draft": False, "can_search": False}

            socket.send_json({"type": "start", "url": "https://jobs.example.test/other"})
            assert socket.receive_json()["message"].startswith("A fill is already running")
            with client.websocket_connect(WS) as reloaded:
                again = receive_until(reloaded, "ask")[-1]
                again.pop("question_id")
                assert again == ask  # A reloaded tab sees the open question.

            socket.send_json({"type": "answer", "value": "Sam Rivera"})
            sensitive = receive_until(socket, "ask")[-1]
            assert sensitive["sensitive"] is True and sensitive["options"] == ["Woman", "Man"]
            socket.send_json({"type": "answer", "value": "Woman"})
            assert receive_until(socket, "done")[-1] == {"type": "done", "status": "review", "unresolved": []}
        assert dict(os.environ) == env_before
    assert seen[0]["env"] == env_before  # The fill ran without moving POCKET_AGENT_HOME for the server.
    assert seen[0]["resume"] == b"%PDF-" and seen[0]["options"]["navigate"] is True
    assert [r[1:3] for r in client.state.records] == [("https://jobs.example.test/apply", "review")]
    # This client left always_use off, which is the opt-out. The answer is not uploaded.
    assert sorted(client.state.saved_answers) == [("referrer_name", "Sam Rivera", False, "referrer name")]


def test_desk_rejects_bad_input_and_reports_account_errors_as_done(monkeypatch, tmp_path):
    monkeypatch.setattr(desk_module, "fill_form", scripted_fill([], []))
    with make_client(monkeypatch, tmp_path, profile=None) as client:
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "launch-missiles"})
            assert socket.receive_json() == {"type": "error", "message": "Unknown message."}
            socket.send_json({"type": "start", "url": "http://jobs.example.test/apply"})
            events = receive_until(socket, "done")
            assert events[-2] == {"type": "error", "message": "Account fills require an HTTPS job application URL."}
            assert events[-1]["status"] == "stopped"
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply"})
            events = receive_until(socket, "done")
            assert "Upload your resume" in events[-2]["message"]
        assert client.state.records == []


def test_cli_account_fill_runs_through_the_shared_lifecycle(monkeypatch, tmp_path):
    from pocket_agent import cli

    monkeypatch.setenv("POCKET_AGENT_HOME", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "https://project.test")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test")
    state, _ = install(monkeypatch.setattr, signed_in=True, profile=ready_profile())
    env_before, seen = dict(os.environ), []

    def fill(args, home, account):
        seen.append(home)
        assert home != tmp_path and (home.stat().st_mode & 0o777) == 0o700
        assert account.resume.read_bytes().startswith(b"%PDF-") and (home / "profile.yaml").exists()
        assert dict(os.environ) == env_before
        account.status, account.unresolved = "review", ["Start date"]
        return 0

    monkeypatch.setattr(cli, "_fill", fill)
    assert cli.main(["fill", "https://jobs.example.test/apply", "--account", "--model", "none"]) == 0
    assert not seen[0].exists()
    assert [r[1:] for r in state.records] == [("https://jobs.example.test/apply", "review", ["Start date"])]
    assert (tmp_path / "account-session.lock").exists()  # The Keychain lock stayed in the real home.


def test_ai_keys_are_saved_to_keychain_and_never_returned(client, monkeypatch, tmp_path):
    from pocket_agent.forms.cloud import CloudBackend
    from pocket_agent.ai_settings import model

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("POCKET_AGENT_AI_MODEL", raising=False)
    assert client.get("/api/ai").json()["gpt"] == {"key_saved": False, "key_from_env": False, "model": "", "model_from_env": False}
    saved = client.put("/api/ai/gpt", json={"api_key": "sk-test-0123456789", "model": "provider-model-1"})
    assert saved.status_code == 200 and "sk-test" not in saved.text
    assert saved.json()["gpt"]["key_saved"] is True and saved.json()["gpt"]["model"] == "provider-model-1"
    assert client.ring.entries["gpt"] == "sk-test-0123456789"
    assert "sk-test" not in (tmp_path / "config.yaml").read_text()
    # The terminal and the Desk read the same settings.
    assert CloudBackend("gpt").key == "sk-test-0123456789" and model("gpt") == "provider-model-1"
    # Saving without a key keeps the stored one.
    assert client.put("/api/ai/gpt", json={"model": "provider-model-2"}).json()["gpt"]["key_saved"] is True
    assert client.put("/api/ai/gpt", json={"api_key": "short", "model": "m"}).status_code == 422
    assert client.put("/api/ai/mistral", json={"model": "m"}).status_code == 422
    assert client.put("/api/ai/builtin", json={"api_key": "AIza-test-0123456789", "model": "m"}).status_code == 422  # Its key lives in Supabase.
    assert client.put("/api/ai/gemini", json={"api_key": "AIza-test-0123456789", "model": "gemini-model"}).json()["gemini"]["key_saved"]
    assert client.put("/api/ai/gpt", json={"api_key": "sk-evil-0123456789", "model": "m"},
                      headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.delete("/api/ai/gpt").json()["gpt"]["key_saved"] is False
    assert "gpt" not in client.ring.entries


def test_environment_keys_still_win(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key-0123456789")
    monkeypatch.setenv("POCKET_AGENT_AI_MODEL", "env-model")
    status = client.get("/api/ai").json()["claude"]
    assert status["key_from_env"] is True and status["model"] == "env-model" and status["model_from_env"] is True
    assert "env-key" not in client.get("/api/ai").text


def test_workday_password_goes_to_keychain_and_is_never_returned(client, monkeypatch, tmp_path):
    from pocket_agent import workday_settings

    monkeypatch.delenv(workday_settings.ENV, raising=False)
    assert client.get("/api/workday").json() == {"enabled": False, "password_saved": False, "password_from_env": False}
    assert client.put("/api/workday", json={"accounts": True}).json()["enabled"] is True
    assert client.put("/api/workday", json={"password": "short"}).status_code == 422
    assert client.put("/api/workday", json={"password": " Padded-Pass1 "}).status_code == 422
    saved = client.put("/api/workday", json={"password": "Chosen-Pass-123"})
    assert saved.status_code == 200 and "Chosen" not in saved.text
    assert saved.json() == {"enabled": True, "password_saved": True, "password_from_env": False}
    assert client.ring.entries["password"] == "Chosen-Pass-123"
    assert "Chosen" not in (tmp_path / "config.yaml").read_text() and workday_settings.enabled() is True
    # The terminal and the Desk read the same password; the environment still wins.
    assert workday_settings.password() == "Chosen-Pass-123"
    monkeypatch.setenv(workday_settings.ENV, "From-Env-Pass-1")
    assert workday_settings.password() == "From-Env-Pass-1" and client.get("/api/workday").json()["password_from_env"] is True
    assert client.put("/api/workday", json={"password": "Evil-Pass-123"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.delete("/api/workday/password").json()["password_saved"] is False
    assert "password" not in client.ring.entries
    assert client.put("/api/workday", json={"accounts": False}).json()["enabled"] is False


WORKDAY = "https://example.wd5.myworkdayjobs.com/en-US/External/job/Example/Engineer_R1"


class GatedFill:
    """The engine on a Workday posting: stops at each gate in turn, then reaches Review."""

    def __init__(self, gates):
        self.gates, self.calls = list(gates), []

    def __call__(self, page, url, memory, resume, ask, decider, **options):
        self.calls.append(options)
        if options.get("events") and self.gates:
            options["events"]({"type": "gate", "gate": self.gates[0]})
        return FormRun(url=url, gate=self.gates.pop(0)) if self.gates else FormRun(url=url, status="review")


def fake_workday(monkeypatch, steps, seen):
    """A Workday account adapter that plays the given steps and records what the Desk gave it."""
    from pocket_agent.forms import workday
    from pocket_agent.forms.workday import AccountStep

    class Accounts:
        def __init__(self, url, email, credentials, password_prompt, *, default_password=None):
            seen.append({"url": url, "email": email, "default_password": default_password})
            self.prompt = password_prompt

        def step(self, page, gate):
            action = steps.pop(0)
            if action == "ask":
                seen.append({"typed": self.prompt("Existing Workday password: ")})
                return AccountStep(True, "Signed in to Workday.")
            seen.append({"gate": gate})
            return action

    monkeypatch.setattr(workday, "WorkdayAccounts", Accounts)
    monkeypatch.setattr(workday, "KeychainCredentials", lambda: object())


def test_desk_clears_workday_apply_and_sign_in_when_turned_on(monkeypatch, tmp_path):
    from pocket_agent import workday_settings
    from pocket_agent.forms.workday import AccountStep

    seen, engine = [], GatedFill(["start", "start", "login"])
    fake_workday(monkeypatch, [AccountStep(True, "Opened the Workday application."),
                               AccountStep(True, "Opened the Workday application."), "ask"], seen)
    monkeypatch.setattr(desk_module, "fill_form", engine)
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        monkeypatch.delenv(workday_settings.ENV, raising=False)
        workday_settings.save(accounts=True, new_password="Chosen-Pass-123")
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "start", "url": WORKDAY})
            events = receive_until(socket, "ask")
            ask = events[-1]
            assert ask["kind"] == "password" and ask["key"] == "workday_password" and ask["sensitive"] is False
            assert "already exists" in ask["question"]
            socket.send_json({"type": "answer", "value": "Existing-Pass-9", "question_id": ask["question_id"]})
            events += receive_until(socket, "done")
    texts = [e.get("text", "") for e in events]
    assert texts.count("Opened the Workday application.") == 2 and "Signed in to Workday." in texts
    assert not any("This page needs you" in text for text in texts)  # The account step spoke instead.
    assert events[-1] == {"type": "done", "status": "review", "unresolved": []}
    assert seen[0] == {"url": WORKDAY, "email": ready_profile()["data"]["email"], "default_password": "Chosen-Pass-123"}
    assert {"typed": "Existing-Pass-9"} in seen
    # The first fill loads the page; the fills after each account step continue on it.
    assert [(c["navigate"], c["preserve_existing"]) for c in engine.calls] == [(True, False)] + [(False, True)] * 3
    # The password was never stored as an answer.
    assert all("Existing-Pass-9" not in str(answer) for answer in client.state.saved_answers)


def test_desk_leaves_workday_steps_to_the_user_when_off_or_stuck(monkeypatch, tmp_path):
    from pocket_agent import workday_settings
    from pocket_agent.forms.workday import AccountStep

    seen = []
    fake_workday(monkeypatch, [AccountStep(message="Complete Workday email verification in the browser, then continue here.")], seen)
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        with client.websocket_connect(WS) as socket:
            monkeypatch.setattr(desk_module, "fill_form", GatedFill(["start"]))
            socket.send_json({"type": "start", "url": WORKDAY})
            events = receive_until(socket, "done")
            assert seen == []  # Off by default.
            assert any(e.get("text", "").startswith("This page needs you: start") for e in events)
            assert events[-1]["status"] == "blocked"

            workday_settings.save(accounts=True)
            monkeypatch.setattr(desk_module, "fill_form", GatedFill(["login"]))
            socket.send_json({"type": "start", "url": WORKDAY})
            events = receive_until(socket, "done")
            texts = [e.get("text", "") for e in events]
            assert seen[-1] == {"gate": "login"} and any(t.startswith("Complete Workday email verification") for t in texts)
            assert any(e.get("kind") == "blocked" and e.get("text", "").startswith("Complete Workday email verification") for e in events)
            assert not any("This page needs you" in text for text in texts) and events[-1]["status"] == "blocked"

            monkeypatch.setattr(desk_module, "fill_form", GatedFill(["login"]))
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply"})
            events = receive_until(socket, "done")
            assert seen[-1] == {"gate": "login"}  # Not a Workday site: the adapter is not used.
            assert any(e.get("text", "").startswith("This page needs you: login") for e in events)


def fake_watcher(monkeypatch, reasons):
    """A page watcher that answers each poll from the list, then keeps waiting."""
    from pocket_agent.ui import watch

    class Watcher:
        made = 0

        def __init__(self, page):
            Watcher.made += 1

        def poll(self, wait_ms=500):
            import time
            time.sleep(0.01)
            return reasons.pop(0) if reasons else None

    monkeypatch.setattr(watch, "PageWatcher", Watcher)
    return Watcher


def test_a_blocked_fill_watches_the_page_and_picks_up_by_itself(monkeypatch, tmp_path):
    engine = GatedFill(["login"])
    monkeypatch.setattr(desk_module, "fill_form", engine)
    fake_watcher(monkeypatch, [None, None, "you moved on in the browser"])
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply", "model": "none"})
            first = receive_until(socket, "done")
            assert first[-1]["status"] == "blocked"
            events = receive_until(socket, "done")
    assert events[0] == {"type": "watch", "active": True}
    texts = [e.get("text") for e in events]
    assert "Picked up: you moved on in the browser." in texts
    assert {"type": "watch", "active": False} in events and events[-1]["status"] == "review"
    # The pick-up is a Continue: the page already open, the user's edits kept.
    assert [(c["navigate"], c["preserve_existing"]) for c in engine.calls] == [(True, False), (False, True)]
    assert [r[1:3] for r in client.state.records] == [("https://jobs.example.test/apply", "blocked"),
                                                     ("https://jobs.example.test/apply", "review")]


def test_stop_watching_and_continue_both_end_the_watch(monkeypatch, tmp_path):
    engine = GatedFill(["login", "login"])
    monkeypatch.setattr(desk_module, "fill_form", engine)
    watcher = fake_watcher(monkeypatch, [])
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply"})
            receive_until(socket, "done")
            assert receive_until(socket, "watch")[-1] == {"type": "watch", "active": True}
            assert receive_until(socket, "status")[-1]["text"].startswith("Watching the browser")
            with client.websocket_connect(WS) as reloaded:
                assert receive_until(reloaded, "watch")[-1]["active"] is True  # A reloaded tab sees the watch.
            socket.send_json({"type": "unwatch"})
            events = receive_until(socket, "status")
            assert {"type": "watch", "active": False} in events and events[-1]["text"].startswith("Stopped watching the browser")
            assert len(engine.calls) == 1  # Stopping the watch fills nothing.

            socket.send_json({"type": "continue"})  # Blocked again, so a new watch starts...
            receive_until(socket, "done")
            assert receive_until(socket, "watch")[-1]["active"] is True and watcher.made == 2
            receive_until(socket, "status")
            socket.send_json({"type": "continue"})  # ...and Continue ends it and fills.
            events = receive_until(socket, "done")
            assert events[0] == {"type": "watch", "active": False} and events[-1]["status"] == "review"
    assert len(engine.calls) == 3


def test_fill_lines_are_tagged_so_the_app_shows_one_live_line():
    sent = []
    desk = desk_module.Desk(lambda: None)
    desk.publish = sent.append
    desk._engine_event({"type": "step", "heading": "My Information"})
    desk._engine_event({"type": "activity", "action": "fill", "label": "Email", "source": "resume", "value": "a@b.test"})
    assert [(item.kind, item.text) for item in sent] == [("section", "My Information"), ("filled", "Email (from resume)")]


def test_the_app_is_told_in_plain_words_when_the_ai_is_working():
    sent = []
    desk = desk_module.Desk(lambda: None)
    desk.publish = sent.append
    desk._ai_log("[AI] Request #1: openai / gpt-x — answer generation.")
    desk._ai_log("[AI] Response #1 received in 1.2s; checking whether it can be used.")
    desk._ai_log("[AI] Request #2: openai / gpt-x — field matching.")
    desk._ai_log("[AI] Request #2 failed (timeout); falling back to rules or user input.")
    shown = [(item.kind, item.text) for item in sent if item.kind != "detail"]
    assert shown == [("ai", "Asking the AI: drafting an answer…"), ("ai_done", ""),
                     ("ai", "Asking the AI: matching a field to your profile…"),
                     ("ai_done", "The AI couldn't help here, so you'll be asked instead.")]
    assert sum(item.kind == "detail" for item in sent) == 4  # The full log is still there for other clients.


def test_ask_ai_drafts_on_the_fill_thread_and_the_question_keeps_waiting():
    import threading
    sent = []
    desk = desk_module.Desk(lambda: None)
    desk.publish = sent.append
    question = desk_module.Ask("essay", "Why us?", "Why us?", "textarea", [], False, question_id="q1", can_draft=True)
    result = {}
    worker = threading.Thread(target=lambda: result.update(answer=desk._wait(question, lambda: "A drafted answer.")))
    worker.start()
    while desk._asking is None:
        pass
    desk.handle({"type": "draft", "question_id": "q1"})
    desk.handle({"type": "answer", "value": "A drafted answer.", "question_id": "q1"})
    worker.join(5)
    drafts = [item for item in sent if isinstance(item, desk_module.Draft)]
    assert drafts == [desk_module.Draft("q1", "A drafted answer.")]
    assert result["answer"].value == "A drafted answer."


def test_workday_choice_search_over_websocket(monkeypatch, tmp_path):
    from pocket_agent.forms.engine import Asked

    seen = []
    searches = []

    def search(query):
        searches.append(query)
        return ("LinkedIn", "LinkedIn Job Slots")

    question = Asked("source", "Source", "How did you hear about us?", kind="workday_prompt", search=search)
    monkeypatch.setattr(desk_module, "fill_form", scripted_fill([question], seen))
    with make_client(monkeypatch, tmp_path, profile=ready_profile()) as client:
        with client.websocket_connect(WS) as socket:
            socket.send_json({"type": "start", "url": "https://jobs.example.test/apply", "model": "none"})
            ask = receive_until(socket, "ask")[-1]
            assert ask["can_search"]
            socket.send_json({"type": "choice_search", "question_id": "old-question", "query": "wrong"})
            socket.send_json({"type": "choice_search", "question_id": ask["question_id"], "query": "linkedin"})
            assert socket.receive_json() == {
                "type": "choice_results", "question_id": ask["question_id"],
                "options": ["LinkedIn", "LinkedIn Job Slots"], "error": "",
            }
            socket.send_json({"type": "answer", "question_id": ask["question_id"], "value": "LinkedIn"})
            receive_until(socket, "done")
    assert searches == ["linkedin"]
    assert [answer[1] for answer in client.state.saved_answers] == ["LinkedIn"]


def test_ask_ai_is_refused_when_the_question_cannot_be_drafted():
    sent = []
    desk = desk_module.Desk(lambda: None)
    desk.publish = sent.append
    desk._asking = desk_module.Ask("gender", "Gender", "Gender?", "select", ["Female"], True, question_id="q2")
    desk.handle({"type": "draft", "question_id": "q2"})
    assert [item.message for item in sent] == ["No question here can be drafted by the AI."]
    assert desk._answers.empty()
