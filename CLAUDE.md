# Kaam Line

Free job line for rural youth on any phone. Workers register by voice; employers post jobs on a website; checked jobs reach matching workers by SMS; worker details go to an employer only after the worker presses 1. Workers never pay.

Team eldenlords, problem 8.2. **A** (Sanjay) = employer website, matching, listing check, admin. **B** = phone simulator, SMS, voice, follow-ups.

## Source of truth
`docs/CONTRACT.md` (shared contract), `docs/README_A_Employer_Website.md` (A's work). Read both at the start of every session.

## Ownership rules
- One repo, one backend, one database. Frontends never talk to each other; they only call the backend.
- A owns: `employer-web/`, `backend/app/routers/employer/`, `backend/app/routers/admin/`, `backend/app/services/{matching,listing_check,applications,complaints}.py`, `backend/tests/test_a_*.py`.
- B owns: `phone-sim/`, `backend/app/routers/phone/`, `backend/app/services/{sms,templates,ivr,sarvam,followup,shield}.py`, `backend/tests/test_b_*.py`.
- Shared (change only in Phase 0 or by agreement): `CLAUDE.md`, `docs/CONTRACT.md`, `docker-compose.yml`, `.env.example`, `db/`, `backend/requirements.txt`, `backend/app/main.py`, `backend/app/core/`, `backend/app/models.py`.
- Never rename a table, column, status value, endpoint or function from the contract. If a change is needed, edit `docs/CONTRACT.md`, tell the other person, commit it separately.
- Branches: `feat/employer` (A), `feat/phone` (B). Merge to `main` at every milestone.

## Conventions
- Phones `+91XXXXXXXXXX`; money whole rupees/day; times UTC in DB, IST in UI.
- Errors: `{"error": {"code": "JOB_CLOSED", "message": "..."}}`.
- Every agent action calls `log_event(...)` from `core/events.py`.
- Stubs contain the text `STUB` so `grep -rn "STUB" backend/app` finds them.
- Never commit `.env`. The Sarvam key never goes in a frontend.
- Do not add Co-Authored-By or any Claude attribution to commits or PRs.
