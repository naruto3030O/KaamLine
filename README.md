# Kaam Line

Free job line for rural youth on any phone. See `docs/CONTRACT.md` (shared contract), `docs/README_A.md` (employer side) and `CLAUDE.md`.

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
