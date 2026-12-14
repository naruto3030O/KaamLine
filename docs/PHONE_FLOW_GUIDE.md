# Kaam Line — Simple End-to-End Phone & SMS Flow (Pooja Example)

This is a simple, step-by-step guide showing how a worker (**Pooja Kumari, `+919100000007`**) uses Kaam Line from registration to getting hired, checking schemes, filing complaints, and staying safe from scams.

---

## Before You Start

- **Number to dial:** `18001800`
- **Check connection:** Top-right of the simulator shows a green dot + **Connected**.
- **Repeat any question:** Press **`*`** during a call to hear the current question again.
- **Fix a wrong PIN digit:** Press **`*`** while typing the 6-digit PIN to erase the last digit.

---

## Step 1: First-Time Registration (New Worker Flow)

*(You can test this with a fresh number by clicking **`+ New`** next to the worker dropdown.)*

1. **Missed call & callback:** Dial **`18001800`** and press Call. The call rings, cuts, and Kaam Line calls you back. Answer the call.
2. **Choose language:** Press **`1`** for Hindi *(or `2` for English, `3` for Punjabi, `4` for Kannada)*.
3. **Consent:** Kaam Line says it is free and never asks for money or OTP. Press **`1`** to register.
4. **Age check:** Press **`1`** to confirm you are 18 or older. *(If someone presses `2`, the call ends politely without creating an account.)*
5. **Name:** Say **`Pooja`** (or type it in the box below the phone) -> system repeats it -> press **`1`** to confirm.
6. **Area / Village:** Say **`krishna nagar`** -> press **`1`** to confirm.
7. **PIN code & mismatch check:**
   - Enter **`110055`** -> system warns that `110055 (Pahar Ganj)` does not match `krishna nagar` -> press **`2`** to re-enter.
   - Enter **`110051`** -> system confirms `110051 (Krishna Nagar, East Delhi)` -> press **`1`**.
8. **Resume if call drops:**
   - If you end the call now and dial **`18001800`** again, Kaam Line welcomes Pooja back, says *"Your registration is not complete yet"*, and continues straight from the **Work** question without asking name/PIN again.
9. **Work & Beginner (Youth) option:**
   - At the Work question, say **`10th pass hu kaam chahiye`** -> system offers 3 beginner-friendly jobs.
   - Press **`9`** to hear all 8 work groups -> press **`2`** (Farming) -> press **`2`** (Harvest / फ़सल कटाई) -> press **`1`** to confirm -> press **`1`** to move forward *(or press `2` to add another type of work)*.
10. **Travel distance:** Say **`10km`** -> press **`1`** to confirm.
11. **Daily hours:** Say **`8`** -> press **`1`** to confirm.
12. **Days per week:** Press **`2`** (6 days/week) -> press **`1`** to confirm.
13. **Done + Instant SMS Alerts:**
    - Call ends with registration confirmation.
    - Open **Messages**: you immediately receive the **Welcome SMS**, followed by **Job Alert SMS** for open matching jobs near `110051` (for example jobs `1695` and `2727`).

---

## Step 2: Update Profile (`Menu 3`)

*(Now select **Pooja Kumari `+919100000007`** in the worker dropdown.)*

1. Dial **`18001800`** -> you now reach the **Main Menu**.
2. Press **`3`** (Update details):
   - Press **`1`** -> say **`krishna nagar`** (updates address).
   - Press **`1`** (change another detail) -> press **`2`** -> enter **`110051`** (updates PIN).
   - Press **`1`** -> press **`3`** -> say **`10`** (updates travel distance).
   - Press **`1`** -> press **`4`** -> say **`farm work`** (updates work type).
3. Press **`0`** to go back to the Main Menu and end the call.

---

## Step 3: Employer Posts a Job -> Pooja Gets Alert & Applies (`Menu 1` or SMS)

1. **Employer posts job `2727` (`khet ke kaam`, Farm, `110051`, ₹500/day, `2026-12-17` to `2026-12-31`):**
   - Within 2–3 seconds, Pooja receives a **`job_alert` SMS** in Messages with job title, place (`Krishna Nagar`), distance (`0 km`), pay (`Rs 500/day`), hours/days, employer trust, and how to reply (`2727-01` apply / `2727-02` skip).
2. **Pooja applies (two ways):**
   - **By Voice Call:** Dial **`18001800`** -> press **`1`** (New jobs near me) -> hear `khet ke kaam, 500 Rs/day, 0.0 km` -> press **`1`** to apply *(or `2` for next job, `3` to receive the full job alert by SMS)*.
   - **By SMS:** Reply **`2727-01`** (or **`1 2727`**) in Messages.
3. **Confirmation SMS:** Pooja receives a detailed **`applied` SMS** showing code `2727`, employer name (`Annapurna Mart`), job title (`khet ke kaam`), place (`Krishna Nagar`), pay (`Rs 500/day`), and hours/days.

---

## Step 4: Employer Invites & Hires Pooja (`Menu 6` + Live SMS Sync)

1. **Employer sends Screening Invite (`16 Dec, 5:50 PM` at `krishna nagar delhi`):**
   - Within 2–3 seconds, Pooja gets the **Screening Invite SMS**.
   - Reply **`1`** in SMS to confirm she will attend *(or `2` to decline)*.
   - Dial **`18001800`** -> press **`6`** (My applications) -> hears `"khet ke kaam (2727): shortlisted for screening"`.
2. **Employer Hires Pooja (`₹500/day`, `Cash`):**
   - Within 2–3 seconds, Pooja gets the **Hired Receipt SMS** (`Rs 500/day, 8h/day, daily pay, in Cash, starts 2026-12-17`).
   - Dial **`18001800`** -> press **`6`** (My applications) -> hears `"khet ke kaam (2727): hired"`.

---

## Step 5: Already-Hired Protection (New Job `1695` Posted While Pooja Is Hired)

Now suppose the employer posts another Farm job **`1695`** (`khet mai kaam`, `2026-12-16` to `2026-12-31` in `110051`):

1. **Alerts go only to free workers:** Unhired workers in `110051` (like a newly registered worker) get the alert SMS automatically, while **Pooja is skipped** because she is already hired on overlapping dates (`2727`).
2. **If Pooja still tries to look for jobs or apply:**
   - **Dial `18001800` -> Press `1` (Jobs near me):** System tells her: *"You are already hired for job 2727 (khet ke kaam). You can apply for another job only after finishing that work."*
   - **Dial `18001800` -> Press `4` (Apply by code) -> Enter `1695`:** Warns she is already hired on `2727` and refuses if she presses `1`.
   - **Reply `1 1695` (or `1695-01`) via SMS:** System replies with an SMS saying she is already hired on `2727`.
   - **Reminder calls:** Clashing reminder calls are also not sent while she is hired.

*(Once the employer clicks **Mark work finished** on job `2727`, Pooja can receive job alerts and apply again.)*

---

## Step 6: File a Complaint & Check Status (`Menu 2` -> `Menu 5`)

1. Dial **`18001800`** -> press **`2`** (File a complaint).
2. Pick which job the complaint is about (or press **`0`** for a general complaint).
3. **Give the complaint (either way works):**
   - **Press a number** on the keypad (`1` = paid less, `2` = not paid, `3` = unsafe work), **OR**
   - **Speak / type** the complaint in your own words.
4. System gives a **4-digit complaint code** on the call and sends it by SMS.
5. **Check reply later:** Dial **`18001800`** -> press **`5`** -> type the **4-digit complaint code** on the keypad -> system reads the current status and any reply from the employer.

---

## Step 7: Government Schemes (`Menu 7` & SMS)

1. Dial **`18001800`** -> press **`7`** (Government schemes).
2. System speaks a short **2–3 line summary** of the best matching scheme for Pooja (e.g., `PM-KISAN`, `PM MUDRA`, `MGNREGA / VB-G-RAM-G`) and **immediately sends full details, eligibility condition, and the nearest Cyber Cafe / CSC link to her SMS Inbox**.
3. Press **`1`** on the call (or reply **`1`** to the SMS) to hear/receive the next scheme, or **`0`** for Main Menu.
4. *(Shortcut in simulator: click **Government scheme SMS -> Start** on the right panel.)*

---

## Step 8: Scam Shield, SMS Pause/Resume & Smartphone Mode

1. **Fake Scam SMS:** Click **A scam SMS arrives -> Start** -> Pooja receives a fake `+919999888777` SMS asking for ₹500 -> reply **`0`** -> gets fraud confirmation with helpline `1930` and Chakshu portal.
2. **Fake Scam Call:** Click **A scam call rings -> Start** -> answer -> notice **no safety word** -> press **`5`** -> `"Good catch! Scam reported."` *(If a 2nd worker also reports `+919999888777`, all alerted workers get a warning SMS showing the last 4 digits `8777`.)*
3. **Pause & Auto-Resume:** Send SMS **`9`** to pause job alerts. Whenever Pooja calls **`18001800`** again, alerts turn back on automatically. Send **`hello`** for SMS help.
4. **Smartphone Mode:** Toggle **Keypad / Smartphone** on the side of the phone -> Pooja's number and all SMS messages carry over seamlessly.
