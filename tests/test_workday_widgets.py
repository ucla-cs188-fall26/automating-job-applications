from playwright.sync_api import sync_playwright
from pocket_agent.forms.engine import fill_form, UserAnswer
from pocket_agent.forms.memory import Memory

URL='https://example.wd5.myworkdayjobs.com/en-US/External/job/Role/apply'


def test_workday_prompt_commits_selection_state_updates_and_continue_is_clicked(tmp_path):
    memory=Memory(tmp_path/'widgets.sqlite')
    memory.put('region','California',source='profile')
    html='''<div data-automation-id=progressBarActiveStep>current step 2 of 3 My Information</div><h3>My Information</h3>
    <form onsubmit="event.preventDefault();window.advanced=true;document.body.innerHTML='<h3>Review</h3><div data-automation-id=progressBarActiveStep>current step 3 of 3 Review</div><button type=submit>Submit Application</button>'">
    <div><label for=source>How Did You Hear About Us?</label><input id=source aria-required=true data-uxi-widget-type=selectinput enterkeyhint=search aria-controls=results>
    <div id=results role=listbox></div>
    <div role=listbox aria-label="items selected" id=tokens></div></div>
    <label for=state>State</label><button type=button aria-haspopup=listbox name=countryRegion id=state aria-label="State Texas Required" onclick="document.getElementById('options').hidden=false">Texas</button>
    <div role=listbox id=options hidden><div role=option onclick="document.getElementById('state').textContent='California';this.parentElement.hidden=true">California</div></div>
    <button type=submit data-automation-id=pageFooterNextButton>Save and Continue</button></form>
    <script>
    const source = document.querySelector('#source');
    const results = document.querySelector('#results');
    let timer;
    source.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => {
            results.replaceChildren();
            if (!source.value.toLowerCase().includes('linkedin')) return;
            for (const label of ['LinkedIn', 'LinkedIn Job Slots']) {
                const row = document.createElement('div');
                row.dataset.automationId = 'promptOption';
                row.innerHTML = '<span role="radio"></span>';
                row.firstChild.textContent = label;
                row.onclick = () => {
                    document.querySelector('#tokens').textContent = label;
                    window.sourceCommitted = label;
                    source.value = '';
                    results.replaceChildren();
                };
                results.append(row);
            }
        }, 300);
    });
    source.addEventListener('keydown', event => {
        if (event.key === 'Enter') event.preventDefault();
    });
    </script>'''
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True);page=browser.new_page()
            page.route('**/*',lambda route:route.fulfill(body=html,content_type='text/html'))
            def ask(question):
                assert question.kind == 'workday_prompt'
                assert question.options == ()
                assert question.search('linkedin') == ('LinkedIn', 'LinkedIn Job Slots')
                return UserAnswer('LinkedIn')

            result=fill_form(page,URL,memory,None,ask)
            assert page.evaluate('window.sourceCommitted')=='LinkedIn'
            assert page.evaluate('window.advanced') is True
            assert result.status=='review' and not result.error
            assert result.submits==0
            browser.close()
    finally:
        memory.close()


def test_workday_asks_for_label_marked_and_late_required_questions(tmp_path):
    html = """
    <h3>Application Questions</h3>
    <div data-automation-id=progressBarActiveStep>current step 2 of 3 Application Questions</div>
    <form>
      <div data-automation-id=formField-age>
        <label for=age>Are you at least 18 years of age?<span>*</span></label>
        <button type=button id=age aria-haspopup=listbox>Select One</button>
        <div role=listbox hidden><div role=option>Yes</div><div role=option>No</div></div>
      </div>
      <div data-automation-id=formField-amount>
        <label for=amount>Desired amount</label><input id=amount>
        <div data-automation-id=errorMessage hidden>The field is required and must have a value.</div>
      </div>
      <button type=button data-automation-id=pageFooterNextButton>Save and Continue</button>
    </form>
    <script>
      const age = document.querySelector('#age');
      const choices = document.querySelector('[role=listbox]');
      age.onclick = () => choices.hidden = false;
      age.onkeydown = event => { if (event.key === 'Escape') choices.hidden = true; };
      for (const option of choices.children) option.onclick = () => {
        age.textContent = option.textContent;
        choices.hidden = true;
      };
      const amount = document.querySelector('#amount');
      const error = document.querySelector('[data-automation-id=errorMessage]');
      amount.oninput = () => error.hidden = !!amount.value;
      document.querySelector('[data-automation-id=pageFooterNextButton]').onclick = () => {
        if (!amount.value || age.textContent !== 'Yes') { error.hidden = false; return; }
        document.body.innerHTML = '<h3>Review</h3><div data-automation-id=progressBarActiveStep>current step 3 of 3 Review</div>';
      };
    </script>
    """
    memory = Memory(tmp_path / "questions.sqlite")
    asked = []

    def answer(question):
        asked.append(question.label)
        if question.label.startswith("Are you"):
            assert question.options == ("Yes", "No")
            return UserAnswer("Yes")
        return UserAnswer("100000")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.route("**/*", lambda route: route.fulfill(body=html, content_type="text/html"))
            result = fill_form(page, URL, memory, None, answer)
            assert asked == ["Are you at least 18 years of age?", "Desired amount"]
            assert result.status == "review" and not result.error and result.submits == 0
            browser.close()
    finally:
        memory.close()
