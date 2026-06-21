# DEPLOYMENT.md

# Imara Financial Services — Deployment and Runtime Guide

## Local development setup

1. Clone and enter the repo

```bash
git clone <your-repo-url>
cd advanced-python-imara-VeronicahWanjuu
```

2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

3. Install dependencies

```bash
pip install -r requirements.txt
```

4. Set up environment variables

```bash
cp .env.example .env
```

Open .env and set a real SECRET_KEY. Never use the default in production.

5. Run migrations

```bash
python manage.py migrate --noinput
```

6. Create a superuser for testing auth

```bash
python manage.py createsuperuser
```

7. Start the Django development server

```bash
python manage.py runserver
```

API is now available at http://localhost:8000/api/

8. Start the Celery worker for async alerts (second terminal)

```bash
celery -A imara_project worker --loglevel=info
```

Redis must be running for Celery alerts to work. If you have Docker:

```bash
docker run -d -p 6379:6379 redis:alpine
```

If Celery or Redis is not running, financing requests still work normally.
The alert will be skipped and a warning is logged. No 500 errors.

## Running tests

```bash
python -m pytest -q
```

To see test names and results:

```bash
python -m pytest -v
```

## Docker deployment (single container)

Build the image

```bash
docker build -t imara-api .
```

Run the container

```bash
docker run -d \
  -p 8000:8000 \
  -e SECRET_KEY=your-real-secret-key \
  -e DEBUG=False \
  -e ALLOWED_HOSTS=yourdomain.com \
  imara-api
```

Run migrations inside the container

```bash
docker exec <container_id> python manage.py migrate --noinput
```

## Docker Compose deployment (recommended — includes Redis and Celery worker)

This is the recommended way to run everything together reproducibly.
One command starts Django, Redis, and the Celery worker.

Copy your env file

```bash
cp .env.example .env
```

Edit .env with real values.

Start everything

```bash
docker compose up --build
```

Start in background

```bash
docker compose up --build -d
```

Stop everything

```bash
docker compose down
```

Check logs

```bash
docker compose logs web
docker compose logs worker
```

## Environment variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| SECRET_KEY | Yes | dev-only-key | Django signing key. Must be changed in production. |
| DEBUG | Yes | True | Set to False in production. |
| ALLOWED_HOSTS | Yes | localhost,127.0.0.1,testserver | Comma-separated list of allowed hostnames. |
| CELERY_BROKER_URL | No | redis://localhost:6379/0 | Redis URL for async alerts. |
| CELERY_RESULT_BACKEND | No | redis://localhost:6379/0 | Redis URL for task results. |

## Health check

GET /api/health/

Returns:

```json
{
  "status": "ok",
  "service": "imara-api",
  "database": "connected",
  "timestamp": "2026-06-20T10:00:00.000000+03:00"
}
```

This endpoint checks real DB connectivity so a load balancer or monitoring tool
can tell the difference between "Django started" and "the system is actually ready."

## Key API endpoints

| Method | URL | Auth required | Who uses it |
| --- | --- | --- | --- |
| GET | /api/health/ | No | Load balancers, monitoring |
| POST | /api/auth/token/ | No | All API consumers |
| POST | /api/auth/session-login/ | No | Internal staff dashboard |
| POST | /api/merchants/ | No | Brian the field agent |
| GET | /api/merchants/ | Yes (any auth) | Staff, agents |
| GET | /api/merchants/{id}/ | Yes (any auth) | Staff, agents |
| POST | /api/financing/requests/ | No | Field agents |
| GET | /api/financing/requests/ | Staff or Lender only | Amina, KCB |
| PATCH | /api/financing/requests/{id}/ | Yes (any auth) | Loan reviewers |
| GET | /api/alerts/ | No | Evidence of async system |
| GET | /api/audit/ | Yes (any auth) | Neema, compliance team |

## Known limitations for this release

SQLite is used for development. For production, update DATABASES in settings.py
to use PostgreSQL and add psycopg2-binary to requirements.txt.
Token auth does not expire. Rotation and expiry are deferred to the next release.
Celery alerts are best-effort. If Redis is unavailable alerts are skipped and logged.
No dead-letter queue — failed alerts after max retries are lost.