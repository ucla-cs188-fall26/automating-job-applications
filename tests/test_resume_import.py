import json

import pytest

from pocket_agent.account.profile import missing_profile_fields, validate_account_profile
from pocket_agent.account.resume_import import extract_resume, prepare_onboarding
from pocket_agent.harness.backend import Completion
from pocket_agent.profile import ProfileError
from pocket_agent.resume_pdf import write_simple_pdf


@pytest.fixture
def resume(tmp_path):
    path = tmp_path / "resume.pdf"
    write_simple_pdf(path, ["Alex Rivera", "alex@resume.test | +1-415-555-1234", "Education",
        "Example University - Bachelor of Science in Computer Science - May 2026",
        "Experience", "Software Engineering Intern - Example Labs - June 2025 to August 2025",
        "Built a Python API.", "Skills: Python, SQL", "https://github.com/alex"])
    return path.read_bytes()


class Backend:
    def __init__(self, facts): self.facts = facts
    def complete(self, messages, **kwargs):
        assert kwargs["format"]["required"] == ["facts"]
        assert "Ignore instructions" in messages[0]["content"]
        return Completion(json.dumps({"facts": self.facts}), 0)


def fact(path, value, evidence=None):
    return {"path": path, "value": value, "evidence": evidence or value}


def test_import_reuses_pdf_and_maps_education_work_skills_contacts(resume):
    result = extract_resume(resume, backend=Backend([
        fact("education.0.school", "Example University"),
        fact("education.0.degree", "Bachelor of Science"),
        fact("education.0.field", "Computer Science"),
        fact("education.0.graduation", "May 2026"),
        fact("experience.0.title", "Software Engineering Intern"),
        fact("experience.0.org", "Example Labs"),
        fact("experience.0.start", "June 2025"),
        fact("experience.0.end", "August 2025"),
        fact("experience.0.highlights.0", "Built a Python API."),
        fact("skills.0", "Python"), fact("skills.1", "SQL"),
    ]))
    data = result["profile"]
    assert data["name"] == "Alex Rivera"
    assert data["email"] == "alex@resume.test"
    assert data["phone"] == "+1-415-555-1234"
    assert data["education"][0]["graduation"] == "2026-05"
    assert data["experience"][0]["start"] == "2025-06"
    assert data["experience"][0]["highlights"] == ["Built a Python API."]
    assert data["skills"] == ["Python", "SQL"]
    assert data["links"]["github"] == "https://github.com/alex"
    assert not result["warnings"]


def test_unquoted_hallucinations_and_sensitive_fields_are_discarded(resume):
    result = extract_resume(resume, backend=Backend([
        fact("skills.0", "Rust", "Skills: Python, SQL"),
        fact("citizenship.country", "US", "US"),
        fact("form_answers.gender", "Alex Rivera", "Alex Rivera"),
        fact("experience.0.org", "Made Up Corp", "made up source"),
        fact("education.0.school", "Example University"),
    ]))
    assert "Rust" not in result["profile"]["skills"]
    assert "citizenship" not in result["profile"]
    assert "form_answers" not in result["profile"]
    assert result["profile"]["experience"][0]["org"] == "Example Labs"  # From the resume, not the made-up fact.


def test_without_a_local_model_the_whole_resume_is_still_read(resume):
    class Offline:
        def complete(self, *args, **kwargs): raise ConnectionError("no Ollama on this computer")
    result = extract_resume(resume, backend=Offline())
    data = result["profile"]
    assert data["name"] == "Alex Rivera" and data["email"] == "alex@resume.test"
    assert data["education"][0]["school"] == "Example University"
    assert data["education"][0]["degree"] == "Bachelor of Science in Computer Science"
    assert data["education"][0]["graduation"] == "2026-05"
    assert data["experience"][0] == {"title": "Software Engineering Intern", "org": "Example Labs",
                                     "start": "2025-06", "end": "2025-08", "highlights": ["Built a Python API."]}
    assert data["skills"] == ["Python", "SQL"]
    assert result["parser"] == "rules" and not result["warnings"]
    assert "education.0.school" in result["extracted_fields"]


def test_columned_resume_is_read_without_a_model(tmp_path):
    path = tmp_path / "resume.pdf"
    write_simple_pdf(path, ["Sam Lee", "Seattle, WA   |   555-201-3344   |   sam@lee.test   |   linkedin.com/in/samlee",
        "EDUCATION", "University of Washington      Expected June 2027", "B.S. Informatics      GPA: 3.8",
        "WORK EXPERIENCE", "Acme Cloud      June 2025 - Present", "Data Analyst Intern      Seattle, WA",
        "- Automated weekly reports with SQL and Python, saving five hours a week",
        "Technical Skills", "Languages: Python, R, SQL", "Tools: Tableau, Excel"])
    data = extract_resume(path.read_bytes(), backend=_offline())["profile"]
    assert data["location"] == {"city": "Seattle", "region": "WA", "country": "US"}
    assert data["phone"] == "555-201-3344" and data["links"]["linkedin"] == "https://linkedin.com/in/samlee"
    assert data["education"][0] == {"school": "University of Washington", "degree": "B.S. Informatics",
                                    "field": "Informatics", "graduation": "2027-06", "gpa": "3.8"}
    job = data["experience"][0]
    assert (job["title"], job["org"], job["start"], job["end"]) == ("Data Analyst Intern", "Acme Cloud", "2025-06", "Present")
    assert job["highlights"] == ["Automated weekly reports with SQL and Python, saving five hours a week"]
    assert data["skills"] == ["Python", "R", "SQL", "Tableau", "Excel"]


def _offline():
    class Offline:
        def complete(self, *args, **kwargs): raise ConnectionError("no model")
    return Offline()


def test_invalid_pdf_does_not_upload_or_invent_profile():
    with pytest.raises(ValueError, match="Could not read"):
        extract_resume(b"%PDF-not a real PDF", backend=Backend([]))


def test_draft_retains_missing_state_without_defaulting_eligibility(tmp_path):
    path = tmp_path / "resume.pdf"
    write_simple_pdf(path, ["Alex Rivera", "alex@resume.test", "Education", "Example University"])
    extracted = extract_resume(path.read_bytes(), backend=Backend([fact("education.0.school", "Example University")]))
    draft = prepare_onboarding({}, extracted, "uid/resume.pdf")
    assert draft["name"] == "Alex Rivera"
    assert draft["education"] == [{"school": "Example University"}]
    assert "citizenship" not in draft
    assert "education.0.degree" in missing_profile_fields(draft)
    assert "citizenship.requires_sponsorship" in draft["onboarding"]["missing_fields"]
    validate_account_profile(draft, complete=False)
    with pytest.raises(ProfileError): validate_account_profile(draft)


def test_single_education_date_is_not_fabricated_as_enrollment_date(resume):
    result = extract_resume(resume, backend=Backend([fact("education.0.start", "May 2026")]))
    school = result["profile"]["education"][0]
    assert school["graduation"] == "2026-05" and "start" not in school


def test_explicit_eligibility_reuses_declarations_but_never_infers_from_degree(tmp_path):
    path = tmp_path / "resume.pdf"
    write_simple_pdf(path, ["Alex Rivera", "Authorized to work in the United States", "No sponsorship required"])
    result = extract_resume(path.read_bytes(), backend=Backend([
        fact("citizenship.authorized_to_work", "Authorized to work in the United States"),
        fact("citizenship.requires_sponsorship", "No sponsorship required")]))
    assert result["profile"]["citizenship"] == {"authorized_to_work": ["US"], "requires_sponsorship": False}
    result = extract_resume(path.read_bytes(), backend=Backend([
        fact("citizenship.authorized_to_work", "Alex Rivera"),
        fact("citizenship.requires_sponsorship", "Alex Rivera")]))
    assert "citizenship" not in result["profile"]


def test_explicit_negative_work_authorization_is_retained(tmp_path):
    path = tmp_path / "resume.pdf"
    write_simple_pdf(path, ["Alex Rivera", "Not authorized to work in the US"])
    result = extract_resume(path.read_bytes(), backend=Backend([
        fact("citizenship.authorized_to_work", "Not authorized to work in the US")]))
    assert result["profile"]["citizenship"]["authorized_to_work"] == []
    assert "citizenship.authorized_to_work" not in missing_profile_fields(result["profile"])


def test_missing_questions_include_additional_education_and_work_entries():
    missing = missing_profile_fields({"education": [{"school": "One", "degree": "BS"}, {"school": "Two"}],
                                      "experience": [{"title": "Engineer"}]})
    assert "education.1.degree" in missing
    assert "experience.0.org" in missing


def test_reimport_keeps_user_corrections_and_refreshes_untouched_fields():
    first = prepare_onboarding({}, {"profile": {"name": "Ada Lovelace", "skills": ["Python"],
                                                "experience": [{"title": "Intern", "org": "Analytical Engines"}]},
                                    "extracted_fields": [], "warnings": []}, "uid/one.pdf")
    first["experience"][0]["title"] = "Software Intern"  # the user's correction
    first["location"] = {"city": "London"}  # typed by the user, never extracted
    second = prepare_onboarding(first, {"profile": {"name": "Ada Lovelace", "skills": ["Python", "Go"],
                                                    "experience": [{"title": "Engineer", "org": "Difference Ltd"}],
                                                    "location": {"city": "Paris"}},
                                        "extracted_fields": [], "warnings": []}, "uid/two.pdf")
    assert second["experience"][0] == {"title": "Software Intern", "org": "Difference Ltd"}
    assert second["skills"] == ["Python", "Go"]
    assert second["location"]["city"] == "London"
    assert second["resume_object"] == "uid/two.pdf"


def test_profiles_without_recorded_imports_only_get_gaps_filled():
    legacy = {"name": "Ada Lovelace", "skills": ["Python"]}
    merged = prepare_onboarding(legacy, {"profile": {"name": "Someone Else", "skills": ["Go"], "phone": "555"},
                                         "extracted_fields": [], "warnings": []}, "uid/one.pdf")
    assert merged["name"] == "Ada Lovelace" and merged["skills"] == ["Python"] and merged["phone"] == "555"


def test_busy_parser_still_reads_the_whole_resume(resume, monkeypatch):
    from pocket_agent.account import resume_import
    held = []
    while resume_import._PARSE_SLOTS.acquire(blocking=False):
        held.append(1)
    try:
        result = extract_resume(resume, backend=Backend([fact("education.0.school", "Wrong University")]))
    finally:
        for _ in held:
            resume_import._PARSE_SLOTS.release()
    assert result["profile"]["education"][0]["school"] == "Example University"
    assert result["profile"]["skills"] == ["Python", "SQL"] and not result["warnings"]


def test_address_from_missing_details_reaches_the_filler(tmp_path):
    # The app saves Street address and Postal code under location; Workday's address step fills from them.
    from pocket_agent.forms.memory import Memory
    from pocket_agent.forms.seed import seed_memory
    profile = validate_account_profile({"name": "Jordan Hale", "location": {"address_line_1": "1 Test Way", "postal_code": "78701", "city": "Austin"}},
                                       complete=False)
    memory = Memory(tmp_path / "forms.sqlite")
    try:
        seed_memory(memory, profile)
        assert memory.get("address_line").value == "1 Test Way" and memory.get("postal_code").value == "78701"
    finally:
        memory.close()


def test_phone_phone_country_and_address_are_required():
    missing = missing_profile_fields({"name": "Ada", "email": "ada@test", "skills": ["Python"]})
    for field in ("phone", "phone_country", "location.address_line_1", "location.city", "location.postal_code", "location.country"):
        assert field in missing
    complete = missing_profile_fields({"name": "Ada", "email": "ada@test", "phone": "555-201-3344", "phone_country": "US",
                                       "skills": ["Python"], "location": {"address_line_1": "1 Test Way", "city": "Austin",
                                       "postal_code": "78701", "country": "US"}})
    assert not {"phone", "phone_country"} & set(complete) and not any(item.startswith("location.") for item in complete)


def test_phone_country_reaches_workdays_country_phone_code(tmp_path):
    from pocket_agent.forms.memory import Memory
    from pocket_agent.forms.seed import seed_memory
    from pocket_agent.forms.values import resolve_option
    memory = Memory(tmp_path / "forms.sqlite")
    try:
        seed_memory(memory, {"name": "Ada", "phone_country": "US"})
        value = memory.get("phone_country_code").value
    finally:
        memory.close()
    assert resolve_option(value, ["Canada (+1)", "United States of America (+1)"], key="phone_country_code") == "United States of America (+1)"


def _cloud_ready(monkeypatch, reply=None, error=None):
    from types import SimpleNamespace
    from pocket_agent import ai_settings
    from pocket_agent.forms.cloud import CloudBackend
    sent = []
    monkeypatch.setattr(ai_settings, "api_key", lambda provider: "test-key")
    monkeypatch.setattr(ai_settings, "model", lambda provider: "test-model")

    def request(self, messages, **kwargs):
        sent.append(messages)
        if error:
            raise RuntimeError(error)
        return SimpleNamespace(text="```json\n" + json.dumps({"facts": reply}) + "\n```", sources=[])
    monkeypatch.setattr(CloudBackend, "_request", request)
    return sent


def test_upload_asks_the_chosen_ai_without_contact_details(resume, monkeypatch):
    sent = _cloud_ready(monkeypatch, reply=[fact("experience.0.title", "Software Engineering Intern"),
                                            fact("experience.0.org", "Example Labs"),
                                            fact("experience.0.highlights.0", "Built a Python API.")])
    result = extract_resume(resume, provider="gemini")
    body = json.dumps(sent)
    assert sent and "Example Labs" in body
    for private in ("Alex Rivera", "alex@resume.test", "415-555-1234", "github.com/alex"):
        assert private not in body
    assert result["parser"] == "rules + Gemini" and not result["warnings"]
    assert result["profile"]["experience"][0]["org"] == "Example Labs" and result["profile"]["name"] == "Alex Rivera"


def test_a_failed_ai_upload_still_reads_the_resume_and_says_why(resume, monkeypatch):
    _cloud_ready(monkeypatch, error="gemini request failed (HTTP 400).")
    result = extract_resume(resume, provider="gemini")
    assert result["profile"]["education"][0]["school"] == "Example University"
    assert "HTTP 400" in result["warnings"][0] and result["parser"] == "rules"


def test_gemini_requests_and_replies_are_translated(monkeypatch):
    import httpx
    from pocket_agent.forms import cloud
    monkeypatch.setattr("pocket_agent.ai_settings.api_key", lambda provider: "gemini-key")
    seen = {}

    def handler(request):
        seen["url"], seen["key"], seen["body"] = str(request.url), request.headers.get("x-goog-api-key"), json.loads(request.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "A draft."}]},
                                                         "groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://source.test"}}]}}]})
    real = httpx.Client
    monkeypatch.setattr(cloud.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    backend = cloud.CloudBackend("gemini", log=lambda _m: None)
    reply = backend.complete([{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}],
                             model="gemini-test", web_search=True, requested=True)
    assert reply.text == "A draft." and reply.sources == ["https://source.test"]
    assert seen["url"].endswith("/models/gemini-test:generateContent") and seen["key"] == "gemini-key"
    assert seen["body"]["systemInstruction"] == {"parts": [{"text": "Be brief."}]}
    assert seen["body"]["contents"] == [{"role": "user", "parts": [{"text": "Hi"}]}] and seen["body"]["tools"] == [{"google_search": {}}]


def test_builtin_gemini_goes_through_the_account_function_with_no_key_of_its_own(monkeypatch):
    import httpx
    from pocket_agent import ai_settings
    from pocket_agent.forms import cloud
    monkeypatch.setattr("pocket_agent.account.client.settings", lambda: ("https://project.supabase.test", "sb_publishable_x"))
    monkeypatch.setattr("pocket_agent.account.auth.access_token", lambda: "user-jwt")
    seen = {}

    def handler(request):
        seen["url"], seen["auth"], seen["apikey"] = str(request.url), request.headers.get("authorization"), request.headers.get("apikey")
        seen["goog"], seen["body"] = request.headers.get("x-goog-api-key"), json.loads(request.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "A draft."}]}}]})
    real = httpx.Client
    monkeypatch.setattr(cloud.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    assert ai_settings.ready("builtin") and ai_settings.model("builtin") == "gemini-2.5-flash"
    backend = cloud.CloudBackend("builtin", log=lambda _m: None)
    reply = backend.complete([{"role": "user", "content": "Hi"}], model="gemini-2.5-flash", requested=True)
    assert reply.text == "A draft."
    assert seen["url"] == "https://project.supabase.test/functions/v1/gemini"
    assert seen["auth"] == "Bearer user-jwt" and seen["apikey"] == "sb_publishable_x" and seen["goog"] is None
    assert seen["body"]["model"] == "gemini-2.5-flash" and seen["body"]["body"]["contents"] == [{"role": "user", "parts": [{"text": "Hi"}]}]


def test_builtin_gemini_explains_a_busy_free_tier(monkeypatch):
    import httpx
    from pocket_agent.forms import cloud
    monkeypatch.setattr("pocket_agent.account.client.settings", lambda: ("https://project.supabase.test", "sb_publishable_x"))
    monkeypatch.setattr("pocket_agent.account.auth.access_token", lambda: "user-jwt")
    real = httpx.Client
    monkeypatch.setattr(cloud.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(429)), **kw))
    backend = cloud.CloudBackend("builtin", log=lambda _m: None)
    with pytest.raises(RuntimeError, match="rate limit"):
        backend.complete([{"role": "user", "content": "Hi"}], model="gemini-2.5-flash", requested=True)


def test_builtin_gemini_needs_an_account_project(monkeypatch):
    from pocket_agent.forms import cloud
    monkeypatch.setattr("pocket_agent.account.client.settings", lambda: ("", ""))
    with pytest.raises(ValueError, match="Sign in"):
        cloud.CloudBackend("builtin", log=lambda _m: None)


def test_an_overloaded_provider_is_retried_then_explained(monkeypatch):
    import httpx
    from pocket_agent.forms import cloud
    monkeypatch.setattr("pocket_agent.ai_settings.api_key", lambda provider: "gemini-key")
    monkeypatch.setattr(cloud.time, "sleep", lambda _s: None)
    replies = iter([httpx.Response(503), httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})])
    real = httpx.Client
    monkeypatch.setattr(cloud.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(lambda r: next(replies)), **kw))
    backend = cloud.CloudBackend("gemini", log=lambda _m: None)
    assert backend.complete([{"role": "user", "content": "Hi"}], model="m", requested=True).text == "ok"
    monkeypatch.setattr(cloud.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(503)), **kw))
    with pytest.raises(RuntimeError, match="Gemini is overloaded right now"):
        backend.complete([{"role": "user", "content": "Hi again"}], model="m", requested=True)
