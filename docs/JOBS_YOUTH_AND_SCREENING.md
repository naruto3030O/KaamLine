# Job types, rural youth and safe screening

For the Kaam Line team (A: employer website, B: phone and SMS, and whoever works on edge cases).
It says what is **built today** and what is **proposed**. Proposed parts change the shared contract
(`docs/CONTRACT.md`), so A and B agree on them before either builds them.

Problem 8.2 in one line: young rural workers can't find work that fits their skills, place and pay;
small employers take 2–3 months to hire, 40–50% of hires leave within three months, and workers
lose money to fake listings and unpaid wages.

---

## 1. Who we serve

Two kinds of worker, on the same phone line:

| Worker | Example | What they need from us |
|---|---|---|
| **Skilled worker** | a mason, an electrician, a driver | jobs near them that pay what they ask |
| **Rural youth, little or no experience** | 10th pass, 12th pass, ITI, diploma or college, first job | jobs that **take freshers**, or **give training**, close enough to travel to |

Today the system only knows the first kind: a worker says what work they *do*. A young person who has
never worked yet has nothing to say, and is never matched. Sections 2 and 3 fix that.

### What we add for youth (proposed)

1. **Education** on the worker's profile (optional, asked on the call):
   8th, 10th, 12th, ITI, diploma, graduate.
2. **Two ticks on every job** the employer posts:
   - **Freshers welcome**: no experience needed.
   - **Training given**: the employer teaches the work.
3. **"I want to learn"**: on the call a worker can say they have no skill yet but want to learn a
   type of work. They are then matched only to jobs marked *freshers welcome* or *training given* in
   that group.
4. **Matching stays fair.** It uses only distance, type of work, the wage the worker asked for, 18+,
   and now education and the two ticks. Never gender, caste or religion: we never collect them.

This also brings in ITIs and skilling centres (named in the problem): a job marked *training given*
is effectively an apprenticeship.

---

## 2. Job types: 8 groups, 48 roles (proposed)

**Why two levels:** on a call nobody remembers more than about 6 options. So the call reads
**groups** first, then only the roles inside the group the person picks. The website shows the same
list grouped.

Today there are 11 flat categories (`farm`, `construction`, `factory`, `shop`, `delivery`, `driving`,
`electrical`, `plumbing`, `tailoring`, `domestic`, `other`). The table below replaces them; the last
column says where each old one goes, so no existing job or worker is lost.

| # | Group | Roles (code, Hindi) | Old category |
|---|---|---|---|
| 1 | **Construction** निर्माण | `mason` राजमिस्त्री · `construction_labour` निर्माण मज़दूर · `painter` पेंटर · `carpenter` बढ़ई · `welder` वेल्डर · `tile_fitter` टाइल/मार्बल मिस्त्री | construction |
| 2 | **Farming and animals** खेती और पशुपालन | `farm_worker` खेत मज़दूर · `harvest` फ़सल कटाई (मौसमी) · `dairy` डेयरी/पशु देखभाल · `poultry` मुर्गी पालन · `nursery` नर्सरी/बागवानी · `tractor_driver` ट्रैक्टर चालक | farm |
| 3 | **Driving and delivery** गाड़ी और डिलीवरी | `driver` ड्राइवर (कार/जीप) · `truck_driver` ट्रक चालक · `erickshaw` ई-रिक्शा/ऑटो · `delivery` डिलीवरी · `loader` लोडिंग-अनलोडिंग | driving, delivery |
| 4 | **Repair and technical (ITI)** मरम्मत और तकनीकी | `electrician` बिजली मिस्त्री · `plumber` प्लंबर · `mobile_repair` मोबाइल रिपेयर · `ac_repair` AC/फ़्रिज रिपेयर · `pump_mechanic` मोटर/पंप मैकेनिक · `bike_mechanic` बाइक मैकेनिक · `solar_fitter` सोलर पैनल फ़िटर | electrical, plumbing |
| 5 | **Factory and warehouse** फ़ैक्टरी और गोदाम | `machine_operator` मशीन ऑपरेटर · `packing` पैकिंग · `factory_helper` फ़ैक्टरी हेल्पर · `fitter` फ़िटर/टर्नर (ITI) · `quality_check` क्वालिटी जाँच · `warehouse` गोदाम का काम | factory |
| 6 | **Shop and office** दुकान और ऑफ़िस | `shop_sales` दुकान सेल्स · `cashier` कैशियर/बिलिंग · `computer_operator` कंप्यूटर ऑपरेटर/डेटा एंट्री · `bank_mitra` CSC/बैंक मित्र · `telecaller` टेलीकॉलर · `field_sales` फ़ील्ड सेल्स | shop |
| 7 | **Beauty, tailoring and home** ब्यूटी, सिलाई और घर | `beauty_parlour` ब्यूटी पार्लर · `tailor` सिलाई/बुटीक · `cook` रसोइया · `house_help` घरेलू काम · `care_giver` बच्चों/बुज़ुर्गों की देखभाल · `cleaning` सफ़ाई | tailoring, domestic |
| 8 | **Hotel, health and security** होटल, स्वास्थ्य और सुरक्षा | `hotel_helper` होटल/ढाबा हेल्पर · `waiter` वेटर · `ward_helper` अस्पताल वार्ड हेल्पर · `nursing_assistant` नर्सिंग असिस्टेंट · `pharmacy_helper` दवा दुकान हेल्पर · `security_guard` सुरक्षा गार्ड | – |
| – | **Other** अन्य | the worker says it in their own words; an admin maps it to a role later | other |

**Matching rule:** a job has exactly one role. A worker can choose roles, or a **whole group**
("any construction work"), which matches every role in it.

---

## 3. Registration call: how a worker tells us their work (proposed)

```
AI:  आप कौन सा काम कर सकते हैं? अपने शब्दों में बताइए,
     जैसे ड्राइवर, ब्यूटी पार्लर, बिजली का काम।
       │
       ├── says a job ("parlour ka kaam") ─────────► AI maps it to a role, confirms:
       │                                              "ब्यूटी पार्लर। सही है? 1 हाँ, 2 नहीं"
       │
       ├── "मुझे कोई काम नहीं आता, सीखना है" ──────► "I want to learn" path:
       │                                              asks the group, then education
       │
       └── stuck twice, or asks "कौन-कौन से काम हैं?"
             │
             ▼
           AI reads the 8 GROUPS (saved audio, ~25 s):
           "सही काम सुनते ही उसका नाम बोलें या नंबर दबाएँ।
            1 निर्माण, 2 खेती, 3 गाड़ी और डिलीवरी, ..."
             │
             ▼
           picks a group  ──► AI reads only that group's 5–7 roles (saved audio, ~15 s)
             │
             └── "पूरी सूची SMS पर चाहिए? 9 दबाएँ" ──► SMS with the 8 groups (below)
```

Rules for this call:

- **Ask openly first.** Most people simply say their work; B's AI already understands free speech.
  The lists are only a fallback.
- **The worker can interrupt at any time** ("barge-in"): saying a job name or pressing its number
  stops the list. The AI says this once, before the list. This works better than pausing every 10
  items, because nobody keeps 10 options in their head on a call.
- **Short lists:** never more than 8 items in one go.
- **More than one job:** after a choice, "कोई और काम भी? 1 हाँ, 2 बस" (up to 3).
- **Then:** education (youth) and how far they will travel. **The call does not ask for a wage** (decided
  2026-12-13, see below).

### Why the call does not ask "how much do you want per day?"

Decided by the team after testing the call on 2026-12-12/13. Many rural workers do not know what their
work is worth and cannot name a number on a call, but they can judge a concrete offer. The job SMS shows
the wage first, so a worker who replies **1** has accepted that wage; one who replies **2** has not. So
matching no longer filters by wage (every worker's minimum is 0).

Because workers no longer state a floor, the system protects them from low offers instead:

- **Built (A, 2026-12-13):** the listing check sends a job to **admin review** if its wage, counted for an
  8-hour day, is **below 60% of the usual wage** for that type of work (₹200 for 8 hours of construction,
  where ₹500 is usual, goes to review; ₹160 for a 4-hour half day does not). The employer sees the reason in
  their language. On its own it never rejects a job: an admin decides. The usual wages in
  `backend/app/services/listing_config.py` are demo values; for a real launch, use each state's notified
  minimum wage per type of work.
- **Proposed (B, optional):** the job SMS shows the usual range, e.g. "Rs 500/day (usual here: Rs 450-550)",
  so the worker has a reference without being asked anything.

### Saved audio instead of new speech every time

Every sentence that never changes (the opening question, the 8 groups, each group's roles,
"you can stop me any time") is generated by Sarvam **once per language** and stored as an audio file.
That is about **12 clips × 11 languages = 132 files**, made once. Sarvam then only speaks what really
changes (a name, a job's details). Calls get cheaper and start faster. B's voice pipeline already
has an audio cache to build on.

### The job list by SMS

A Hindi SMS part holds only about 70 characters, so all 48 roles would be about 9 SMS per person.
Instead we send the **8 groups** (2 short SMS), and the worker replies with a group number to get
that group's roles:

```
काम लाइन: काम के समूह। नंबर भेजें:
1 निर्माण 2 खेती 3 गाड़ी/डिलीवरी 4 मरम्मत/ITI
5 फ़ैक्टरी 6 दुकान/ऑफ़िस 7 ब्यूटी/सिलाई/घर
8 होटल/स्वास्थ्य/सुरक्षा
```

---

## 4. Where the job is: names, not PIN codes

**Built today (2026-12-12):** the employer types a PIN code or an area name and **picks the exact
locality** (110030 lists Mehrauli, Lado Sarai, Ghitorni, ...). All 19,238 Indian PIN codes are loaded.
The job alert SMS shows that **locality name and the distance**, never the PIN code:

> Job 4821: Mason helper, Rs 500/day, 8h x 6d, **Mehrauli (5.5 km)**. ...

**Proposed: a landmark.** People find places by landmarks, not PIN codes. The employer adds one
short landmark when posting ("near Qutub Minar metro gate 2"), and the alert shows
"Mehrauli, near Qutub Minar". About 30 characters, so the SMS stays short.

**The full address is NOT in the job alert**, on purpose. The alert goes to up to 50 people before
anyone has agreed to anything. Sending an employer's exact site, or a family's home address for a
house-help job, to 50 strangers is unsafe for the employer, and a fake listing could use it to lure
people. The full address goes only to the one worker who confirms a screening (next section).

---

## 5. Screening: how a worker reaches the employer, safely

### Built today

1. The worker replies **1** to the job alert. A consent record is written first; the employer now
   sees the applicant **without** the phone number.
2. The employer clicks **Invite for screening**, enters a date, time and place.
   The place text is checked: no phone numbers, links or fees allowed in it.
3. At that moment the employer **sees the worker's phone number**, and the worker gets an SMS with the
   business name, date and time (IST) and the place. The worker replies **1** (I'll come) or **2**
   (I can't).
4. After the **last day to apply**, nobody new can apply, but invites, screening and hiring for
   people who already applied carry on.

### Proposed: exact location in two steps, with safety rules

```
 Employer invites                     Worker                          Kaam Line
 ───────────────                      ──────                          ─────────
 date, time (daytime only),
 address, landmark  ───────────────►  SMS 1 (invite):
                                      business ✓ verified, trust 80,
                                      area + landmark, date, time,
                                      "Reply 1 to come, 2 if you can't"
                                         │
                                         │ replies 1
                                         ▼
                                      SMS 2 (only now):
                                      full address + landmark,
                                      employer's number,
                                      safety lines (below)
                                                                      2 h after the time:
                                                                      "Did you reach safely?
                                                                       1 yes, 2 there was a problem"
                                                                      2 → call back + complaint
```

**Safety rules**

| Rule | Why |
|---|---|
| Full address only in SMS 2, after the worker says yes | the address reaches one person who agreed, not 50 |
| Screening only between **8 AM and 6 PM** (the invite form refuses other times) | no late-night meetings |
| Invite shows **verified** and the **trust score** | the worker can judge before going |
| Suggest a **public or work place** (site office, shop, panchayat bhawan), not a private room, for a first meeting | a known place is safer; for house-help jobs, the home is the work place, so we only advise |
| SMS 2 always says: "**Never pay anything.** Tell a family member where you are going. You may bring someone with you. Problem? Call 1800 1800 or reply 0." | the commonest scams ask for a fee at the meeting |
| The worker gets the employer's number only in SMS 2, and only for a **verified** employer | so they can call if lost, without giving every number to everyone |
| **Check-in** two hours after the screening time; "2" starts the existing complaint call | someone notices if it went wrong |
| The place and address text pass the same scam check as job text (contact details, fees) | already built for the place field |

---

## 6. Long-term jobs and how workers are paid

**Built (A, 2026-12-13).** Many rural youth want a steady job, not a few days of work. When an employer
posts a job they now say:

| Question on Post a job | Choices | What the worker gets |
|---|---|---|
| How long is the job? | A few days · Seasonal (1–3 months) · Long-term (no end date) | "Long-term job" or "Seasonal job" in the SMS, so a youth looking for steady work can spot it |
| Is the pay per day or per month? | Per day · Per month | The pay as offered: "Rs 12000/month" or "Rs 500/day". The form shows the per-day value ("about ₹462 a working day") |
| How will you pay the worker? | UPI · Bank transfer · Cash | The method is in the hiring receipt SMS. The form explains that UPI or bank keeps a record of every payment, which protects both sides in a dispute |
| Extras | Training given · PF / ESI provided | "Training given" in the SMS. A long-term job with training is effectively an apprenticeship |

How the money reaches the worker: **the employer pays the worker directly**, by the method chosen. Kaam Line never
touches money (that is a core promise). What Kaam Line does:

1. **Receipt:** on hiring, the worker gets an SMS with the agreed pay (per day or per month), the payment method,
   how often they are paid and the start date. For a monthly job the employer agrees a monthly salary, and it
   cannot be below the posted one.
2. **Follow-up calls** ask whether the worker was paid properly; "paid less" or "not paid" becomes a complaint,
   which lowers the employer's trust score (below 60 they cannot post jobs).
3. **Low-wage check:** a monthly salary is judged by its per-day value, like any other job.

**Still for B (phone and SMS):** use the new `pay` text and `job_length` in the `job_alert` and `hired_receipt`
templates (`docs/CONTRACT.md` 2.8), and for monthly jobs time a follow-up after the first payday.

---

## 7. Demo data for testers (rural youth first)

`backend/reset_demo.py` loads this (all names and numbers invented). Password for every account: `demo1234`.

**Employers who hire youth (listed first, also first in Dev Mode):**

| Login | Business | Jobs |
|---|---|---|
| `annapurna@demo.example` | Annapurna Mart, Meena Gupta | 6101 **Shop assistant, freshers welcome**: ₹11,000/month, long-term, training, bank transfer (Rampur) · 6102 **Festival season delivery helper**: ₹450/day, seasonal, UPI (Rampur) |
| `sundar@demo.example` | Sundar Silai & Beauty, Kavita Yadav | 6201 **Beauty parlour helper, we train you**: ₹8,000/month, long-term, training, UPI (Sitapur Khurd) · 6202 **Tailoring trainee**: ₹7,500/month, long-term, training, PF/ESI, bank (Bazaar Town) |

The older demo employers (Sharma Builders, Green Valley Farms) and the admin stay as they were.

**Young first-job seekers (workers):** none of them states a wage; they judge each offer.

| Name | Phone | Village | Looks for | Jobs near me (phone menu) |
|---|---|---|---|---|
| Pooja Kumari | +919100000007 | Sitapur Khurd (999002) | shop, tailoring, other | 6201, 6101, 5311, 6202 |
| Rahul Verma | +919100000008 | Rampur (999001) | shop, delivery | 6102, 6101 |
| Sneha Patel (English) | +919100000009 | Bazaar Town (999003) | other, tailoring | 5311, 6202, 6201 |

### To do for B (phone simulator)

- [ ] Add Pooja, Rahul and Sneha to the phone simulator's demo users, at the **top** of the list (young
      first-job seekers first), so a tester can open their phone in one tap.
- [ ] Check their "jobs near me" in the call: the youth jobs above should be read out with pay as offered
      ("12,000 rupees a month"), "long-term" and "training given" (see `docs/CONTRACT.md` 2.8: `pay`, `job_length`,
      `training_given`).
- [ ] Use `{pay}` and the job length in the `job_alert` and `hired_receipt` SMS templates.
- [ ] A demo story for testers: Rahul calls, hears "Shop assistant, freshers welcome, 11,000 rupees a month,
      long-term, training given", applies with code 6101; Meena (Annapurna Mart) invites him and hires him on a
      monthly salary; Rahul gets the receipt SMS.

---

## 8. What changes in the code

**Contract changes for A and B to agree on (proposed)**

- `jobs.category` → `jobs.role` with the 48 codes above, plus `group` derived from the role.
  Existing data is moved with the mapping in section 2.
- `workers.categories` → roles and/or whole groups.
- New: `workers.education`, `jobs.freshers_ok`, `jobs.landmark` (`jobs.training_given` is already built, section 6),
  `applications.screening_address`.
- SMS templates: `job_alert` gains `landmark`; `screening_invite` is split into the invite and a
  `screening_details` SMS (address, employer number, safety lines) sent after the worker replies 1;
  new `screening_checkin`; new `job_groups` and `job_roles` lists.

**A (employer website)**

- Post a job: grouped role list, *freshers welcome* tick, landmark (*training given* is built).
- Screening invite: address and landmark fields, daytime-only times.
- Matching by role, whole-group match, the youth rules, education.
- Usual-wage table per role for the listing check; the 48 role names in all 11 languages.

**B (phone and SMS)**

- The call flow in section 3, barge-in, the saved audio clips, the group SMS.
- The AI's word list per role ("parlour", "makeup", "salon" → `beauty_parlour`).
- The two-step screening SMS and the check-in.

**Still to decide together**

1. Are 8 groups and 48 roles right for our demo districts, or should some roles go or be added?
2. Should "I want to learn" workers also get jobs that are *not* marked freshers welcome?
3. Is 8 AM to 6 PM right for screenings, or should the employer be able to choose a wider window?
4. ~~Should the call ask the worker's least acceptable daily wage?~~ Decided: no (see section 3). Still
   open: should the SMS show the usual wage range?
