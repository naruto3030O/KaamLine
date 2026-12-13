# Deploying Kaam Line for the demo

Do this **after** B's phone simulator is merged into `main` (`docs/MERGE_GUIDE_FOR_B.md`), so both websites go live together. It takes about an hour the first time. All three services have free plans; you need an account on each (sign in with GitHub).

```
employer-web (Vercel)  ──►  API (Render, Docker)  ◄──  phone-sim (Vercel)
                                │         │
                    Postgres + PostGIS   Sarvam AI (key only on Render)
                       (Supabase)
```

What is already in the repo and tested:
- `backend/Dockerfile`: the API image. Built and run locally with `PORT`, `DATABASE_URL` and `CORS_ORIGINS` from the environment, the way Render runs it.
- `render.yaml`: Render blueprint for the API.
- `employer-web/vercel.json`: makes page reloads on routes like `/jobs/12` work on Vercel.
- `backend/reset_demo.py --create-schema`: creates the tables in a brand-new database and loads the demo data.

---

## 1. Database: Supabase (15 minutes)

1. supabase.com, then **New project**. Pick the Mumbai region (closest to the users). Save the database password.
2. **Database > Extensions**: turn on **postgis**.
3. **Connect** (top of the project page): copy the **Session pooler** connection string. Use the pooler, not "Direct connection": the direct one is IPv6-only on the free plan and often fails from home networks.
4. Turn it into our format: change the start to `postgresql+psycopg://` and add `?sslmode=require` at the end:
   ```
   postgresql+psycopg://postgres.abcd:YOUR-PASSWORD@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```
5. From your laptop, create the tables and load the demo data into it (PowerShell, from `backend/`):
   ```powershell
   $env:DATABASE_URL="<the string from step 4>"
   .\.venv\Scripts\python reset_demo.py --yes --remote --create-schema
   Remove-Item Env:DATABASE_URL        # back to your local database
   ```
   **Expect:** `Created the tables from db/schema.sql.` then `Demo database reset: 19242 pincodes, 5 employers, 9 workers, 9 jobs`.
   If `CREATE EXTENSION postgis` fails here, step 2 was skipped.

## 2. API: Render (15 minutes)

1. render.com, then **New > Blueprint**. Pick the GitHub repo. Render reads `render.yaml` and proposes the `kaamline-api` service.
2. Fill in the secret values it asks for:
   - `DATABASE_URL`: the string from 1.4
   - `JWT_SECRET`: a long random string. In PowerShell: `-join ((48..57)+(97..122) | Get-Random -Count 48 | % {[char]$_})`
   - `SARVAM_API_KEY`: the team key (**only here**, never in Vercel)
   - `CORS_ORIGINS`: leave as `http://localhost:5173` for now; you fill in the real website addresses in step 4
   - `SIMULATOR_KEY`: any new random string; the phone simulator must send the same value (`VITE_SIM_KEY`, step 3)
3. Create. The first build takes about 5 minutes.
4. Open `https://<your-api>.onrender.com/health`. **Expect:** `{"ok":true}`. Then `/docs` shows the API.

## 3. Websites: Vercel (10 minutes each)

**Employer website (A):**
1. vercel.com, then **Add New > Project**, and import the repo.
2. **Root Directory:** `employer-web`. Framework: Vite (detected).
3. **Environment Variables:** `VITE_API_URL` = `https://<your-api>.onrender.com` (no slash at the end).
4. Deploy. You get an address like `https://kaamline-employer.vercel.app`.

**Phone simulator (B):** the same steps with Root Directory `phone-sim`, the same `VITE_API_URL`, and `VITE_SIM_KEY` = the same value as `SIMULATOR_KEY` on Render (the simulator sends it with every request; both default to `dev-sim-key`, so set a new value for the hosted demo).

A change to `VITE_API_URL` only takes effect after a **redeploy** (the address is built into the site).

## 4. Connect them (5 minutes)

1. Render, kaamline-api, **Environment**: set `CORS_ORIGINS` to both website addresses, comma-separated, no spaces or slashes:
   ```
   https://kaamline-employer.vercel.app,https://kaamline-phone.vercel.app
   ```
2. Save. Render restarts the API.

## 5. Check it works (10 minutes)

| Do | Expect |
|---|---|
| Open the employer website, log in as `sharma@demo.example` / `demo1234` | The dashboard with "Open jobs 2". If login says "Cannot reach the server", check `VITE_API_URL` (step 3) and `CORS_ORIGINS` (step 4). |
| Reload the page on `/jobs` | The page loads (not a 404), thanks to `vercel.json`. |
| Post a job at PIN 999001 and Check and publish | Published, "Workers alerted: 3". Takes 2 to 4 s (Sarvam). |
| Post "Pay ₹500 registration fee to join" | Rejected with reasons. |
| Toggle हिन्दी | Works as locally. |
| Open the phone simulator, open Asha's number (+919100000001) | The job alert SMS from the job above. |
| Admin, Live agent feed | Your actions appear. |

Then reset it, so the jury starts from clean data (step 1.5 again).

---

## Demo-day notes

- **Render's free API sleeps** after about 15 minutes without visitors; the first request then takes about a minute. Open the employer website **5 minutes before judging**.
- **Supabase free projects pause** after about a week without use. Open the Supabase dashboard the day before and on the morning.
- **Reset the hosted data** on the morning (step 1.5). The same command with your local `DATABASE_URL` resets your laptop.
- **Sarvam credits**: every job check and every voice step uses them. Check the balance the day before.
- Keep the **local setup working too** (`docker compose up -d` and the three `npm run dev` / `uvicorn` commands), as a fallback if the venue internet is bad. The backup video is the last fallback.

## Security notes for a public demo

- The demo passwords (`demo1234`) are in the code. **Anyone who has the website address and reads the repo can log in as admin.** Fine for judging; do not post the address publicly. Before a real launch: change `seed_demo.py` and the admin account.
- `DEMO_MODE=true` keeps the scam-demo and run-follow-ups endpoints on. They are needed for the demo, but turn it off for anything real.
- `JWT_SECRET` must be your long random string, never `change-me`.
- The Sarvam key lives only in Render's settings: never in Vercel, never in the repo.
- Telephone and SMS remain simulated. A real line needs a telephony provider and DLT registration (see the README's "Be ready for these questions").


## Update of 2026-12-12: real PIN codes, last day to apply, trust block

The live database needs two new `jobs` columns and the 19,238 real PIN codes **before** the new API runs.
Nothing is deleted. From `backend/`, in PowerShell, with the Supabase connection string:

```powershell
$env:DATABASE_URL="postgresql+psycopg://...?sslmode=require"
.\.venv\Scripts\python load_pincodes.py --remote
Remove-Item Env:DATABASE_URL
```

It prints `Migrations applied. PIN codes: 4 before, 19242 now.` Then deploy the API (Render) and the websites (Vercel).

## Speed: run the API next to the database

Supabase is in Mumbai. A Render service created without a region runs in Oregon (USA), so every database
query crosses the world (~250 ms each; one page makes 3 to 8). `render.yaml` now says `region: singapore`
(~40-60 ms to Mumbai). Render cannot move an existing service, so:

1. Render: open `kaamline-api` > Settings > copy the values of every environment variable somewhere private.
2. Delete the service (Settings > Delete Web Service). The name `kaamline-api` becomes free again.
3. New > Blueprint > the KaamLine repo, as in step 3 above. Paste the same values. The address stays
   `https://kaamline-api.onrender.com`, so nothing changes on Vercel.

## Both websites on one API (keeps them in sync), 2026-12-13

CLAUDE.md rule 1 is "one backend, one database". The employer website and the phone simulator must call the
**same** API, or a job posted on the website never reaches a worker's phone (the job-alert SMS is written to one
database and the phone reads another). `kaamline-api-sg` runs everything: employer, admin and phone routes.

1. Render, `kaamline-api-sg` > Environment: make sure it has every variable the phone side needs (compare with
   the phone API service you used before, for example `GROQ_*`, `SARVAM_*`, `LOCAL_STT_URL` / `LOCAL_TTS_URL`,
   `KAAMLINE_NUMBER=18001800`, `SIMULATOR_KEY`).
2. Same place: **delete `SUPABASE_URL`, `SUPABASE_KEY` and `SUPABASE_SECRET_KEY`**. They make the phone code copy
   jobs and applications to Supabase over its REST interface; on one shared database that would count openings
   twice and write applications a second time. Without them that code does nothing.
3. Vercel, `kaam-line-phone` > Settings > Environment Variables: `VITE_API_URL=https://kaamline-api-sg.onrender.com`
   and `VITE_SIM_KEY` = the same value as `SIMULATOR_KEY` on `kaamline-api-sg`. Redeploy.
