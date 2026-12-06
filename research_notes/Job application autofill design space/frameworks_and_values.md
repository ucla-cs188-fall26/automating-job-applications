# Frameworks and Social Values for the Design Space of AI Job-Application Tools (as of Dec 2026)

Context: material for a Hartmann-style design-space analysis of "Pocket Agent" (local desktop app; fills Greenhouse/Lever/Ashby/Workday forms in a visible browser; asks inline only for unknowns; drafts AI answers only on request and fills only after approval; Workday account creation with Keychain passwords; auto-resumes after the user unblocks a page; never submits).

Source-quality note: classic framework papers below are cited by DOI/official URL and summarized from their well-known content; they were not re-fetched in full during this session except Shneiderman (abstract/arXiv listing). Market statistics were checked against search results and, where marked "fetched", against the primary page.

## 1. Levels of automation / human-in-the-loop frameworks: how they define "who acts / who submits"

### Takeaway
The classic one-dimensional "levels of automation" scale (Sheridan & Verplank) and the four-stage model (Parasuraman, Sheridan & Wickens) let you split "who acts" into separate per-stage dimensions (gather info / decide / fill / submit), while Shneiderman's HCAI framework argues control and automation are two separate axes, so a tool can be high-automation on filling and high-human-control on submitting. Pocket Agent sits in Shneiderman's "high automation + high control" quadrant: it automates acquisition and action-on-fields, but reserves the final, consequential action (submit) and the generation of free-text claims (AI answers) for explicit human approval.

### Cited Findings
- Sheridan & Verplank (1978) define a 10-level scale running from "computer offers no assistance; human does it all" through "computer suggests alternatives," "executes if human approves," "executes and informs," up to "computer decides everything and acts autonomously, ignoring the human." — [Sheridan & Verplank 1978, DTIC ADA057655](https://apps.dtic.mil/sti/citations/ADA057655)
- Parasuraman, Sheridan & Wickens (2000) propose that automation can be applied at different levels to each of four information-processing stages: (1) information acquisition, (2) information analysis, (3) decision and action selection, (4) action implementation; a system can be high on one stage and low on another. — [Parasuraman, Sheridan & Wickens 2000, IEEE Trans. SMC-A, doi:10.1109/3468.844354](https://doi.org/10.1109/3468.844354)
- Shneiderman's HCAI framework separates "levels of automation" from "levels of human control" into two axes, arguing designers can have high automation and high human control together, producing reliable, safe and trustworthy systems. It also names the failure modes of the other quadrants: too much automation (high automation, low control) and too much control (high control, low automation). — [Shneiderman 2020, arXiv:2002.04087](https://arxiv.org/abs/2002.04087v2); [IJHCI version, doi:10.1080/10447318.2020.1741118](https://doi.org/10.1080/10447318.2020.1741118); [Shneiderman IUI 2021 slides](https://www.cs.umd.edu/~ben/misc_files/HCAI-IUI-Part%201-Shneiderman-4-13-2021-v3.pdf)
- Horvitz's "Principles of Mixed-Initiative User Interfaces" (CHI 1999) lists principles including: weigh the expected cost and benefit of acting versus not acting under uncertainty; use dialog to resolve key uncertainties; let the user directly invoke or end automated services; minimize the cost of poor guesses about action and timing; scope precision of service to match uncertainty; maintain working memory of recent interactions. — [Horvitz 1999, doi:10.1145/302979.303030](https://doi.org/10.1145/302979.303030)
- Recent (2026) review literature continues to frame human-AI collaboration along augmentation-to-autonomy spectra building on these frameworks. — [arXiv:2601.06030](https://arxiv.org/pdf/2601.06030); [HCAI foundations, arXiv:2601.01247](https://arxiv.org/pdf/2601.01247)

### Inferences
- Candidate dimension "Who submits?" with values: human types and submits (Sheridan level 1) / tool fills, human submits (Pocket Agent; roughly Sheridan level 5 "executes if human approves" for AI text, while submit stays at level 1) / tool submits after human approval / tool submits autonomously (auto-apply bots like LazyApply; Sheridan level 7-10).
- Parasuraman's four stages suggest splitting "who acts" into several sub-dimensions: who finds jobs (acquisition), who decides which to apply to (decision), who fills fields (action implementation), who writes free-text answers, who clicks submit. Pocket Agent is low-automation on job selection (user brings the URL), high on field filling, user-gated on free text, and zero on submit.
- Horvitz's "dialog to resolve key uncertainties" maps directly to Pocket Agent's inline questions only for fields it can't answer; "minimize cost of poor guesses" justifies never submitting (submission is the irreversible, high-cost action). The auto-resume after a blocked page fits "user can directly invoke/terminate automated services."
- Shneiderman's quadrants give a ready 2-D plot for the design-space diagram: x = degree of automation (manual autofill extensions -> full auto-apply), y = degree of human control (visibility, approval, submit gate).

### Gaps
- Did not locate a published HCI paper that applies these frameworks specifically to job-application autofill/auto-apply tools (searched indirectly; none surfaced).
- Classic papers were cited from DOI landing references rather than re-read in full this session.

## 2. Evidence on the job-seeker problem (time, volume, Workday/ATS friction, abandonment)

### Takeaway
Job seekers send many applications (vendor surveys: roughly 7-45 per week/month depending on source) and spend hours a week searching; long application forms convert far worse than short ones; and Workday itself acknowledges that candidates retype the same history and create a new account per employer, with "more than half" saying they stop mid-application. Most hard numbers come from vendor surveys, so they should be presented as indicative.

### Cited Findings
- Workday (fetched): its Candidate Profile announcement says candidates shouldn't have to create yet another account or retype the same work history; cites that "more than half" of applicants say they stop mid-application, often due to length and redundancy (links to an HR Dive report). Also: 30 million unique job seekers submit 432M+ applications through Workday annually; Workday hosts 30%+ of U.S. job openings; Candidate Profile can prefill "up to 80%" of standard fields (product claim). Page undated, (c) 2026, announced "at Rising." — [Workday blog, Adam Godson](https://blog.workday.com/en-us/workday-candidate-profile.html)
- Per-employer Workday accounts: candidates create an account inside each employer's Workday "tenant"; user reviews complain of repeated account creation and resume parsing that fails to populate fields (anecdotal). — [Trustpilot reviews of Workday](https://uk.trustpilot.com/review/workday.com?page=4); [refer.me MyWorkdayJobs troubleshooting](https://www.refer.me/blog/myworkdayjobs-troubleshooting-guide-for-new-accounts-and-freezes)
- Application length vs. conversion: Appcast research reported apply conversion of 12.47% for applications under 5 minutes vs. 3.61% for those over 15 minutes (secondary source; original year disputed, 2016 vs. 2023). — [Pin.com summary of Appcast](https://www.pin.com/blog/application-length-drop-off-study/)
- Older SHRM coverage of Appcast data: ~92% of candidates who click "apply" never finish. — [SHRM](https://www.shrm.org/ResourcesAndTools/hr-topics/talent-acquisition/Pages/Most-People-Never-Finish-Online-Job-Applications.aspx)
- Appcast 2026 benchmark (2025 data) median click-to-apply 4.66%; iCIMS 2025: abandonment 68% in hospitality, 52% in healthcare (secondary). — [Pin.com applicant drop-off](https://www.pin.com/blog/applicant-drop-off-rates/)
- Simplify data (May 2025): job hunters averaged 45 applications/month, more than double 2024's 22; LinkedIn CEO Dan Shapero (Sept 2026) says job seekers send ~30% more applications than pre-pandemic. — [Fortune, Sept 30 2026](https://fortune.com/2026/09/30/linkedin-ceo-dan-shapero-says-job-seekers-sending-out-30-more-applications-pre-pandemic-harder-know-who-can-do-job/)
- Huntr Q3 2025: typical job seeker sent 16 applications/week. — [Huntr Research](https://huntr.co/research/job-search-trends-q3-2025?preview=true)
- Time spent: Monster survey found 30% spend 5-10 h/week job hunting, 24% 10-20 h, 16% 20-30 h, 11% 30+ h; Howdy survey: average 6 h/week, 7 applications/week. — [Monster](https://www.monster.com/career-advice/research/job-search-fatigue-poll-2024); [Howdy](https://howdy.com/blog/job-hunter-survey)
- Greenhouse (Nov 2026, fetched): only ~3% of applications lead to an interview ("97% never lead to a conversation"); average U.S. role takes 62 days to fill. — [Greenhouse newsroom](https://www.greenhouse.com/newsroom/nine-in-ten-employers-believe-theyve-turned-away-real-candidates-as-ai-floods-job-applications)
- Lever publishes a 2025 Job Seeker Nation report (not read in detail). — [Lever 2025 Job Seeker Nation PDF](https://pages.lever.co/rs/659-JST-226/images/2025-Job-Seeker-Nation-Report.pdf?version=0)

### Inferences
- The problem statement ("hours retyping the same info, especially on Workday") is supported by Workday's own admission plus the length-vs-conversion data; a 3% interview rate means seekers must send many applications, multiplying retyping cost.
- Workday's Candidate Profile (prefill up to 80%) is a platform-side competitor to Pocket Agent's approach; useful as a contrasting point on a "where does the reuse live: employer platform vs. applicant's own machine" dimension.

### Gaps
- No rigorous (government/academic) measurement of minutes per application or per-Workday-application found; the "~30 minutes when parser fails" figure appears only in third-party vendor blogs and was not included.
- Could not access the original Appcast reports directly; figures are via secondary summaries.
- No reliable statistic found on how many applications per hire (vendor figures range widely, e.g., 32 to 100-200+).

## 3. The AI application arms race (volume, recruiter responses, anti-bot features, attitudes, authenticity)

### Takeaway
2025-2026 data show a feedback loop: AI lets candidates apply more (LinkedIn ~11,000 applications/minute, +45% YoY in mid-2025), recruiters respond with AI screening, fraud detection and extra human interviews, and trust collapses on both sides (Greenhouse calls it an "AI doom loop"). Employers now believe they reject real candidates as fake. This is the core argument for a "volume" or "who submits" value: a tool that never auto-submits avoids contributing to mass-apply spam.

### Cited Findings
- LinkedIn averaged ~11,000 applications per minute, a 45% increase in a year (mid-2025, per NYT reporting); some candidates use AI agents to auto-apply to hundreds of jobs. — [eWeek](https://www.eweek.com/news/ai-job-applications-linkedin/); [Semafor](https://www.semafor.com/article/06/24/2025/recruiters-swamped-with-ai-generated-job-applications). A later LinkedIn figure of ~9,500/minute (Oct 2025) conflicts. — [Recruiting News Network](https://www.recruitingnewsnetwork.com/posts/recruiters-are-drinking-through-a-fire-hose-of-job-applications-experts-say--ai-is-partially-to-blame)
- LinkedIn CEO Shapero: AI-assisted applications create "a sea of applicants ... that look pretty similar"; LinkedIn's Hiring Assistant filters applications but does not auto-reject. — [Fortune, Sept 2026](https://fortune.com/2026/09/30/linkedin-ceo-dan-shapero-says-job-seekers-sending-out-30-more-applications-pre-pandemic-harder-know-who-can-do-job/)
- Greenhouse 2025 AI in Hiring Report (Nov 2025, n=4,136 across US/UK/IE/DE): 70% of hiring managers trust AI to make faster/better decisions but only 8% of job seekers say AI screening is fair; 46% of seekers say trust in hiring fell in 12 months; 34% of recruiters spend up to half their week filtering spam/junk applications; 49% of U.S. seekers apply to more jobs to get past filters; 41% of U.S. seekers admit using prompt injections (hidden text); CEO Daniel Chait names the "AI doom loop." — [Greenhouse newsroom](https://www.greenhouse.com/newsroom/an-ai-trust-crisis-70-of-hiring-managers-trust-ai-to-make-faster-and-better-hiring-decisions-only-8-of-job-seekers-call-it-fair); [Fortune Nov 2025](https://fortune.com/2025/11/18/hiring-job-seekers-recruiters-talent-acquisition-ai-doom-loop-application-technology/)
- Greenhouse (Nov 19, 2026, fetched; n=1,347 employers, US n=568): 90% of U.S. employers believe they've rejected real candidates because applications seemed fake/AI-generated; 81% saw applicants try new ways past screening (28% hidden text for AI screeners; 49% claimed skills they lack); 86% changed hiring process because of fake/AI applications, of whom 57% added another human interview; 52% already use AI interviews. — [Greenhouse newsroom](https://www.greenhouse.com/newsroom/nine-in-ten-employers-believe-theyve-turned-away-real-candidates-as-ai-floods-job-applications)
- ATS anti-bot features: Greenhouse Real Talent flags "spam, bot submissions, and applications with patterns indicative of fraud," adds identity verification, spam and IP blocklists; Greenhouse says recruiters still make every decision and that these features don't use generative AI to reject applicants. Vendor pilot: 91% of high-risk flags confirmed fraudulent (self-reported). — [Greenhouse Real Talent](https://www.greenhouse.com/product-features/greenhouse-real-talent); [Real Talent launch](https://www.greenhouse.com/uk/newsroom/greenhouse-real-talent-tm-launches-to-fix-overwhelming-candidate-pipelines-while-combatting-fraud-and-spam-in-hiring); [Greenhouse FAQ](https://support.greenhouse.io/hc/en-us/articles/45397259312027-Fraud-Detection-and-Spam-Blocklist-Security-Privacy-FAQ); [Greenhouse blog](https://www.greenhouse.com/blog/real-talent-spot-fraud-earlier-protect-recruiter-time)
- Gartner (July 31, 2025): 39% of candidates (Q4 2024, n=3,290) used AI during applications, most often drafting resume text (54%); only 26% trust AI to evaluate them fairly; 6% admitted interview fraud; Gartner predicts 1 in 4 candidate profiles worldwide will be fake by 2028 (a forecast). — [Gartner press release](https://www.gartner.com/en/newsroom/press-releases/2025-07-31-gartner-survey-shows-just-26-percent-of-job-applicants-trust-ai-will-fairly-evaluate-them)
- Hiring-manager attitudes: TopResume (May 2025, 600 U.S. hiring managers): 19.6% would reject a candidate with an AI-generated resume/cover letter; 33.5% say they can spot one in 20 seconds or less. Resume Now 2025: 62% say uncustomized AI resumes are more likely to be rejected. Resume Genius claims 49% of AI-generated resumes are auto-dismissed (methodology unverified). — [TopResume survey](https://topresume.com/career-advice/ai-in-hiring-survey); [Resume Now](https://www.resume-now.com/job-resources/careers/ai-applicant-report); [Resume Genius](https://resumegenius.com/blog/job-hunting/ai-impact-on-hiring/t4)
- Auto-apply tools reportedly inserted false information into users' resumes (Business Insider via AOL). — [AOL/Business Insider](https://www.aol.com/free-ai-tool-help-apply-110301118.html)

### Inferences
- A design-space dimension "volume amplification" (one-application-at-a-time vs. batch/mass apply) is justified: mass-apply tools feed the doom loop, while Pocket Agent reduces per-application cost without removing the human gate, plausibly preserving signal quality.
- "AI text only on request, filled only after approval" addresses authenticity concerns (hiring managers reject uncustomized AI text; auto-apply tools have inserted false claims). It keeps the human as author-of-record for claims.
- Because employers are adding fraud/bot detection, a visible, user-driven browser session that the user submits is less likely to look like a bot than headless auto-submission; this is an inference, not tested.
- Tension worth discussing: lowering per-application cost could still increase application volume, even with a submit gate.

### Gaps
- No Ashby, Lever or Workday public documentation on bot/spam-application detection was found in this session.
- No source quantifies what share of applications are submitted by auto-apply bots.
- No data found on whether recruiters can detect or penalize autofilled (vs. AI-written) applications.

## 4. Privacy and security (credentials, resume data, local-first)

### Takeaway
Cloud auto-apply services often require platform logins and hold resumes and personal data, creating credential-sharing and data-handling risks plus ToS/ban risk (e.g., LinkedIn prohibits bots). Local-first software principles (Kleppmann et al. 2019) give a framework for Pocket Agent's choices: data and credentials stay on the user's machine (Keychain), the user owns the data, and the tool works without a vendor server.

### Cited Findings
- Kleppmann, Wiggins, van Hardenberg & McGranaghan, "Local-first software: You own your data, in spite of the cloud" (Onward! 2019) propose seven ideals: no spinners (fast), multi-device, offline works, seamless collaboration, the long now (longevity), security and privacy by default, and the user retains ultimate ownership and control. — [ACM DOI 10.1145/3359591.3359737](https://doi.org/10.1145/3359591.3359737); [Ink & Switch essay](https://www.inkandswitch.com/local-first/) (page didn't render in fetch; ideals cited from the paper)
- LoopCV (an auto-apply vendor) advises that a tool asking for your LinkedIn password is a warning sign, and warns of services that harvest CVs or take payment without applying (vendor source). — [LoopCV blog](https://blog.loopcv.pro/is-it-safe-to-auto-apply/)
- Reports that LinkedIn's user agreement bans bots/automated access and that automation tools risk account restriction (secondary/competitor sources). — [JobWizard](https://jobwizard.ai/blog/lazyapply-risks-auto-apply-backfire-safer-autofill-then-review-fix); [Resumly](https://resumly.ai/answers/is-auto-apply-safe)
- Third-party assessment rates LazyApply's security posture low, with SOC 2/GDPR certifications unknown (low-reliability aggregator). — [aitoolsatlas](https://aitoolsatlas.ai/tools/lazyapply/security)
- Spam flags from high-volume auto-apply may follow the applicant's email/phone on future applications (claim from a competitor blog; unverified). — [ResumeHog](https://resumehog.com/blog/posts/lazyapply-reviews-refund-limits-and-ats-spam-filter-risks.html)

### Inferences
- Dimension "where data and credentials live": vendor cloud (password shared with third party) / browser extension with cloud sync / local app with OS keychain (Pocket Agent). Local-first ideals "security and privacy by default" and "ultimate ownership and control" justify the local end as a value choice.
- Running in the user's own visible browser on their own IP also avoids the "third party logs into my accounts" pattern that vendors themselves flag as risky.

### Gaps
- No documented data breach of a specific auto-apply vendor was found.
- No authoritative source found on resume data brokerage (resale of resume data by job tools); not found in this session.
- LinkedIn's User Agreement text on automation was not fetched directly; cited only via secondary sources.

## 5. Fairness and equity values

### Takeaway
Online application portals are often inaccessible (screen-reader users completed only ~56% of attempts in one study), so reducing form-filling labor can be an accessibility and time-equity benefit; but AI screening and mass-apply dynamics also harm applicants, and trust in fairness is very low. Paid auto-apply tools create cost barriers, while a free local tool lowers them; effects on other applicants (more volume, harder screening) cut the other way.

### Cited Findings
- Screen-reader users testing 30 large companies' application sites completed 50 of 90 attempts (55.6%); 23 of 30 sites had critical issues blocking at least one tester; a 2011 study found only 28% of attempts completable without sighted help. — [PMC study](https://pmc.ncbi.nlm.nih.gov/articles/PMC10961918/)
- 46% of surveyed job seekers with disabilities rated their last online application "difficult to impossible" (older survey). — [AskEARN](https://askearn.org/page/64)
- NOD 2024 report: most ATSs are inaccessible due to poor design; AI resume screening may be biased against disabled applicants. — [NOD 2024 Digital Accessibility Report](https://nod.org/wp-content/uploads/2024-NOD-Digital-Accessibility-Report_v2.pdf)
- 2026 interview study of 17 blind/low-vision job seekers: AI hiring systems misrepresented professional identities; participants built their own tools to bypass screening. — [arXiv:2601.11884](https://arxiv.org/html/2601.11884v2)
- Only 8% of job seekers say AI screening makes hiring fairer (Greenhouse 2025); only 26% trust AI to evaluate them fairly (Gartner 2025). — [Greenhouse](https://www.greenhouse.com/newsroom/an-ai-trust-crisis-70-of-hiring-managers-trust-ai-to-make-faster-and-better-hiring-decisions-only-8-of-job-seekers-call-it-fair); [Gartner](https://www.gartner.com/en/newsroom/press-releases/2025-07-31-gartner-survey-shows-just-26-percent-of-job-applicants-trust-ai-will-fairly-evaluate-them)
- Students apply heavily: master's students averaged 32-60 applications/month, bachelor's 15-38 (Simplify, May 2025). — [Fortune](https://fortune.com/2026/09/30/linkedin-ceo-dan-shapero-says-job-seekers-sending-out-30-more-applications-pre-pandemic-harder-know-who-can-do-job/)
- Employers' response to AI floods (adding human interviews, rejecting real candidates as "fake") imposes costs on all applicants, including those not using AI. — [Greenhouse 2026](https://www.greenhouse.com/newsroom/nine-in-ten-employers-believe-theyve-turned-away-real-candidates-as-ai-floods-job-applications)

### Inferences
- Values to name in the analysis: efficiency/time equity (working students, people with caregiving jobs), accessibility (less manual form interaction), honesty/authenticity (human approves claims), autonomy/control (human submits), privacy (local), and collective fairness (not flooding employers). Pocket Agent trades maximum throughput for authenticity and collective fairness.
- A visible browser automation still depends on portal accessibility for the inline-question step and for fixing blocked pages; whether it helps screen-reader users is untested.

### Gaps
- No reliable pricing survey of paid auto-apply tools found in this session (cost-barrier claim needs a source, e.g., vendor pricing pages).
- No study found measuring whether autofill/auto-apply tools help or hurt disabled applicants specifically.
- No empirical data on externalities of autofill (vs. auto-submit) tools on other applicants.
