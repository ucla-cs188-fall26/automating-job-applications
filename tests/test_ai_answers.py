import json
from types import SimpleNamespace

import pytest

from pocket_agent.forms.answers import AnsweringDecider

PROFILE={'experience':[{'title':'Software Engineering Intern','highlights':['Built a React dashboard for hazard data.']}], 'skills':{'languages':['Python']},'personal':{'password':'must-never-be-sent'}}

class Backend:
    def __init__(self, output): self.output=output; self.requests=[]
    def complete(self, messages, **kwargs):
        self.requests.append(messages)
        return SimpleNamespace(text=self.output if isinstance(self.output, str) else json.dumps(self.output))


def answerer(data):
    backend=Backend(data)
    return AnsweringDecider(PROFILE,'Fictional resume',backend=backend),backend


def test_narrative_generation_has_evidence_and_does_not_include_secrets():
    a,b=answerer({'action':'answer','value':'I built a React dashboard for hazard data. I am interested in applying this experience to your visualization work.', 'kind':'compose','evidence':['profile.experience.0.highlights.0']})
    result=a.generate(label='Why are you interested in this role?',kind='textarea',options=[],job_context='Visualization role')
    assert result and result.kind=='compose'
    assert 'must-never-be-sent' not in str(b.requests)


@pytest.mark.parametrize('question',['What is your salary expectation?','Do you require visa sponsorship?','What is your citizenship?','Do you agree to these terms?'])
def test_sensitive_questions_never_call_generator(question):
    a,b=answerer({'action':'answer','value':'Yes','kind':'extract','evidence':['profile.skills.languages.0']})
    assert a.generate(label=question,kind='text',options=[],job_context='') is None
    assert not b.requests


@pytest.mark.parametrize('output',[
 {'action':'answer','value':'Expert in Rust','kind':'extract','evidence':['profile.skills.languages.0']},
 {'action':'answer','value':'Python','kind':'extract','evidence':['profile.nonexistent']},
 {'action':'answer','value':'I improved performance 90%.','kind':'compose','evidence':['profile.experience.0.highlights.0']},
 {'action':'answer','value':'Yes','kind':'extract','evidence':['profile.skills.languages.0']},
])
def test_unsupported_answers_are_rejected(output):
    a,_=answerer(output)
    assert a.generate(label='Describe your experience with Rust',kind='textarea',options=[],job_context='') is None


def test_exact_skill_yes_requires_named_skill_and_valid_option():
    a,_=answerer({'action':'answer','value':'Yes','kind':'extract','evidence':['profile.skills.languages.0']})
    assert a.generate(label='Do you have Python experience?',kind='select',options=['Yes','No'],job_context='')
    assert a.generate(label='Do you have Rust experience?',kind='select',options=['Yes','No'],job_context='') is None


def test_backend_failure_abstains():
    a,b=answerer({})
    def fail(*_,**__): raise RuntimeError('unavailable')
    b.complete=fail
    assert a.generate(label='Why this role?',kind='textarea',options=[],job_context='') is None
    assert a.last_error


def test_generated_answer_fills_form_then_continues_without_user(tmp_path):
    from playwright.sync_api import sync_playwright
    from pocket_agent.forms.engine import fill_form
    from pocket_agent.forms.memory import Memory
    a,b=answerer({'action':'answer','value':'I built a React dashboard for hazard data. This role fits my visualization experience.', 'kind':'compose','evidence':['profile.experience.0.highlights.0']})
    memory=Memory(tmp_path/'answers.sqlite')
    html='''<p id=progress>Step 1 of 2</p><h2>Questions</h2><label>Why are you interested in this role?<textarea required></textarea></label>
    <button type=button id=next>Next</button><script>document.getElementById('next').onclick=()=>{document.body.innerHTML='<p id=progress>Step 2 of 2 Review</p><button type=submit>Submit</button>'}</script>'''
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            try:
                page=browser.new_page()
                page.route('**/*',lambda route:route.fulfill(body=html,content_type='text/html'))
                def ask(_): pytest.fail('Supported written answer should be generated')
                result=fill_form(page,'https://example.test',memory,None,ask,a)
                assert result.status=='review' and result.submits==0
                assert len(result.ai_answers)==1 and result.outcomes[0].via_model
                assert memory.get('essay') is None
            finally: browser.close()
    finally: memory.close()


def test_resume_only_evidence_is_available():
    backend=Backend({'action':'answer','value':'I built a Python dashboard. This role fits that experience.','kind':'compose','evidence':['resume.lines.0']})
    a=AnsweringDecider({},'Built a Python dashboard for weather data.',backend=backend)
    assert a.generate(label='Why this role?',kind='textarea',options=[],job_context='')


def test_model_compose_action_alias_still_requires_valid_evidence():
    a,_=answerer({'action':'compose','kind':'compose','value':'I built a React dashboard.','evidence':['profile.experience.0.highlights.0']})
    assert a.generate(label='Why this role?',kind='textarea',options=[],job_context='')



def _fill_with_review(tmp_path, reply):
    """A one-question form filled the way the app fills it: the AI drafts only when the user asks."""
    from playwright.sync_api import sync_playwright
    from pocket_agent.forms.engine import fill_form
    from pocket_agent.forms.memory import Memory
    a,backend=answerer('I built a React dashboard for hazard data. This role fits my visualization experience.')
    memory=Memory(tmp_path/'answers.sqlite')
    html='''<p id=progress>Step 1 of 2</p><h2>Questions</h2><label>Why are you interested in this role?<textarea id=why required></textarea></label>
    <button type=button id=next>Next</button>'''
    asked=[]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            try:
                page=browser.new_page()
                page.route('**/*',lambda route:route.fulfill(body=html,content_type='text/html'))
                def ask(item):
                    asked.append(item)
                    return reply(item)
                result=fill_form(page,'https://example.test',memory,None,ask,a,review_drafts=True)
                return result, asked, page.input_value('#why'), backend
            finally: browser.close()
    finally: memory.close()


def test_asking_the_ai_drafts_an_answer_the_user_can_use(tmp_path):
    from pocket_agent.forms.engine import UserAnswer
    result, asked, written, _ = _fill_with_review(tmp_path, lambda item: UserAnswer(item.suggest()))
    assert len(asked)==1 and written.startswith('I built a React dashboard')
    assert len(result.ai_answers)==1 and result.outcomes[0].via_model and result.submits==0


def test_the_ai_is_not_called_unless_the_user_asks(tmp_path):
    from pocket_agent.forms.engine import UserAnswer
    (tmp_path/'own').mkdir(); (tmp_path/'edit').mkdir()
    result, asked, written, backend = _fill_with_review(tmp_path/'own', lambda _item: UserAnswer('My own words.'))
    assert asked[0].suggest is not None and not backend.requests  # Offered, never called.
    assert written=='My own words.' and not result.ai_answers and not result.outcomes[0].via_model
    # Asked, then edited: the user's words go in, and the run does not count it as the AI's.
    result, _, written, backend = _fill_with_review(tmp_path/'edit', lambda item: UserAnswer(item.suggest() + ' Edited.'))
    assert backend.requests and written.endswith('Edited.') and not result.ai_answers


def test_a_requested_draft_answers_any_question_from_the_profile():
    profile={**PROFILE,'personal':{'full_name':'Jordan Hale','email':'jordan@example.test','phone':'555-0100','password':'must-never-be-sent'},
             'education':[{'school':'UCLA','degree':'B.S. Computer Science'}],'form_answers':{'gender':'Female','notice_period':'Two weeks'}}
    backend=Backend('I graduated from UCLA with a B.S. in Computer Science.')
    a=AnsweringDecider(profile,'Fictional resume',backend=backend)
    # Questions the automatic fill would never send, such as education and availability, are drafted when asked.
    assert a.draft(label='Tell us about your education',kind='text',options=[],job_context='').startswith('I graduated')
    sent=str(backend.requests)
    assert 'UCLA' in sent and 'Two weeks' in sent and 'Jordan Hale' in sent
    for private in ('jordan@example.test','555-0100','must-never-be-sent','Female'):
        assert private not in sent


def test_a_requested_draft_is_one_of_the_forms_choices():
    from pocket_agent.forms.answers import DraftFailed
    a,_=answerer('yes.')
    assert a.draft(label='Are you willing to relocate?',kind='select',options=['Yes','No'],job_context='')=='Yes'
    a,_=answerer('Python\nGo')
    assert a.draft(label='Languages you use',kind='checkbox_group',options=['Go','Python','Rust'],job_context='')=='Python\nGo'
    a,_=answerer('Maybe later')
    with pytest.raises(DraftFailed):
        a.draft(label='Are you willing to relocate?',kind='select',options=['Yes','No'],job_context='')


def test_a_requested_draft_says_why_it_failed():
    from pocket_agent.forms.answers import DraftFailed
    class Failing:
        def complete(self, messages, **kwargs): raise RuntimeError('claude request failed (HTTP 401).')
    a=AnsweringDecider(PROFILE,'Fictional resume',backend=Failing())
    with pytest.raises(DraftFailed, match='HTTP 401'):
        a.draft(label='Why this role?',kind='textarea',options=[],job_context='')


def test_a_requested_draft_ignores_the_fills_request_budget(monkeypatch):
    from pocket_agent.forms import cloud
    monkeypatch.setattr('pocket_agent.ai_settings.api_key', lambda provider: 'test-key')
    backend=cloud.CloudBackend('claude', log=lambda _m: None, max_calls=0)
    monkeypatch.setattr(backend, '_request', lambda messages, **kw: SimpleNamespace(text='A draft.', sources=[]))
    with pytest.raises(RuntimeError):
        backend.complete([{'role':'system','content':'x'}], model='m')  # The automatic budget is spent.
    assert backend.complete([{'role':'system','content':'x'}], model='m', requested=True).text=='A draft.'
    backend.disabled=True  # An earlier automatic failure doesn't block a click either.
    assert backend.complete([{'role':'system','content':'x'}], model='m', requested=True).text=='A draft.'