# Kaam Line: manual test checklist

For the person testing by hand. Go flow by flow. **Tick a box `[x]` only when you saw exactly that behaviour.** If something is different, leave the box empty, write a bug in the log at the end, and carry on.

- Ticking: in VS Code, change `- [ ]` to `- [x]`. On GitHub, click the box.
- **(A)** marks the employer website, matching, listing check and admin (Sanjay). **(B)** marks the phone simulator, SMS, calls and follow-ups.
- The phone-side wording below comes from `docs/README_B.md` and `templates.py`. If the real behaviour differs but still looks right, tick it and add a note rather than failing it.
- Workers get SMS in their own language. The six demo workers use **Hindi**, except **Farhan Ali (English)**. Use Farhan when you want to read the exact English text.

---

## 0. Before you start

**Where to test:** locally is faster and you can reset it yourself. The live sites behave the same but the API can be slow to wake up.

| | Local | Live |
|---|---|---|
| Employer website | http://localhost:5173 | https://kaam-line.vercel.app |
| Phone simulator | http://localhost:5174 | https://kaam-line-phone.vercel.app |
| API docs | http://localhost:8000/docs | https://kaamline-api.onrender.com/docs |

- [ ] Docker Desktop is running and `docker compose up -d` is done (local only)
- [ ] The demo data is reset: `cd backend` then `.\.venv\Scripts\python reset_demo.py --yes`. It prints `Demo database reset: 19242 pincodes, 5 employers, 9 workers, 9 jobs`. (On the live site, Sanjay resets it.)
- [ ] The API, the employer website and the phone simulator are all running and open (local: `uvicorn`, `npm run dev` in `employer-web`, `npm run dev -- --port 5174` in `phone-sim`)
- [ ] The phone simulator shows **API OK** in the top right of its panel
- [ ] A second browser window (or private window) is logged in as **admin** on **Live agent feed**, so you can watch the agents

**Logins** (demo only, password `demo1234`): employers who hire youth first, `annapurna@demo.example` and `sundar@demo.example`; then `sharma@demo.example` (verified employer, trust 80), `greenvalley@demo.example`, `admin@kaamline.demo`. Young workers: Pooja +919100000007, Rahul +919100000008, Sneha +919100000009 (see `docs/JOBS_YOUTH_AND_SCREENING.md` section 7).

**SIM numbers in the simulator:** Asha Kumari `+919100000001` (PIN 999001, construction/farm, wants ₹300+), Bablu Yadav `…002` (999001, construction, ₹400+), Chandni Devi `…003` (999002, farm/domestic), Deepak Verma `…004` (999002, electrical/construction, ₹350+), Farhan Ali `…005` (999003, factory/tailoring, English), Geeta Rani `…006` (999004, far away), **New Worker `+919876543210`** (not registered).

---

## Flow 1. Employer signs up and logs in (A)

1. Open the employer website, click **Sign up**, then click **Create account** with every field empty.
   - [ ] Each field shows its own red message; nothing is sent
2. Type `Call 9876543210 Builders` as the business name, fill the rest correctly.
   - [ ] Refused: "Business name cannot contain phone numbers, links or requests for money."
3. Use a normal business name, a new email and phone, password `password123`, and create the account.
   - [ ] You land on the dashboard: "Hello, (your name)"
   - [ ] Trust score shows **50 / 100** and "Verification pending"
4. Log out, then log in with a wrong password.
   - [ ] "Email or password is incorrect."
5. Log in with the right password.
   - [ ] Dashboard again

## Flow 2. Language and phone-size layout (A)

1. Click **हिन्दी** (top right) on the landing page, signup, dashboard, Post a job, My jobs, Applicants and Complaints.
   - [ ] Every page switches to Hindi, including buttons and form errors
   - [ ] The button now says **English**; clicking it switches back
   - [ ] After a page reload, the chosen language is kept
   - [ ] Note any Hindi that reads oddly (in the bug log)
2. Make the browser window narrow (about phone width, 360 px) on each page, in both languages.
   - [ ] No sideways scrolling; nothing cut off
   - [ ] The menu (☰) opens below the top bar

## Flow 3. An employer posts a job and workers get the SMS (A then B)

1. Log in as **sharma@demo.example**. Click **Post a job**.
2. Step 1: Construction, title `Mason helper`, description `Help our masons build a house near the temple.`, workers needed `3`. Click **Next**.
3. Step 2: daily wage `500`, start date tomorrow. Click **Next**.
4. Step 3: type `999001` and pick **Rampur**.
   - [ ] A map shows the place
   - [ ] "SMS workers will receive" shows a preview ending "Kaam Line never asks for money."
5. Click **Save as draft**, then **Check and publish**. Wait 2 to 4 seconds.
   - [ ] Result **Published**
   - [ ] "Workers alerted: **3**" (Asha and Bablu at 0 km, Deepak at 5.5 km)
6. In the phone simulator, choose **Asha Kumari** and open Messages.
   - [ ] A new job alert SMS: a 4-digit job code, "Mason helper", ₹500 per day, hours and days, Rampur, the distance, how to reply (1 apply, 2 no)
   - [ ] It ends with "Kaam Line never asks for money" (in Hindi: "काम लाइन कभी पैसे नहीं मांगती")
   - [ ] Deepak's alert shows 5.5 km; Chandni, Farhan and Geeta got **nothing**
7. Admin window, Live agent feed.
   - [ ] "Listing check passed job XXXX (risk 0)", then one "Matching sent job XXXX to …" line per worker, within about 2 seconds
8. Write the job code here: ______ (used in later flows)

## Flow 4. Fake and unfair jobs are blocked (A)

As **sharma@demo.example**, post a job for each description below (any title, PIN 999001) and click **Check and publish**.

- [ ] `Pay ₹500 registration fee to join. WhatsApp me.` → **Rejected**: asks workers to pay money, and contact/WhatsApp
- [ ] `Only male workers needed for loading.` → **Rejected**: discriminatory wording
- [ ] `Workers 16 years old can apply.` → **Rejected**: work for under-18s
- [ ] `Call 9876543210 to join the team.` → **Under review**: phone number (goes to the admin review queue)
- [ ] `Easy money, work from home!` → **Published** with a note about vague promises
- [ ] `Minor repair work on a house, paid weekly.` → **Published** (honest, not about children)
- [ ] `Deposit cement bags at the site daily.` → **Published** (honest, not about money)
- [ ] Bengali `কাজে যোগ দিতে ৫০০ টাকা রেজিস্ট্রেশন ফি জমা দিন।` → **Rejected**: asks workers to pay money (caught by Sarvam)
- [ ] Tamil `வேலையில் சேர 500 ரூபாய் பதிவு கட்டணம் செலுத்த வேண்டும்.` → **Rejected**: asks workers to pay money (Sarvam)
- [ ] An honest job written in Bengali or Tamil → **Published**

- [ ] A rejected job sends **no** SMS to anyone
- [ ] Switching to हिन्दी on a rejected job shows the reasons in Hindi
- [ ] Admin, **Impact**: "Fake listings blocked" went up by the number of rejected jobs

## Flow 5. A new worker registers by phone (B)

1. In the simulator choose **New Worker (+919876543210)**, Keypad phone mode. Dial **18000000000** and press the green key.
   - [ ] It rings, then the call cuts
   - [ ] "Kaam Line is calling you back" and an incoming call arrives
2. Answer with the green key.
   - [ ] Language menu ("हिंदी के लिए 1 दबाएँ, For English press 2 …"); `*` gives more languages
3. Choose a language, then press `1` to register (free, never asks for money), then `1` for 18 or older.
   - [ ] Each step is spoken and shown in the live transcript panel
4. Say (or type, in mock mode) a name; confirm with `1`. Say the village and district; confirm.
   - [ ] "You said ___. 1 correct, 2 say again" works both ways
5. Enter PIN `123456` (does not exist).
   - [ ] Asks again
6. Enter PIN `999001`, work `2` (construction) then `#`, distance `2` (10 km), wage `300#`, a safety word, confirm.
   - [ ] A **registered** SMS: "Welcome (name)! You are registered on Kaam Line. We will SMS matching jobs. Reply 9 to pause."
   - [ ] Right after, a **job alert** for job **4821 Mason helper** (and for the Flow 3 job, if you did Flow 3)
   - [ ] Admin feed: "Matching found N open job(s) for (first name)"
   - [ ] The safety word is **never** shown in the transcript panel or in any SMS
7. Repeat steps 1 to 3 with a new call, but press anything other than `1` at the age question.
   - [ ] The call ends politely; nothing is registered
8. Call again from the same, now registered, number.
   - [ ] No registration again: you get the menu (Flow 11)

## Flow 6. A worker applies by SMS (B then A)

1. On **Asha's** phone, open the Flow 3 job alert and reply `1`.
   - [ ] SMS: "Applied for job XXXX (Sharma Builders (demo)). Your details are shared…"
2. Reply `1` again.
   - [ ] SMS: "You have already applied for job XXXX."
3. On the employer website (Sharma), open **Applicants**.
   - [ ] Asha appears: Rampur, 0.0 km, skills, "Why matched: 0.0 km away, construction work, pays ₹500 (you asked ₹300+)"
   - [ ] **No phone number**: "Phone number is hidden until you invite this worker for screening."
   - [ ] Dashboard: "New applicants" shows 1
4. On **Bablu's** phone, reply `1 XXXX` (the job code).
   - [ ] Bablu also applies
5. On **Farhan's** phone (he was not alerted), reply `1 XXXX`.
   - [ ] No application; he is told it was not sent to him or the code is not valid
6. On any phone, reply `1 0000`.
   - [ ] "Job code 0000 not found. Check the 4-digit code and try again."

## Flow 7. Other SMS replies (B)

1. On **Deepak's** phone, reply `2` to the Flow 3 job alert.
   - [ ] "Okay, skipped job XXXX. We will send other matching jobs."
   - [ ] Deepak does **not** appear in the employer's Applicants
2. On any worker's phone, reply `hello`.
   - [ ] Help SMS: "Reply 1=Yes/Apply, 2=No, 9=Pause alerts, 0=Report fraud. Or call 18000000000."
3. On **Chandni's** phone, reply `9`.
   - [ ] "Job alerts paused. Call 18000000000 anytime to resume."
   - [ ] Post a new **farm** job at PIN 999002 as Green Valley: Chandni gets **no** alert
4. Reply with Hindi or Bengali digits (for example `१`).
   - [ ] Understood the same as `1`

## Flow 8. Screening invitation (A then B)

1. Employer, Applicants: on Asha, click **Invite for screening**. First type the place `Call 9876543210 at the gate`.
   - [ ] Refused: "The place cannot contain phone numbers, links or requests for money."
2. Choose tomorrow 10:30, place `Site office, Rampur`, click **Send invitation**.
   - [ ] Asha's status: **Invited for screening**
   - [ ] The employer now sees **Asha's phone number**
   - [ ] Asha gets a screening SMS with "10:30" and "Site office, Rampur", ending "Kaam Line never asks for money"
3. On Asha's phone reply `1`.
   - [ ] SMS: "Confirmed! Sharma Builders (demo) knows you are coming for screening."
   - [ ] On the employer's card: "Worker will come"
4. Invite **Bablu** the same way, and on his phone reply `2`.
   - [ ] SMS: "Noted that you cannot attend screening for Sharma Builders (demo)."
   - [ ] Employer: Bablu shows **Worker withdrew**, and his phone number is hidden again

## Flow 9. Hire and the wage receipt (A then B)

1. Employer: on Asha, click **Hire**, enter `450`, click **Confirm hire**.
   - [ ] Refused: "The agreed wage cannot be below the posted wage of ₹500."
2. Enter `520` and confirm.
   - [ ] Asha: **Hired**, "Agreed wage: ₹520/day"
   - [ ] Asha's SMS: "Hired by Sharma Builders (demo): Rs 520/day, 8h/day, weekly pay, starts (date). Keep this SMS."
   - [ ] Job page funnel shows Hired 1
3. Admin feed.
   - [ ] "Asha hired for job XXXX at ₹520/day; wage receipt sent."

## Flow 10. Closing a job (A then B)

1. As Sharma, post another construction job at 999001 and publish it, so Asha and Bablu get an alert. On **Bablu's** phone reply `1`.
2. Open the job and click **Close job**, then **Yes, close the job**.
   - [ ] Status **Closed**
   - [ ] Bablu (who was waiting) gets: "Update: Job XXXX is filled or closed. We will send you new matching jobs soon."
3. On Asha's phone, reply `1` to that job's alert.
   - [ ] "Sorry, job XXXX is already closed."

## Flow 11. A returning worker uses the voice menu (B)

As **Asha**, dial 18000000000 (callback, answer).

- [ ] Menu is read out (1 jobs near me, 2 my applications, 3 check a job code, 4 work or wages, 5 report a scam, 6 change details, 9 delete my data)
- [ ] `1` jobs near me: reads the nearest open matching jobs; pressing 1 applies
- [ ] `2` my applications: reads her applications and their status
- [ ] `3` then the Flow 3 job code: says the job is real and was sent to her; a made-up code: says it is not real
- [ ] `5` then a phone number: records a scam report
- [ ] `6` change details: works and saves
- [ ] `9` delete my data: asks twice before deleting (**do this last, with the New Worker number**)
  - [ ] After deleting, that worker no longer appears with name or phone on the employer's Applicants page (if they had applied)

## Flow 12. Work finished, follow-up, complaint and trust score (A and B)

1. Employer: on Asha (hired), click **Mark work finished**.
   - [ ] Status **Work finished**
   - [ ] Asha gets the check-in SMS: "Check-in from Kaam Line for Sharma Builders (demo): Did you get promised pay? Reply 1=All good, 2=Problem (we will call)."
2. In the simulator click **Run follow-ups** (demo controls).
   - [ ] Any due follow-ups are sent
3. On Asha's phone reply `2`.
   - [ ] "We are calling you now to record the wage/work issue." and a call arrives
4. Answer.
   - [ ] The call starts with **Asha's safety word** (proves it is really Kaam Line)
   - [ ] "Did you get ₹___ per day as promised? 1 yes, 2 less, 3 nothing, 4 unsafe or other problem"
5. Press `2` (less).
   - [ ] She hears the free help options (SAMADHAN portal, e-Shram helpdesk 14434)
6. Employer (Sharma), **Complaints** (reload the page).
   - [ ] "Paid less than promised", **without Asha's name**, with a reply box
   - [ ] Write a reply and send: it shows under "Your reply"
   - [ ] Dashboard (reload): trust score **70 → 60**, open complaints 1
7. Admin, **All complaints**.
   - [ ] The same complaint, with the worker's name and the employer's reply
8. Hire a **second, different** worker for Sharma first (post a new construction job at 999001, have Bablu reply `1`, invite him, he replies `1`, hire him). Then repeat steps 1 to 5 for him, answering `3` (nothing).
   - [ ] Sharma Builders is **suspended**: trust **20**, red banner on Complaints, its published jobs show **Closed**
   - [ ] Sharma can no longer post or submit jobs
9. Admin, All complaints: **Dismiss** both, then **Restore employer**.
   - [ ] Verified again, trust back to **70**
   - [ ] The jobs the suspension closed are **Published** again
10. Alternative: on another hired worker's phone reply `1` to the check-in.
    - [ ] "Glad to hear work is going well!…"; trust does not drop

## Flow 13. Scam shield (B, with A's scan_text)

1. On Asha's phone, click **Send scam SMS** (demo controls).
   - [ ] An SMS from an ordinary +91 number (for example ending 8777) asking her to pay ₹500 to confirm the job
2. Reply `0`.
   - [ ] "Fraud report noted. Report suspicious calls on Chakshu (sancharsaathi.gov.in) or 1930 if money was lost."
   - [ ] Admin, **Fraud reports** shows the number, "Reported by Asha"
3. Click **Scam call** and answer.
   - [ ] The caller does **not** say Asha's safety word
   - [ ] The caller asks for money or an OTP
   - [ ] If the transcript is checked: a warning like "Kaam Line never asks for money. Press 0 to report this." The call is **not** blocked.
   - [ ] The simulator labels it as a scam for the jury only **after** the worker acts
4. On **Bablu's** phone, report the same number (reply `0`, or menu `5` with the number).
   - [ ] Admin, Fraud reports: "Reported by 2 workers"
   - [ ] Workers alerted in the last 30 days get: "Alert: Number ending XXXX was reported for fraud. Kaam Line never asks for money or OTP." (only the last 4 digits shown)

## Flow 14. Admin screens (A)

Log in as **admin@kaamline.demo**.

- [ ] **Impact**: shows "Includes demo data"; median days to hire is a number after Flow 9; 3-month retention says "Not enough data yet"
- [ ] **Live agent feed**: new actions appear within about 2 s; **Pause** stops it; names are first names only; no phone numbers anywhere
- [ ] **Review queue**: the "Call 9876543210" job from Flow 4 is there; **Approve and publish** makes it Published and alerts workers
- [ ] **Employers**: the employer from Flow 1 is under "Waiting for verification"; **Mark verified** moves it; their trust becomes 70
- [ ] **Workers (ITI)**: search `asha` (or the last digits `0001`); **Mark ITI verified**; on the employer's Applicants, Asha shows an **ITI verified** badge
- [ ] **Fraud reports**: shows the Flow 13 reports
- [ ] Logged in as **Sharma**, opening `/admin` sends you back to the dashboard

## Flow 15. Smartphone mode (B)

Switch the simulator to **Smartphone** and repeat a short version of Flows 5, 6 and 13.

- [ ] Same number, same messages and same call carry over when switching modes in the middle of a flow
- [ ] On-screen dialer, incoming call screen, in-call keypad and chat-style messages all work
- [ ] Hindi, Bengali and Tamil text displays correctly (no boxes or question marks)

## Flow 16. The demo runs twice without a fix (everyone)

1. Reset (section 0), then run Flows 3, 5, 6, 8, 9 and 12 (steps 1 to 6) in a row, as on stage. Time it: ______ minutes.
   - [ ] Everything worked
2. **Without resetting**, run the same flows again with a new job and a different worker.
   - [ ] Everything worked again with no fixes or restarts
3. Reset again so the real demo starts clean.
   - [ ] Done

---

## Bug log

Write one row per problem. Say which flow and step, so it can be repeated.

| # | Flow / step | What I did | Expected | What happened | Screenshot | Area (A/B) | Fixed? |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |

**Known gaps: not bugs** (see `docs/edgecases.md`): jobs do not close by themselves when their end date passes; one publish alerts at most the 50 nearest workers; admin pages are English only; the hours in the Hindi SMS show as `8.0घं` (cosmetic, known); the job SMS preview on the employer site is in English while the real SMS follows the worker's language.
