# Kaam Line API. Same Python version the pinned requirements were tested with.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The app reads db/seed.sql (reset_demo.py) and docs/CONTRACT.md is not needed at run time.
COPY db /app/db
COPY backend /app/backend

# Hosts like Render set PORT; default 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
