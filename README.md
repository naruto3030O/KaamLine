# Kaam Line

Free job line for rural youth on any phone. See `docs/CONTRACT.md` (shared contract), `docs/README_A_Employer_Website.md` (employer side) and `CLAUDE.md`.

- **Merging the phone simulator (B):** `docs/MERGE_GUIDE_FOR_B.md`
- **Testing after the merge:** `docs/TEST_PLAN.md`
- **Manual test checklist (tick boxes, flow by flow):** `docs/MANUAL_TEST_CHECKLIST.md`
- **Deploying for the demo:** `docs/DEPLOY.md`
- **Known edge cases and decisions:** `docs/edgecases.md`
- **Job types (8 groups, 48 roles), rural youth and safe screening:** `docs/JOBS_YOUTH_AND_SCREENING.md`

## Requirements
- **Python 3.11 or newer** (developed and tested on Python 3.14.6; dependency versions in `backend/requirements.txt` are pinned to that run)
- Docker (PostGIS 16 database), Node 20+ (frontends, later phases)

## Run
```bash
cp .env.example .env
docker compose up -d
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && python seed_demo.py
uvicorn app.main:app --reload          # API docs at http://localhost:8000/docs
python -m pytest                       # needs the database running
```

## Employer website
```bash
cd employer-web && npm install && npm run dev   # http://localhost:5173  (English/हिन्दी toggle in the header)
```

## Demo
```bash
cd backend && python reset_demo.py --yes        # back to the demo starting state (deletes all data; demo mode, local DB only)
```
Demo logins: `sharma@demo.example`, `greenvalley@demo.example` (employers), `admin@kaamline.demo` (admin), password `demo1234`. Demo data only.

## End-to-end test (A's happy path)
```bash
pip install -r e2e/requirements.txt && python -m playwright install chromium   # once, in the backend venv
python e2e/run.py --runs 2      # starts the API and website if needed; runs the happy path twice
```

## Sarvam (listing check second opinion)
Set `SARVAM_API_KEY` in `.env` to let Sarvam's LLM review each listing in any Indian language. Without it the rules decide alone.
`SARVAM_LIVE=1 python -m pytest tests/test_a_sarvam_live.py -v -s` (from `backend/`; PowerShell: `$env:SARVAM_LIVE=1` first) checks the live API with Bengali and Tamil examples. It is skipped otherwise, so normal test runs spend no credits.
