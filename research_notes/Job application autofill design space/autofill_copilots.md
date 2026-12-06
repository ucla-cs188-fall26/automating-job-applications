# Human-in-the-loop job-application autofill tools (as of Dec 2026)

Scope: tools where the user stays on the page and clicks Submit (plus the "auto-submit" siblings some vendors sell next to them). Comparison target: Pocket Agent (local desktop app, visible browser, inline questions for unknowns, AI drafts only on click, Workday account creation with Keychain-stored passwords, auto-resume after a blocked page, never clicks Submit).

Source-quality note: Many 2026 "review" pages come from competing vendors (Jobright, JobHire, Scoutify, Resumly, Teal). They are marked as vendor sources below. Several official pages could not be fetched: tealhq.com returned 403, jobright.ai/autofill returned 404, the Jobright Chrome Web Store page redirect-looped, and the Apple Safari AutoFill guide pages returned no AutoFill content.

## How does each tool fill (extension, desktop app, cloud browser, native platform)?

### Takeaway
All the prominent third-party copilots are browser extensions that work in the user's own browser. The only cloud or agentic modes are separate auto-submit products (Simplify Autopilot, Jobright Agent). ATS-native features are vendor profiles (MyGreenhouse; Workday Candidate Profile, announced for early 2027) or Workday's admin-enabled "Apply with LinkedIn". No local desktop-app copilot like Pocket Agent turned up among the prominent tools.

### Cited Findings
- **Simplify Copilot**: a browser extension. You set up a Simplify profile, then a popup on supported postings autofills the form and maps questions to your profile data — [simplify.jobs/copilot](https://simplify.jobs/copilot)
- **Simplify Autopilot**: a separate paid feature that submits for you. It "submits an application only after you select the job" and writes a cover letter and answers every question. The page does not say whether it runs in a cloud or local browser — [simplify.jobs/md/ai-auto-apply](https://simplify.jobs/md/ai-auto-apply)
- **Jobright Autofill**: a Chrome extension. A mirror of the store listing says "1-click to autofill millions of job applications" and "Trusted by 500K+ job seekers" — [ExtScope mirror](https://www.extscope.org/extension/nefndbngokgeaeaonjmkdppcpcfamihd). Note: that mirror's ID is also tied to a "Workday Copilot" listing ([Chrome Web Store](https://chromewebstore.google.com/detail/workday-copilot/nefndbngokgeaeaonjmkdppcpcfamihd)), so the identity of the listing is ambiguous.
- Jobright Autofill fills common fields from your profile. When it meets an unrecognized field you enter the answer once and it remembers it, and you can request support for unlisted sites — [Jobright blog (vendor), dated 2025-10-11](https://jobright.ai/blog/simplify-copilot-review-2026-features-pricing-and-top-alternatives/)
- **Jobright Agent** (launched June 2025): a service that "can submit job applications to companies on its own". It sends the user to apply manually when a site blocks bots, and it runs mainly on AWS using OpenAI, Anthropic, Google and fine-tuned Llama models — [The Register, 2025-06-24](https://www.theregister.com/2025/06/24/ai_may_take_jobs_but/)
- **Huntr**: a free Chrome extension that fills applications and saves company, title, location, link and description to its tracker. It "Works on 1000's of sites" — [huntr.co autofill page](https://huntr.co/product/job-application-autofill). Its Chrome listing is "Huntr - Job Search Tracker & Autofill" with a 4.8 rating from about 1.3K ratings and about 90K users — [Chrome Web Store](https://chromewebstore.google.com/detail/huntr-job-search-tracker/mihdfbecejheednfigjpdacgeilhlmnf/reviews)
- **Teal**: sources conflict on whether its Chrome extension fills forms at all. One review says it fills forms from your Teal resume and drafts open-ended answers for you to review. Another listing says Teal has "zero autofill and zero auto-apply" — [search summary of bestjobsearchapps.com / 6figr.com / resumly.ai](https://6figr.com/blog/teal-review-636). Teal bought the auto-apply startup Ramped in December 2025, but no auto-apply feature was visible as of September 2026 (same sources). The primary Teal pages returned 403, so this is unresolved.
- **Chrome enhanced autofill** (native browser feature): "Chrome can use AI to better understand the form" and offers to fill saved info. It requires desktop, a signed-in Google Account and the setting turned on — [Chrome Enterprise Help](https://support.google.com/chrome/a/answer/16278400?hl=en). Since 2026-10-28 it can also pull flight, order and tracking details from Gmail for US Gemini-in-Chrome users aged 18+ who opted in — [9to5Google, 2026-10-28](https://9to5google.com/2026/10/28/chrome-autofill-gemini/); [Google blog](https://blog.google/products-and-platforms/products/chrome/enhanced-autofill-gmail/)
- **MyGreenhouse Quick Apply** (ATS-native): employers who enable it show an "Autofill with Greenhouse" button. First-time users create a free, password-free MyGreenhouse account that signs in with an emailed code. One profile works across every Greenhouse employer, and the account is optional — [Greenhouse support](https://support.greenhouse.io/hc/en-us/articles/35746094035099-MyGreenhouse-job-alerts-and-quick-apply); [MyGreenhouse FAQ](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates). A May 2026 product page says candidates can apply to any Greenhouse-hosted post directly from MyGreenhouse with prefilled data — [Greenhouse](https://www.greenhouse.com/product-features/apply-directly-from-mygreenhouse)
- **Workday "Apply with LinkedIn"** (ATS-native, admin-enabled): when a candidate signs in to LinkedIn, Workday fills country, contact and education fields — [Workday admin guide](https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/career-sites/uph1530136584993.html)
- **Workday Candidate Profile** (announced, not shipped): a reusable profile that candidates control. It is said to "help prefill up to 80% of standard application fields", lets candidates review and edit before submitting, signs in with email plus a one-time password, and "is expected to be available in early 2027" — [Workday blog](https://blog.workday.com/en-us/workday-candidate-profile.html?es_id=8ee6d7d55e)

### Inferences
- In the design space the copilots cluster at "extension in the user's own browser, user submits". Pocket Agent sits elsewhere: a local desktop app driving a visible browser window. The closest overlap is the inline "remember this answer" behavior (Jobright) and the profile-to-field mapping (Simplify).
- ATS vendors are moving toward OTP or passwordless candidate profiles (MyGreenhouse now, Workday Candidate Profile in 2027). If those ship broadly, the value of Pocket Agent's Workday account creation with Keychain passwords may shrink over time.

### Gaps
- Whether Simplify Autopilot and Jobright Agent run in a cloud browser or a local one: not found.
- Safari AutoFill: the Apple support pages I fetched did not describe it, so it has no cited detail here. General knowledge (uncited) says it fills contact info from the Contacts "My Card", credit cards and passwords, but this needs a source.
- LinkedIn Easy Apply was not researched in depth (no source fetched). It is LinkedIn-native and only applies to jobs posted with Easy Apply. Treat that as uncited.
- No primary Teal source was available (403).

## Who clicks Submit?

### Takeaway
Simplify Copilot, Jobright Autofill, Huntr, browser autofill and the ATS-native prefill all leave Submit to the user (where documented). Simplify and Jobright also sell separate products that submit for the user.

### Cited Findings
- Simplify Copilot "fills out the form in your browser, and you review and submit it yourself"; Autopilot is the product that submits — [simplify.jobs/copilot](https://simplify.jobs/copilot)
- Simplify Autopilot submits "only after you select the job". Its statuses include "Needs your input", and unsupported systems fall back to Copilot — [simplify.jobs/md/ai-auto-apply](https://simplify.jobs/md/ai-auto-apply)
- Jobright Agent "can submit job applications to companies on its own", with no approval step described — [The Register, 2025-06-24](https://www.theregister.com/2025/06/24/ai_may_take_jobs_but/). Several 2026 reviews describe the agent as still in beta — [atsverification.com, 2026-05-20](https://atsverification.com/blog/jobright-ai-review-2026/); [resumly.ai](https://resumly.ai/answers/jobright-review)
- Huntr says you can apply to hundreds of jobs "with only a click per application". It does not say who makes that click — [huntr.co](https://huntr.co/product/job-application-autofill)
- Workday Candidate Profile: candidates review and edit before submitting — [Workday blog](https://blog.workday.com/en-us/workday-candidate-profile.html?es_id=8ee6d7d55e)
- Chrome enhanced autofill: the help page describes only offering to fill saved info. Submitting is not mentioned — [Chrome Enterprise Help](https://support.google.com/chrome/a/answer/16278400?hl=en)

### Inferences
- Pocket Agent's "never clicks Submit" promise matches Copilot-class tools. The market pairs it with an upsell to auto-submit (Simplify+ Autopilot, Jobright Agent), and Pocket Agent deliberately leaves that out.

### Gaps
- Whether Jobright Autofill (the extension, not the Agent) ever submits: not stated in the sources found.

## What does AI generate, and is it approved before it lands?

### Takeaway
Simplify gates AI answers and cover letters behind Simplify+. Copilot fills fields in place for user review, but no source documents a separate approval step before AI text lands in a field. Autopilot writes cover letters and every answer itself. Pocket Agent's "AI only when the user clicks a button" is more conservative than the documented auto-generation modes.

### Cited Findings
- Copilot can "generate a personalized response based on your resume and work history" for job-specific questions — [simplify.jobs/copilot](https://simplify.jobs/copilot)
- Free vs Simplify+: free users get autofill with review before submitting, and they write cover letters and answers themselves. Simplify+ adds "AI tailoring and writing actions" in Copilot and "AI-generated letters, templates, and question answers" — [Simplify help center](https://help.simplify.jobs/articles/5623502-whats-included-in-simplify-features-and-pricing)
- Autopilot "writes a cover letter and answers every question". Resume tailoring reorders and rewords existing experience, does not add skills you lack, and can be turned off — [simplify.jobs/md/ai-auto-apply](https://simplify.jobs/md/ai-auto-apply)
- Huntr: AI for resumes and cover letters. For fields that don't fill, "you can add your own personal touch" (manual entry). No AI question answering was found — [huntr.co](https://huntr.co/product/job-application-autofill). A competitor blog says the Pro tier adds AI-tailored resumes and cover letters — [jobwizard.ai (vendor)](https://jobwizard.ai/blog/huntr-reviews-what-to-check-before-automation)
- Teal: one review says the extension drafts open-ended answers that you review before submitting. Sources conflict (see above) — [6figr.com](https://6figr.com/blog/teal-review-636)
- Chrome enhanced autofill fills saved info. No generative free-text answering is documented on the help page — [Chrome Enterprise Help](https://support.google.com/chrome/a/answer/16278400?hl=en)

### Inferences
- An explicit per-answer approval step (generate, then show for approval, then insert) is not documented for any competitor. Review happens in the form itself before the user clicks Submit.

### Gaps
- Jobright Autofill's AI answer behavior and approval UX: not found in primary sources.

## Which ATS are supported, and how is Workday handled (accounts, multi-step)?

### Takeaway
Simplify claims 100+ portals, including Workday, and is the most-discussed Workday copilot, but its Workday reliability is reported as weaker than on Greenhouse and Lever. No source found says any copilot creates Workday accounts or stores Workday passwords for the user. That stands out as a differentiator for Pocket Agent, though "not found" is not proof of absence.

### Cited Findings
- Simplify Copilot covers "over 100 job boards and application portals including Workday, Greenhouse, iCIMS, Taleo, Avature, Lever, and SmartRecruiters" — [simplify.jobs/copilot](https://simplify.jobs/copilot)
- Simplify Autopilot works on Workday, Greenhouse, Ashby, Workable, Recruitee and Rippling, but not on LinkedIn Easy Apply or Indeed — [search summary citing weekday.works / Simplify FAQ](https://www.weekday.works/post/simplify-jobs-review)
- Simplify's Workday reliability: one review measured about 70% on Workday after a rebuild, versus about 90% on Greenhouse and Lever — [JobHire review (vendor)](https://jobhire.ai/blog/simplify-jobs-review). Firefox reviewers call it "often quite brittle, especially on workday jobs", say it "misses adding all experience", and report memory problems during Workday applications — [Firefox add-on reviews](https://addons.mozilla.org/en-US/firefox/addon/simplify-jobs/reviews/?score=2). A Chrome reviewer says it works well on Greenhouse and Workday — [Chrome Web Store reviews](https://chromewebstore.google.com/detail/pbanhockgagggenencehbnadejlgchfc/reviews?hl=en)
- Simplify publishes a blog post on why candidates dislike Workday, a sign that Workday is a major pain point in the space — [simplify.jobs blog](https://simplify.jobs/blog/why-candidates-hate-workday) (not fetched; title only)
- Jobright Autofill claims it works with "90% of major ATS platforms" including Workday and Greenhouse (an unsubstantiated vendor claim) — [Jobright blog, 2025-10-11](https://jobright.ai/blog/simplify-copilot-review-2026-features-pricing-and-top-alternatives/)
- Jobright Agent coverage (2025): US jobs in tech, education and government only — [The Register](https://www.theregister.com/2025/06/24/ai_may_take_jobs_but/)
- Huntr: no named ATS list and no Workday mention — [huntr.co](https://huntr.co/product/job-application-autofill)
- Niche Workday-specific extensions exist, e.g. "Workday Account Auto-Fill" — [Chrome Web Store](https://chromewebstore.google.com/detail/workday-account-auto-fill/imccdinemdmahngpbhnaanbnmabnjgla) (not fetched; details unknown) — and JobFill, which offers one-click Greenhouse, Lever and Workday filling — [Chrome Web Store](https://chromewebstore.google.com/detail/jobfill-—-ai-job-applicat/pklbckmbfelophfmafebagiiamlkjkcn)

### Inferences
- Workday is the hardest ATS in this space, given the multi-step flows and reviews of partial fills. Pocket Agent's account creation and auto-resume after a blocked page target exactly the reported failure area.

### Gaps
- Whether Simplify, Jobright or Huntr create Workday accounts or sign in for the user: not found.
- Ashby support for Copilot (as opposed to Autopilot): not explicitly listed on the Copilot page.

## Where is data stored, and what are the privacy and monetization terms?

### Takeaway
Simplify keeps the profile in its US cloud plus a local extension copy. It says it does not sell data for money, but it shares identifiers and conversion events with ad platforms and runs recruiter matching. Chrome enhanced autofill sends site and usage data to Google and, by default for consumers, may use it to improve AI models. All of this contrasts with Pocket Agent's local-only storage and Keychain passwords.

### Cited Findings
- Simplify collects identity, resume, work history, salary and work-authorization data, saved answers, optional EEO/demographic data, imported contacts, and device/IP data. Services are "operated from the United States" — [Simplify privacy policy](https://simplify.jobs/privacy)
- Simplify: "We do not sell your personal information for money". It shares limited identifiers and conversion events with ad platforms such as Google and Meta, which some US laws treat as "sharing"; you can opt out. "We never share your resume, application answers, or self-identification information with advertising platforms" — [Simplify privacy policy](https://simplify.jobs/privacy)
- Simplify recruiter matching: "Simplify acts as an intermediary in recruiter matching". It may present candidates to employers without a separate application, but it does not give "unrestricted access to browse or search our user database" — [Simplify privacy policy](https://simplify.jobs/privacy)
- The Simplify extension collects the job postings you view, form fields and the values entered, and diagnostics. Support reports may include a recording of the page. Your profile and resume are stored locally on your device. Extension data is not used for ads, sold, or used to train generalized AI models — [Simplify privacy policy](https://simplify.jobs/privacy)
- Jobright: infrastructure is mainly AWS, and its models come from OpenAI, Anthropic and Google — [The Register](https://www.theregister.com/2025/06/24/ai_may_take_jobs_but/). Jobright is funded in part by HR Tech Investments, Indeed's venture arm (same source).
- Chrome enhanced autofill sends browser, device, site and usage information to Google. If allowed, prompts, inputs, outputs and feedback may be used to improve models and may be read by human reviewers. Consumers default to "allowing it and improving AI models" — [Chrome Enterprise Help](https://support.google.com/chrome/a/answer/16278400?hl=en)
- MyGreenhouse: only email is required, and the other profile fields are optional — [MyGreenhouse FAQ](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates)

### Inferences
- The competitors' business models include recruiter-side matching (Simplify) and an investor tie to a job board (Jobright/Indeed). A local-only tool can differentiate on privacy.

### Gaps
- Jobright, Teal and Huntr privacy policies: not retrieved (search found no Jobright policy).

## Pricing

### Takeaway
Autofill itself is usually free. The money is in AI writing and auto-submit: Simplify+ costs $39.99 a month, Jobright's paid tiers run about $20–40 a month (not published openly), Teal+ costs $29 a month, and Huntr Pro costs $40 a month.

### Cited Findings
- Simplify: free Copilot with no application limit — [simplify.jobs/copilot](https://simplify.jobs/copilot). Simplify+ costs $19.99 a week, $39.99 a month or $89.99 for 3 months, and includes 100 Autopilot credits a week (one per submitted application, with no rollover) — [Simplify help center](https://help.simplify.jobs/articles/5623502-whats-included-in-simplify-features-and-pricing). Third parties cite about 20 credits a week, which conflicts with the help center's 100 — [Scoutify (vendor)](https://scoutify.com/blog/scoutify-vs-simplify/)
- Jobright: in 2025 the premium unlimited tier started at $30 a month and core features were free with limits — [The Register](https://www.theregister.com/2025/06/24/ai_may_take_jobs_but/). 2026 reviews say the pricing page 404s, prices show only after login, Turbo is reported at $39.99 a month (up from $29.99), and free users get 2 credits a day — [atsverification.com](https://atsverification.com/blog/jobright-ai-review-2026/); [loopcv.pro](https://www.loopcv.pro/directory/jobright/)
- Teal+ costs $13 a week, $29 a month, $79 for 3 months or $179 a year (Teal comparison page, October 2026, via search; the page itself returned 403) — [tealhq.com/post/teal-vs-simplify](https://www.tealhq.com/post/teal-vs-simplify)
- Huntr: autofill is unlimited, the first 100 tracked jobs are free, and the plan is "$40 monthly subscription is needed for anything above that" — [huntr.co](https://huntr.co/product/job-application-autofill)
- Chrome autofill, Safari AutoFill and MyGreenhouse are free for candidates — [MyGreenhouse support](https://support.greenhouse.io/hc/en-us/articles/35746094035099-MyGreenhouse-job-alerts-and-quick-apply) (the browsers are free products, no specific citation)

### Gaps
- Exact current Jobright price list (behind login).

## Known complaints and limitations

### Takeaway
The common complaints are partial fills (especially on Workday), missed experience entries, extension performance, and, for the paid tiers, billing and auto-renewal frustrations and immature auto-apply.

### Cited Findings
- Simplify: brittle on Workday, misses experience entries, internal page errors (one note says a later version patched this), and Firefox memory use — [Firefox reviews](https://addons.mozilla.org/en-US/firefox/addon/simplify-jobs/reviews/?score=2); [Firefox reviews p2](https://addons.mozilla.org/en-US/firefox/addon/simplify-jobs/reviews/?page=2)
- Simplify: a Trustpilot reviewer cited pressure to pay, no refunds and weak AI resume quality (reported in a competitor's blog) — [Jobright blog (vendor)](https://jobright.ai/blog/simplify-copilot-review-2026-features-pricing-and-top-alternatives/)
- Simplify has also been criticized for speeding up a competitive, volume-driven system — [Adzuna blog](https://www.adzuna.co.uk/blog/?p=24409)
- Jobright: "still-beta auto-apply agent and frequent auto-renewal billing complaints". Matching and autofill are described as working well, while the agent is less polished than the marketing suggests — [atsverification.com, 2026-05-20](https://atsverification.com/blog/jobright-ai-review-2026/); [resumly.ai](https://resumly.ai/answers/jobright-review)
- Huntr: the $40 a month Pro tier is called "steep" (competitor opinion) — [jobwizard.ai](https://jobwizard.ai/blog/huntr-reviews-what-to-check-before-automation)
- Chrome enhanced autofill: limited to signed-in desktop users and, for the Gmail features, US users aged 18+ who opted into Gemini — [Chrome Enterprise Help](https://support.google.com/chrome/a/answer/16278400?hl=en); [9to5Google](https://9to5google.com/2026/10/28/chrome-autofill-gemini/)

### Inferences
- Reviewers widely advise checking every field before submitting. That supports Pocket Agent's model of showing fills in a visible window and leaving Submit to the user.

### Gaps
- No direct Reddit threads were retrieved; Reddit sentiment here is secondhand through vendor blogs.
- Teal and Huntr Workday-specific complaints: not found.
