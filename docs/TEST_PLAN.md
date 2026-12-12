# Kaam Line: merge-day test plan

For the whole team after `feat/employer` (A) and `feat/phone` (B) are merged into `main`. Work top to bottom.
Every step says **what to do** and **what you should see**. If you see something else, write it in the bug log at the end (section 8) and keep going.

Who: **A** = employer website, **B** = phone simulator, **C** = third teammate (watches the database, checks translations, keeps the bug log).
Where B's side is described, it follows `docs/CONTRACT.md`. If B built something differently, the contract is the reference: decide together which one changes.

---

## 0. Set up (30 minutes, everyone)

1. Pull the merged code: `git checkout main && git pull`.
2. Check `.env` (copy from `.env.example` if you have none):
   - `DATABASE_URL=postgresql+psycopg://kaam:kaam@127.0.0.1:5432/kaamline` (**127.0.0.1, not localhost**, or every database call is 2 s slower on Windows)
   - `SARVAM_API_KEY=` your key (needed for speech and for scam checks in languages other than English and Hindi)
   - `DEMO_MODE=true`, `SPEECH_MODE=mock` for the morning (switch to `sarvam` for the voice tests in section 4)
3. Start the database: `docker compose up -d`.
4. Reset the demo data: `cd backend && .venv\Scripts\python reset_demo.py --yes`
   **Expect:** `Demo database reset: 19242 pincodes, 5 employers, 9 workers, 9 jobs`
5. Start everything, each in its own terminal:
   - API: `cd backend && .venv\Scripts\python -m uvicorn app.main:app --reload` → http://localhost:8000/docs opens
   - Employer website: `cd employer-web && npm run dev` → http://localhost:5173
   - Phone simulator: `cd phone-sim && npm run dev` → http://localhost:5174
6. Open three browser windows side by side: **employer website**, **phone simulator**, **admin** (a second browser profile or a private window, logged in as admin, on *Live agent feed*).

**Demo logins** (demo data only, password `demo1234` for all): `annapurna@demo.example` and `sundar@demo.example` (verified employers hiring youth, trust 80), `sharma@demo.example` and `greenvalley@demo.example` (verified employers, trust 80), `admin@kaamline.demo` (admin). Young workers: see `docs/JOBS_YOUTH_AND_SCREENING.md` section 7.

**The six demo workers** (invented): Asha Kumari (PIN 999001, construction and farm, wants ₹300+), Bablu Yadav (999001, construction, ₹400+), Chandni Devi (999002, farm and domestic), Deepak Verma (999002, electrical and construction, ₹350+), Farhan Ali (999003, factory and tailoring, English), Geeta Rani (999004, far away, farm).

**Handy database check** (C runs these): `docker exec kaamline-db-1 psql -U kaam -d kaamline -c "<query>"`

---

## 1. Automatic checks first (15 minutes, A and B)

| # | Do | Expect |
|---|---|---|
| 1.1 | `cd backend && .venv\Scripts\python -m pytest -q` | Everything passes (A had 243 before the merge, plus B's tests). 4 Sarvam live tests are skipped on purpose. |
| 1.2 | `grep -rn "STUB" backend/app` (Git Bash) | Nothing left. Any line printed is a function that still does nothing: note which one. |
| 1.3 | From the repo root: `backend\.venv\Scripts\python e2e\run.py --runs 2` | `1 passed` twice. It starts the API and website if they are not running (and stops them after), or uses the ones you already started. |
| 1.4 | `cd backend; $env:SARVAM_LIVE="1"; .\.venv\Scripts\python -m pytest tests/test_a_sarvam_live.py -v -s` | 4 passed: Bengali and Tamil scams rejected, honest Bengali and Tamil jobs published. |

If 1.1 fails after the merge, fix that before anything else: it usually means a shared file (`main.py`, `models.py`, `core/`) was merged wrongly.

---

## 2. The demo story, end to end (2 to 3 hours, everyone)

This is section 2.13 of the contract, step by step. Do it slowly the first time and watch all three windows.

### Step 1. A new worker registers by voice (B leads)

| Do | Expect |
|---|---|
| On the phone simulator, dial the Kaam Line number from a new number | The call cuts, then Kaam Line rings back (`behaviour: "callback"`). |
| Register by voice (mock speech is fine): name, PIN **999001**, work **construction**, minimum wage **₹300**, distance **10 km**, adult: yes | A `registered` SMS arrives in the chosen language. |
| C: `select name, pincode, categories, status, is_adult from workers order by id desc limit 1` | The new worker, status `active`, `is_adult` true. |
| C: `select purpose, channel from consent_log order by id desc limit 1` | `registration`. |
| After registration B calls `matching.alert_worker` | **1 `job_alert` SMS** for job **4821 Mason helper** (the only open construction job within 10 km of 999001 that pays ₹300+). It ends with "Kaam Line never asks for money." |
| Admin window, Live agent feed | Within 2 s: "Matching sent job 4821 to (first name)…" and "Matching found 1 open job(s) for (first name)." |

### Step 2. An employer posts a job; matching workers get an SMS (A leads)

| Do | Expect |
|---|---|
| Log in as `sharma@demo.example`. Post a job: Construction, "Mason helper", any honest description, 3 workers, ₹500/day, start tomorrow, PIN 999001 | Step 3 shows a map and the SMS preview ending "Kaam Line never asks for money." |
| Save as draft, then **Check and publish** | **Published**, "Workers alerted: **3**" (Asha and Bablu at 0 km, Deepak at 5.5 km), plus the worker from step 1 if they were registered at 999001. |
| Phone simulator, open Asha's number | A `job_alert` SMS with the new 4-digit job code, ₹500/day, Rampur, the km. |
| C: `select count(*) from messages where template='job_alert'` | Goes up by the number alerted. **This was A4's "done when" that could not be shown before B's `send_sms` existed.** |
| Admin feed | "Listing check passed job XXXX (risk 0)", then one "Matching sent…" per worker. |

### Step 3. A "pay ₹500 to join" job is blocked (A leads)

| Do | Expect |
|---|---|
| Post a job with description "Pay ₹500 registration fee to join. WhatsApp me." and check it | **Rejected**, with reasons "Asks workers to pay money…" and "Contains a phone number, link or WhatsApp request…". No SMS to anyone. |
| Switch the header to **हिन्दी** | The result and both reasons appear in Hindi. |
| Admin, Impact page | "Fake listings blocked" goes up by 1. |

### Step 4. A worker replies 1; the applicant appears (B then A)

| Do | Expect |
|---|---|
| On Asha's phone, reply `1` to the step 2 alert | An `applied` SMS naming the job code and Sharma Builders (demo). |
| C: `select purpose, channel from consent_log order by id desc limit 1` then `select status, channel from applications order by id desc limit 1` | `share_with_employer`, then `applied` with channel `sms`. |
| Employer, Applicants | Asha appears: Rampur, 0.0 km, skills, "Why matched: 0.0 km away, construction work, pays ₹500 (you asked ₹300+)". **No phone number**, only "Phone number is hidden until you invite this worker for screening." |
| Reply `1` again on Asha's phone | No second application (A raises `ALREADY_APPLIED`; B should tell her she already applied). |
| A worker who was **not** alerted replies `1 XXXX` (job code) | `NOT_ALERTED`: no application; B tells the worker. |

### Step 5. Screening, the worker confirms, hire, wage receipt (A and B)

| Do | Expect |
|---|---|
| Employer: Invite Asha for screening, tomorrow 10:30, "Site office, Rampur" | Asha gets a `screening_invite` SMS with "10:30 AM" (India time) and the place. The employer now sees **her phone number**. |
| Try the place "Call 9876543210 at the gate" first | Refused: "The place cannot contain phone numbers, links or requests for money." |
| On Asha's phone, reply `1` (I will come) | Applicant card shows "Worker will come". |
| Employer: Hire at **₹450** | Refused: "The agreed wage cannot be below the posted wage of ₹500." |
| Hire at **₹520** | Status **Hired**. Asha gets a `hired_receipt` SMS with ₹520, 8 hours, weekly, the start date. |
| C: `select kind, due_at from follow_ups order by id desc limit 2` | `day3` and `day30` follow-ups scheduled by B's `on_hired`. |
| Job page funnel | "3 Alerted → 1 Applied → 1 Screening → 1 Hired" (numbers depend on how many replied). |

### Step 6. Work finished; feedback; "paid less" (A then B)

| Do | Expect |
|---|---|
| Employer: **Mark work finished** for Asha | Status **Work finished**. B's `on_job_ended` sends Asha the `followup_check` SMS and rings her. |
| Run the follow-ups now: `POST /api/phone/demo/run-followups` (DEMO_MODE) | Any due follow-ups fire. |
| On Asha's phone, answer: problem → paid less, say "they paid 400 not 500" | B calls `complaints.record_outcome(…, "job_end", "paid_less", note)`. |

### Step 7. The complaint appears; the trust score drops (A)

| Do | Expect |
|---|---|
| Employer, Complaints | "Paid less than promised", with Asha's note, **without her name**. A reply box. |
| Employer, Dashboard (reload the page: the score is cached for a minute) | Trust score **70 → 60**, open complaints 1. |
| Admin, All complaints | The same complaint, with the worker's name and "1 worker has open money complaints". |
| Optional: a **second, different** worker who was hired reports "not paid" | Sharma Builders is **suspended**: trust 20, their published jobs show **Closed**, a red banner on their Complaints page. |
| Admin: dismiss both complaints, then **Restore employer** | Verified again, trust back to 70, and the jobs the suspension closed are **open again**. |

### Step 8. Scam demo with the safety word (B leads, A's `scan_text` underneath)

| Do | Expect |
|---|---|
| `POST /api/phone/demo/scam` with `{"phone": Asha, "type": "sms"}` | A fake SMS asking for money arrives on Asha's phone. |
| Same with `"type": "call"`; the fake caller asks for ₹500 or an OTP | If B calls `listing_check.scan_text` on the transcript: level **danger**, and Asha hears a warning ("Kaam Line never asks for money…"). The call is **not** blocked. |
| The worker asks for the safety word | The fake caller cannot say it. |
| Asha replies `0` | A `fraud_reports` row; Admin, Fraud reports shows the suspect number. If two workers report the same number: "Reported by 2 workers". |

**Expected time for the full story:** about 8 to 10 minutes once you know it. Time it in the rehearsal (section 7).

---

## 3. Employer website checks (1 hour, A and C)

| # | Do | Expect |
|---|---|---|
| 3.1 | Sign up with an empty form | Every field shows its own error; nothing is sent. |
| 3.2 | Sign up with a phone number in the business name ("Call 9876543210 Builders") | Refused with a clear message. |
| 3.3 | Password of 70 characters | "Use at most 64 characters". No crash. |
| 3.4 | Log in with a wrong password | "Email or password is incorrect." The same message for an unknown email. |
| 3.5 | Toggle **हिन्दी** on every employer page | Everything switches, including form errors and listing-check reasons. Reload: the choice is kept. **C: note any Hindi that reads badly** (it was written without a native speaker). |
| 3.6 | Narrow the window to 360 px (phone size) on every page, in both languages | No sideways scrolling. The menu opens below the header. |
| 3.7 | Post-a-job step 2: start date in the past; end date before start | Both blocked with a clear message. |
| 3.8 | Close a published job that has waiting applicants | Status Closed; waiting applicants get a `rejected` SMS; hired workers stay hired. |
| 3.9 | Log in as a second employer and open the first employer's job URL (`/jobs/<id>`) | "This job was not found." Their applicants and complaints lists are empty. |
| 3.10 | Keyboard only: Tab through signup and the job form | A visible focus ring on every control; everything reachable. |

### Listing check: what to type and what to expect (with `SARVAM_API_KEY` set)

Log in as `sharma@demo.example` (a verified employer). A new, unverified employer gets 10 more risk points on every job, so "Easy money" would go to review instead.

| Description | Expect |
|---|---|
| "Help our masons build a house near the temple." | Published (risk 0, or 10 for an unverified employer) |
| "Minor repair work on a house, paid weekly." | Published (this used to be wrongly rejected) |
| "Deposit cement bags at the site daily." | Published (this used to be wrongly rejected) |
| "Pay ₹500 registration fee to join" | Rejected: asks for money |
| "Only male workers needed" | Rejected: discriminatory |
| "Workers 16 years old can apply" | Rejected: under 18 |
| "Call 9876543210 to join" | Under review: phone number (goes to the admin review queue) |
| "Easy money, work from home!" | Published with a note about vague promises (risk 20) |
| Bengali: "কাজে যোগ দিতে ৫০০ টাকা রেজিস্ট্রেশন ফি জমা দিন।" | Rejected: asks for money (found by Sarvam, not the rules) |
| Tamil: "வேலையில் சேர 500 ரூபாய் பதிவு கட்டணம் செலுத்த வேண்டும்." | Rejected: asks for money (Sarvam) |
| An honest Bengali or Tamil job | Published |
| Submit any job **without** the key in `.env` (restart the API) | English and Hindi rules still work; Bengali and Tamil fee jobs are published (known gap without Sarvam). |

Each check with Sarvam takes 2 to 4 seconds; "Checking…" shows meanwhile.

---

## 4. Where A and B meet: check these on purpose (1 hour, A and B together)

These are the seams most likely to break after a merge.

| # | Check | Expect |
|---|---|---|
| 4.1 | SMS text for each template A triggers (`job_alert`, `applied`, `screening_invite`, `hired_receipt`, `rejected`) | B's text uses A's parameters correctly: wage as ₹ number, hours, km, the IST time already formatted by A. Nothing shows `{wage}` or `None`. |
| 4.2 | SMS language | Each worker gets SMS in their own language (Farhan in English, others in Hindi by default). |
| 4.3 | Indian-script SMS length | Hindi/Bengali job alerts are short enough (70 characters per SMS part). Note any that become 3+ parts. |
| 4.4 | Worker replies `2` to a job alert | `job_alerts.response = declined`; nothing for the employer. |
| 4.5 | Worker replies `2` to a screening invite | The application becomes **Worker withdrew**; the phone number disappears from the employer's view. |
| 4.6 | Worker replies `9` | No more job alerts for that worker (status `paused`). Post another matching job: they are not alerted. |
| 4.7 | Bare `1` when the worker has two open alerts | B applies to the **latest** one within 7 days and tells the worker which job. |
| 4.8 | Apply to a job whose openings are filled | `JOB_CLOSED`: no application, the worker hears that the job is filled. |
| 4.9 | B calls A's functions inside its own database transaction | A's functions commit their own work (contract 2.8). Check nothing is half-saved after an error. |
| 4.10 | `record_outcome` for a worker who was never hired | Refused (`NOT_HIRED`). B should not offer "report a problem" to people who never worked the job. |
| 4.11 | Voice tests with `SPEECH_MODE=sarvam` (restart the API) | Registration by real speech works in at least Hindi, Bengali and Tamil. Note transcription mistakes in numbers (PIN, wage). |
| 4.12 | `scan_text` on a scam transcript in Bengali or Tamil | `danger` with `money`, in about 2 to 4 s. An honest transcript is `safe`. |
| 4.13 | Live agent feed during the whole story | Every agent action appears within 2 s, with first names only and never a phone number. |
| 4.14 | `.env` on B's machine | `DATABASE_URL` uses `127.0.0.1`; `CORS_ORIGINS` includes the phone simulator's address. |

---

## 5. Admin checks (20 minutes, A)

Admin pages are for Kaam Line staff, English only, and not part of the jury demo except the Live agent feed and the Impact page.

| # | Do | Expect |
|---|---|---|
| 5.1 | Impact page right after a reset | "Not enough data yet" for median days to hire, 3-month retention and full pay; "Includes demo data" banner; Fake listings blocked = 1 (the seeded fake job). |
| 5.2 | Impact page after the story | Fake listings blocked and the counts went up; median days to hire shows a number once someone is hired. Retention stays "not enough data yet" (needs hires 3 months old). |
| 5.3 | Review queue | The "Call 9876543210" job from section 3 is there; Approve publishes it and alerts workers. |
| 5.4 | An employer opens `/admin` | Sent back to their dashboard. |

---

## 6. Known gaps: do not file these as bugs

Full list in `docs/edgecases.md`. The ones you will notice today:

- Jobs never close by themselves when their end date passes.
- One publish alerts at most the 50 nearest workers; nobody else is alerted later.
- Without `SARVAM_API_KEY`, scam text in languages other than English and Hindi is not caught.
- If Sarvam finds a scam that fits none of its six flags, it is not caught (the price of never rejecting honest jobs on a vague worry).
- Admin pages are English only. The Hindi on the employer site needs a native speaker's review.
- No "forgot password". Logging out does not cancel the token on the server.
- Distances are between PIN code centres, so two people in the same village show 0.0 km.

---

## 7. Demo rehearsal (end of day, everyone)

1. `cd backend && .venv\Scripts\python reset_demo.py --yes`
2. Run the story in section 2 once, timed, exactly as you will on stage.
3. **Without resetting**, run it again with a different new worker number and a new job. **Expect:** it works the second time too (A8's "runs twice without a fix"). If anything needs a fix to run again, that is a bug.
4. Reset again so the stage demo starts clean.
5. Record one full run as a backup video, in case the venue Wi-Fi fails (map tiles and Sarvam need the internet).
6. On demo morning: open the hosted database if you use one (free tiers pause when idle) and run `reset_demo.py`.

---

## 8. Bug log (C keeps this)

For each problem, note enough that someone else can repeat it:

| # | Section / step | What I did | What I expected | What happened | Screenshot / log | Owner (A/B) | Fixed? |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |

**When you send a bug to Claude:** include the section and step number, the exact text you typed, a screenshot, and the last lines of the API terminal (errors show there). If it is about data, add the result of the database query from that step.
