<p align="center"><img src="assets/Pocket-agent-good-luck-logo.png" alt="EZ Jobs logo" width="96"></p>

# EZ Jobs

Fill job applications in Chromium using your profile and resume, ask for missing answers, and leave the browser open for your review. **You submit the application yourself.**

It fills from your profile and saved answers first. With AI on (a built-in Gemini by default, or your own Gemini, OpenAI GPT, or Claude key), it reads your resume when you upload it and drafts answers when you ask, and waits for you to approve each draft before filling it.

## System name and logo

- **Name:** Pocket Agent
- **Logo (depth assignment):** [`assets/Pocket-agent-good-luck-logo.png`](assets/Pocket-agent-good-luck-logo.png), shown at the top of this README.

## Final submission

- **Final version:** [Latest commit on main](https://github.com/ucla-cs188-fall26/automating-job-applications/commits/main/)
- **Start here:** [StubHub Greenhouse test posting](https://job-boards.eu.greenhouse.io/stubhubinc/jobs/5027626101). Greenhouse is recommended for the smoothest first test.
- [Application walkthrough](#5-test-the-application-workflow) · [Walkthrough video](https://youtu.be/vk6XbIkr-JM)

## Quick start (about 25 minutes)

These steps run the EZ Jobs app. It fills a job application in a browser window on your computer and asks you anything it can't answer. If it gets stuck, it continues on its own after you fix the problem. It never clicks Submit.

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
2. **Choose your AI.** **Gemini, built in** is already selected and needs no key, so you can skip this step. To use your own Gemini, OpenAI, or Claude key instead, pick it there. With **Off**, a built-in reader still pulls out your details.
3. Under **Upload once**, upload a resume PDF. To use the fictional sample applicant, upload `examples/resume.pdf` from this folder.
4. Under **Just the missing details**, fill in the fields the resume didn't cover, then click **Save missing details**. Each field says Required or Optional. Phone, phone country, and street address are always required. A fill can't start until the profile is complete. Made-up values are fine.

### 5. Test the application workflow

1. Under **Apply**, paste the [StubHub Greenhouse link](https://job-boards.eu.greenhouse.io/stubhubinc/jobs/5027626101) and click **Fill**. If the posting closes, try [Authentic Insurance](https://job-boards.greenhouse.io/authenticinsurance/jobs/4114318009) or [Twitch](https://job-boards.greenhouse.io/twitch/jobs/8906750002). Greenhouse uses a single form and needs no employer account.
2. Watch EZ Jobs fill the application in Chromium. Answer any question cards. For written questions, **Ask AI for this** can draft an answer for you to edit or approve.
3. When filling stops, review the form in Chromium. Leave it unsubmitted for the demo.

**Optional Workday test** (If Workday shows **Errors Found** or stops advancing, resolve the flagged fields directly in Chromium.)

Try [Intuitive](https://intuitive.wd1.myworkdayjobs.com/en-US/irtc_careers/job/Huntsville%2C-AL/Software-Engineer_2627-172), [Everfox](https://evergreenix.wd1.myworkdayjobs.com/external-careers2/job/USA_TX_Richardson/Software-Engineer-I_JR500763), or [Nike](https://nike.wd1.myworkdayjobs.com/nke/job/Beaverton-Oregon/Software-Engineer-I_R-97294). If a posting closes, use another active Workday posting.

Paste the Workday link into **Apply**, tick **Sign in or create a Workday account for me**, and click **Fill**. This may create a real employer account, so use an email you can verify. Complete email verification, CAPTCHA, and any required corrections in Chromium. If filling does not resume automatically, click **Continue on this page** after resolving the issue. Leave the application unsubmitted at Review.

### If something goes wrong

| What you see | What to do |
| --- | --- |
| `Account login requires macOS Keychain` | Run `uv sync --extra dev --extra accounts` again. The `accounts` part is required. |
| `Set SUPABASE_URL and SUPABASE_ANON_KEY` | Create `.env` (step 2) in the folder you start the app from. |
| `address already in use` | Something else is using port 8000. Stop it, then start the app again. |
| Google says the app isn't verified, or access is blocked | Email the team to add your Google account. |
| The fill says the profile is incomplete | Finish **Just the missing details** and click **Save missing details**. |
| Workday doesn't create the account | Check the link contains `myworkdayjobs.com`, and that your profile email is real. Some Workday sites need you to finish sign-up by hand; fix it in Chromium and the fill picks up. |

## How a fill works

1. EZ Jobs opens the application in a Chromium window on your computer and reads each step's questions.
2. It fills what it already knows from your profile, your resume, and answers you saved earlier, and uploads your resume.
3. It asks you, as a card in the app, only the questions it can't answer. Cards use the form's own choices: a menu, Yes/No, tick boxes, or a date. Click **Skip** to leave one blank.
4. It moves through the steps with the form's Next and Continue buttons and stops before Submit. Review every value and submit it yourself.

**When it gets stuck** (a sign-in page, a required question you skipped, an email to verify, or a step that won't advance), the app says it is watching the browser. Fix the page in the Chromium window and filling picks up by itself: right away when you click Next or finish signing in, or about 6 seconds after you stop typing. **Continue on this page** picks up at once, and **Stop watching** turns watching off. Watching also ends when you start another fill, close the window, or after 30 minutes.

## Choosing an AI (optional)

The first card in the app, **Choose your AI**, sets one provider for everything. **Gemini, built in** is the default: it runs through your EZ Jobs account, so there is no key to get or paste. Everything also works with **Off**. To use your own key instead:

1. Pick **Gemini with your own key** (free tier, key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey)), **OpenAI GPT** ([platform.openai.com/api-keys](https://platform.openai.com/api-keys)), or **Claude** ([console.anthropic.com](https://console.anthropic.com/settings/keys)).
2. Paste your key, pick one of the three suggested models or choose **Type a model ID**, then click **Save AI settings**. The key is kept in your Mac's Keychain and isn't shown again. **Remove saved key** deletes it.

**Resume upload.** A built-in reader always pulls out your name, contact details, education, work history, and skills. With an AI chosen, the upload also sends the resume's sections to it, without the header, email addresses, phone numbers, or links, and every detail it returns must appear word for word in your resume. If the AI request fails, the upload still finishes and says why.

**Ask AI for this.**
When a question card offers **Ask AI for this**, click it to request a draft. The provider receives the question and choices, job context, extracted resume text, and a filtered profile. Click **Use this answer**, edit it first, or skip it. If the request fails, the card shows the error.

| Situation | What happens |
| --- | --- |
| A fact from your profile or a saved answer | Filled directly, with no AI |
| A missing personal fact or preference | You are asked; the AI never guesses it |
| A card with **Ask AI for this** | You can request a draft from your profile and resume |
| A salary question with no saved target | **Ask AI for this** looks up a range for the role and location, with sources |
| An oddly worded field, or a status question like "Are you authorized to work in the US?" | The AI may match it to a fact you already gave |

Each Fill or Continue makes at most 3 automatic AI requests (set `POCKET_AGENT_AI_MAX_CALLS` before starting the app to change it). After an API error, no more automatic requests are made in that fill. **Ask AI for this** is outside that limit: every click makes one request. With your own key, requests are billed to it. The built-in Gemini uses the project's shared free tier, so when many people use it at once it may say it is busy; try again in a minute or use your own key.

## Workday accounts

Many Workday sites need an account before the form. To let EZ Jobs handle it, paste a Workday link and tick **Sign in or create a Workday account for me** under the link box. Fill then clicks **Apply** and **Apply Manually**, signs in or creates the account with your profile's email, and keeps filling.

- New accounts use the password you saved with **Use my own password**, or one EZ Jobs generates. Either way it is kept in your Mac's Keychain, never in your profile.
- If an account already exists and this Mac has no password for it, a card asks for it in a hidden field. It is saved only after Workday accepts it.
- Supported: employer links on `myworkdayjobs.com` and recruiting paths on `myworkdaysite.com`. A company's own domain isn't.
- CAPTCHA, email verification, two-factor sign-in, and single sign-on need you to finish them in the browser. Filling picks up afterwards.

## Your data

- **Your account** (Supabase) holds your profile, your resume in a private storage bucket that only your account can read, your saved answers, and your fill history.
- **Your Mac's Keychain** holds your sign-in, your own AI key if you add one, and your Workday passwords. The built-in Gemini's key is a secret on the Supabase project and never reaches your computer.
- **During a fill**, your profile and resume are copied into a private temporary folder, which is deleted when the fill ends.
- **What leaves your computer:** the form's own site receives what is filled and uploaded. With AI enabled, the selected provider processes resume sections during upload and receives the drafting inputs described above when you request a draft. The app filters contact details and demographic fields from the structured profile sent for drafting. Personal information can still appear in extracted resume text or other free-text inputs. Choose **Off** to avoid sending data to an AI provider.

**Setting up the built-in Gemini (project owners, once).** The key lives only in Supabase, never in this repo. With the [Supabase CLI](https://supabase.com/docs/guides/cli), run `supabase link --project-ref itwafyswshzdcrsyieay`, then `supabase secrets set GEMINI_API_KEY=<key from aistudio.google.com/apikey>`, then `supabase functions deploy gemini --no-verify-jwt` (the function checks each caller's sign-in itself). Use a key from a Google Cloud project without billing, so the shared key can never cost money.

See the [Supabase setup guide](supabase/README.md) to run it with your own project.

## Development

```bash
uv run pytest
```

Tests run against fictional forms and mocked AI responses, so passing them does not prove every live employer site works. Always check the filled values before you submit.

## License

[MIT](LICENSE). AI usage is billed separately by your provider.
