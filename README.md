# Pocket Agent

Fill job applications in Chromium using your profile and resume, ask for missing answers, and leave the browser open for your review. **You submit the application yourself.**

The filler uses rules and saved answers first. GPT or Claude can draft written responses and research salary expectations when needed. Job search, fit scoring, and an application tracker are also available.

## Final submission

- **Branch:** `main`
- **Commit:** [`79d8b57`](https://github.com/ucla-cs188-fall26/automating-job-applications/commit/79d8b570fa3004480865b052125fd68a160a706a). The commit after it only updates this README.
- **Core scenarios:** [Scenario 1, Greenhouse](#5-scenario-1-a-greenhouse-application-about-5-minutes) and [Scenario 2, Workday with account creation](#6-scenario-2-a-workday-application-with-account-creation-about-10-minutes). Video: https://youtu.be/gArMA6p0zVo

## Quick start (about 25 minutes)

These steps run the Pocket Agent app. It fills a job application in a browser window on your computer and asks you anything it can't answer. If it gets stuck, it continues on its own after you fix the problem. It never clicks Submit.

### What you need

- **macOS.** The app keeps your sign-in in the macOS Keychain.
- **Python 3.11 or newer** and **[uv](https://docs.astral.sh/uv/getting-started/installation/)**. To install uv, run `curl -LsSf https://astral.sh/uv/install.sh | sh`, then open a new terminal.
- **A Google account** to sign in.
- **Port 8000 free.** Google sign-in only returns to `http://127.0.0.1:8000`.

### 1. Install (about 3 minutes)

```bash
git clone https://github.com/ucla-cs188-fall26/automating-job-applications.git
cd automating-job-applications
uv sync --extra dev --extra accounts
uv run playwright install chromium
```

### 2. Add the project settings

These are the project's public Supabase address and publishable key. They are safe to share. Run this in the `automating-job-applications` folder:

```bash
printf 'SUPABASE_URL=%s\nSUPABASE_ANON_KEY=%s\n' \
  'https://itwafyswshzdcrsyieay.supabase.co' \
  'sb_publishable_i6yqFlAAmP1_P9DujDK8Mw_AjhiWpVw' > .env
```

### 3. Start the app

```bash
uv run pocket-agent ui
```

A tab opens at `http://127.0.0.1:8000`. Leave this terminal running.

### 4. Sign in and set up a profile (about 5 minutes)

1. Click **Continue with Google** and choose your account. If macOS asks whether Python may use the Keychain, click **Always Allow**.
2. Under **Upload once**, upload a resume PDF. To use the fictional sample applicant, upload `examples/resume.pdf` from this folder.
3. Under **Just the missing details**, fill in the fields the resume didn't cover, then click **Save missing details**. A fill can't start until the profile is complete. Made-up values are fine.

### 5. Scenario 1: a Greenhouse application (about 5 minutes)

A single-page application with no account to create.

1. Under **Apply**, paste this link, leave **AI drafting** set to **Off**, and click **Fill**:

   ```text
   https://boards.greenhouse.io/figma/jobs/6178851004
   ```

2. A Chromium window opens and fills your contact details, education, links, and resume. The app shows one live line, for example "Filling Contact Information · 5 filled".
3. When a question card appears, answer it, or click **Skip**.
4. The fill stops before Submit, and the app shows a summary such as "9 filled · 3 answered by you". Check the form in the Chromium window. **Don't submit it** unless you mean to apply.

**Optional: Ask AI for this.** Set **AI drafting** to Claude or GPT, and save your own API key and model ID in the panel that opens. Cards for written questions, such as "Why do you want to join Figma?", then show **Ask AI for this**. The draft appears in the answer box. Click **Use this answer**, edit it first, or skip it. Nothing reaches the form until you choose.

### 6. Scenario 2: a Workday application with account creation (about 10 minutes)

A multi-step application behind a Workday account.

**Before you start:**
- This creates a real account in that employer's Workday, using the email in your profile. Use your own email in **Just the missing details**, not the sample resume's made-up one, so the verification email reaches you.
- Use a posting whose address contains `myworkdayjobs.com`. A company's own domain isn't supported.

1. Under **Apply**, paste the Workday job link.
2. Tick **Sign in or create a Workday account for me**. To choose the password yourself, click **Use my own password**. Otherwise Pocket Agent makes one. Either way, it is kept in your Mac's Keychain.
3. Click **Fill**. Pocket Agent clicks **Apply** and **Apply Manually**, creates the account or signs in, and fills each step: My Information, My Experience, and the application questions.
4. **If it gets stuck** (an email to verify, a CAPTCHA, or a field Workday rejects), the app says it is watching the browser. Fix it in the Chromium window, for example by clicking the link in the verification email. About 6 seconds later the app shows "Picked up: …" and keeps filling. You don't click anything in the app.
5. Answer any question cards. The fill stops at **Review**. **Don't submit it** unless you mean to apply.

To see auto-resume on any form, click **Skip** on a required question, then answer it yourself in the Chromium window.

### If something goes wrong

| What you see | What to do |
| --- | --- |
| `Account login requires macOS Keychain` | Run `uv sync --extra dev --extra accounts` again. The `accounts` part is required. |
| `Set SUPABASE_URL and SUPABASE_ANON_KEY` | Create `.env` (step 2) in the folder you start the app from. |
| `address already in use` | Something else is using port 8000. Stop it, then start the app again. |
| Google says the app isn't verified, or access is blocked | Email the team to add your Google account, or use the terminal filler below. |
| The fill says the profile is incomplete | Finish **Just the missing details** and click **Save missing details**. |
| Workday doesn't create the account | Check the link contains `myworkdayjobs.com`, and that your profile email is real. Some Workday sites need you to finish sign-up by hand; fix it in Chromium and the fill picks up. |

### Without signing in: the terminal filler

This runs the same filler with a fictional local profile and asks its questions in the terminal. It doesn't need `.env` or Google:

```bash
uv run pocket-agent init --no-pull --yes
uv run pocket-agent fill 'https://boards.greenhouse.io/figma/jobs/6178851004' --model none --interactive
```

Type an answer at each question, or type `/skip`. If it gets stuck, fix the page in the browser and press Enter. Auto-resume is only in the app.

## Set up your profile and resume

Start with the blank [profile.example.yaml](profile.example.yaml) skeleton, fill in your facts, and save it as **`~/.pocket-agent/profile.yaml`**. The root-level `profile.yaml` in your checkout is not the profile the program reads by default.

Replace the generated sample resume at **`~/.pocket-agent/resume.pdf`** with your actual resume. The installer creates fictional Jordan Hale sample files for first-time setup.

Keep education, work history, skills, links, and work authorization in the structured profile. Use `YYYY-MM` for education and employment dates. Resume parsing supplies recognized contact details; it does not populate every structured profile field.

For facts absent from your resume, use the `personal` section:

```yaml
personal:
  address_line_1: "YOUR STREET ADDRESS"
  city: "YOUR CITY"
  region: "YOUR STATE OR REGION"
  postal_code: "YOUR POSTAL CODE"
  country: "YOUR COUNTRY"
```

Put reusable application answers under `form_answers`. Sensitive answers require `always_use: true`. Answers are matched to a site's options by meaning, so "Not a veteran" fills "I am not a protected veteran"; when no single option clearly means your answer, you are asked:

```yaml
form_answers:
  how_did_you_hear: Simplify
  race: {value: "YOUR ANSWER", always_use: true}
  hispanic: {value: "YOUR ANSWER", always_use: true}
  salary_expectation: {value: "YOUR ANNUAL BASE TARGET", always_use: true}
```

Explicit demographic answers are reused. Missing demographic answers are asked directly, even when the survey is voluntary. Identity is not inferred from your resume. Other unknown optional fields may remain unchanged.

## Run the filler

### Without AI

No API key is needed:

```bash
uv run pocket-agent fill 'APPLICATION_URL' --model none --interactive
```

### With GPT

Set these in the same terminal that launches the program:

```bash
export OPENAI_API_KEY='YOUR_API_KEY'
export POCKET_AGENT_AI_MODEL='YOUR_OPENAI_MODEL_ID'
export POCKET_AGENT_AI_MAX_CALLS=3

uv run pocket-agent fill 'APPLICATION_URL' --model gpt --interactive
```

`POCKET_AGENT_AI_MODEL` must be a model ID available to your API account. Despite its name, `--model gpt` selects the provider; the environment variable selects the actual model. GPT is the default provider when `--model` is omitted.

### With Claude

```bash
export ANTHROPIC_API_KEY='YOUR_API_KEY'
export POCKET_AGENT_AI_MODEL='YOUR_CLAUDE_MODEL_ID'

uv run pocket-agent fill 'APPLICATION_URL' --model claude --interactive
```

Environment settings last for the current terminal session. Missing API credentials or a missing model ID produces a configuration error.

### Pocket Agent app

```bash
uv run --env-file .env pocket-agent ui
```

The app opens at `http://127.0.0.1:8000`. Continue with Google once, upload your resume, and answer the remaining questions. Paste an application link and click Fill. A Chromium window on your computer fills the form from your account, and questions it cannot answer appear in the app. The terminal shares the same sign-in. Choose Off, GPT, or Claude for AI drafting next to the Fill button. For GPT or Claude, paste your API key and model ID there. The key is kept in the macOS Keychain. The app needs a Supabase project. [Pocket Agent accounts](docs/MULTI_USER.md) explains the setup.

### During a run

1. The program opens the application, reads its fields, and fills known facts.
2. It uploads your resume and advances through supported Next/Continue controls.
3. Once every known field on the page is filled, missing facts prompt you, in page order, with the form's own choices: a menu, radio or tick boxes, Yes/No, or a date. Eligible written questions and salary fields can use AI.
4. After an answer, filling continues. Login, CAPTCHA, email verification, and unsupported controls may need manual browser work.
5. Review every value and submit manually.

In the app, a fill that stops for you (a sign-in page, a required question you skipped, or a step that will not advance) is watched rather than abandoned. The app says it is watching the browser. Fix the page in the Chromium window and filling picks up by itself: right away when you click Next yourself or finish a sign-in, and 6 seconds after you stop typing when you fix errors on the same step. Picking up is the same as clicking **Continue on this page**, which you can still click to go at once. **Stop watching** turns it off. Watching also ends when you start another fill, close the window, or after 30 minutes. Nothing is ever submitted for you.

In CLI interactive mode, a choice question lists the form's options by number; type a number (several, separated by commas, for "select all that apply"). Type `/skip` at a field question to leave it blank. At a recovery prompt, fix the page and press Enter to continue, or type `q` to stop.

To upload a different resume for one CLI run:

```bash
uv run pocket-agent fill 'APPLICATION_URL' --model none --interactive --resume '/absolute/path/resume.pdf'
```

## When AI is used and what it costs

| Situation | Behavior |
| --- | --- |
| Known profile or saved answer | Fill directly; no API call |
| Simple supported Yes/No question about a listed skill | Answer from profile skills; no API call |
| Missing personal fact or preference | Ask you; no paid guess |
| Required written response | Ask AI to draft from resume/profile evidence; validate before filling |
| Required salary expectation without a reusable target | Research a new-grad annual base-salary range for the role/location and use its midpoint |
| Cached response for an identical request | Reuse it and validate again; no API call |
| Invalid AI output, exhausted budget, or API failure | Fall back to rules and user input |

Salary research requires provider-hosted web search support. The log shows the proposed amount, currency, range, and source links. Missing citations, old evidence, unclear context, or unsupported options cause a fallback to your input. A saved salary target avoids this research call.

**The default limit is 3 API requests per CLI fill run**, shared by writing and salary research. The app applies this limit separately to each Fill or Continue. Lower it before launching:

```bash
export POCKET_AGENT_AI_MAX_CALLS=1
```

The program stops further paid attempts after an API failure. The limit counts requests, not dollars; token usage and hosted searches affect the price. Use `--model none` to disable AI entirely.

Identical requests are cached locally for 24 hours. The key includes the provider, model, complete prompt and evidence, and generation settings. Changes to those inputs invalidate the cache. Generated responses are not promoted into reusable answer memory.

### Reading AI logs

Illustrative output:

```text
[AI] Request #1: gpt / YOUR_MODEL_ID — answer generation.
[AI] Response #1 received in 1.2s; checking whether it can be used.
[AI] Reusing cached response; no API request.
[AI] Requests attempted: 1; responses received: 1; completed: 1; failed: 0; cached: 1; skipped: 0.
```

Logs appear in the terminal or the app. A received response does not mean its answer was accepted or filled. Summary counts measure actual request attempts, not rule matches.

## Unattended mode

```bash
uv run pocket-agent fill 'APPLICATION_URL' --model gpt --unattended
```

This mode uses rules, saved answers, and eligible AI responses without terminal questions. Unresolved fields or browser gates stop progress. The browser stays open until you close it; add `--close-on-finish` to exit automatically, or `--headless` to run without a window.

Read `~/.pocket-agent/last-fill-report.json` for status, current step, unresolved questions, validation errors, and AI request counts:

| Status | Meaning |
| --- | --- |
| `review` | A review step was recognized with no known blockers |
| `blocked` | A gate, missing required answer, validation error, or execution error remains |
| `stopped` | Review was not established |

An unknown current step does not establish completion. Unattended exit codes are `0` for review, `2` for an incomplete run without an execution error, and `1` for an execution error or detected submission. Use `--interactive` to override a saved unattended setting.

## Workday accounts on macOS

General filling accepts application URLs from different platforms; support depends on their controls and layout. Workday has an additional opt-in account adapter:

```bash
uv sync --extra dev --extra accounts
uv run pocket-agent fill 'WORKDAY_JOB_URL' --model none --interactive --workday-accounts
```

In the app (`pocket-agent ui`), paste a Workday link and tick **Sign in or create a Workday account for me** under the link box. The setting is kept in this computer's `config.yaml`. Then Fill clicks Apply and Apply Manually, signs in or creates the account, and keeps filling. When an account already exists and this computer has no password for it, the question card asks for it in a hidden field. That password is saved to Keychain only after Workday accepts it, and is never saved as an answer.

It supports recognized employer URLs on `myworkdayjobs.com` and recruiting paths on `myworkdaysite.com`. It can create/sign into accounts using the resume/profile email and macOS Keychain credentials. Recognized registration consent is checked automatically. New accounts use, in order: `POCKET_AGENT_ACCOUNT_PASSWORD`, the password you saved with **Use my own password** in the app (kept in macOS Keychain, never in your profile), or a password generated for that account. The app and the terminal share the saved password. No plaintext credential fallback is used.

CAPTCHA, email verification, MFA, SSO, and unsupported account layouts can require manual work. Custom domains are unsupported by the account adapter. Workday account/navigation tests use simulated forms; complete live signup compatibility is not established.

## Find jobs and track applications

These commands are separate from filling. Default feeds are Simplify's new-grad and Summer 2027 internship lists; Greenhouse and Lever boards are optional sources.

```bash
uv run pocket-agent fetch
uv run pocket-agent search software --location Austin
uv run pocket-agent job JOB_ID
uv run pocket-agent score JOB_ID
uv run pocket-agent track add --job-id JOB_ID --status saved
uv run pocket-agent track update --job-id JOB_ID --status applied
uv run pocket-agent track list
uv run pocket-agent track export applications.csv
```

Filling does not automatically mark a job as applied. Update the tracker after you submit.

## Data and privacy

The default data directory is `~/.pocket-agent/`; `POCKET_AGENT_HOME` overrides it.

| File | Purpose |
| --- | --- |
| `profile.yaml` | Applicant facts and reusable answers |
| `resume.pdf` | Default resume upload |
| `config.yaml` | Configuration, including CLI unattended/resume settings |
| `forms.sqlite` | Saved answers and learned field labels |
| `ai-cache.sqlite` | Cached AI response text and source URLs; may contain applicant data |
| `tracker.db` | Jobs and application statuses |
| `ui-settings.json` | Desk provider and browser settings |
| `last-fill-report.json` | Most recent unattended CLI report |

AI requests send question wording, relevant resume/profile evidence, and page context to the selected provider. API keys come from environment variables. `[AI]` request logs omit prompts and credentials; CLI fill summaries can print filled values. Form filling and resume uploads send applicant data to the employer's site.

Keep real profiles, resumes, reports, caches, and credentials out of Git. The bundled example applicant is fictional.

## Development and limitations

```bash
uv run pytest
uv run pocket-agent eval --suite smoke --backend mock --fail-under 1
uv run pocket-agent eval-forms --suite easy --model none --out form-eval.json
```

Focused hosted-AI and cost-control tests:

```bash
uv run pytest tests/test_ai_costs.py tests/test_cloud_forms.py tests/test_ai_answers.py tests/test_salary.py
```

Provider tests use mocked responses; passing them does not prove live API or employer-site compatibility. Current recovery tests include unresolved cases around invalid-answer retries and login/verification detection.

Browser navigation uses regular Python/Playwright code. AI answers questions; it does not plan arbitrary browser actions or repair unsupported widgets. Always inspect generated prose and final field values.

Older local-model chat, evaluation, training, snapshot, and MCP commands remain in the repository. Run `uv run pocket-agent --help` for the command inventory. Build history is in [docs/JOURNEY.md](docs/JOURNEY.md).

## License

[MIT](LICENSE). Hosted model/API usage is billed separately by the provider.

## Accounts

Profiles, resumes, answers, and fill history live in a Supabase account, and the app runs on your own computer. Start it with `pocket-agent ui`. `pocket-agent fill URL --account --model none` runs the same account fill from the terminal with the same sign-in. See [Pocket Agent accounts](docs/MULTI_USER.md) and the [Google setup guide](docs/GOOGLE_SIGN_IN.md). Plain `pocket-agent fill URL` still uses your local files.
