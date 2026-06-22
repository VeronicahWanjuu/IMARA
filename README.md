# Imara Financial Services API

A Django REST Framework API for merchant onboarding and financing requests,
built for East African merchants, field agents, and lending partners.

---

## Project journey

This repository was built across three assessment stages:

| Stage | Branch | What was built |
|---|---|---|
| F1 MVP | f1/mvp | Core API, async alerts, pagination |
| F2 Compliance | f2/compliance-retrofit | Auth, RBAC, audit logging |
| Summative | summative/release-hardening | Bug fixes, tests, deployment |

---

## Quick start

```bash
pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py runserver
```

Run tests:

```bash
python -m pytest -q
```

---

## Local setup (full)

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd advanced-python-imara-VeronicahWanjuu
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` and set a real `SECRET_KEY`.

### 5. Run migrations

```bash
python manage.py migrate --noinput
```

### 6. Create a superuser

```bash
python manage.py createsuperuser
```

### 7. Start the server

```bash
python manage.py runserver
```

### 8. Start the Celery worker (second terminal, optional)

```bash
celery -A imara_project worker --loglevel=info
```

Redis must be running for Celery. Start it with Docker:

```bash
docker run -d -p 6379:6379 redis:alpine
```

If Redis is not running, financing requests still work. Alerts are skipped and logged.

---

## Docker Compose (recommended for full stack)

Starts Django, Redis, and the Celery worker together:

```bash
cp .env.example .env
docker compose up --build
```

See `DEPLOYMENT.md` for full deployment guidance.

---

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| SECRET_KEY | Yes | Django signing key |
| DEBUG | Yes | Set False in production |
| ALLOWED_HOSTS | Yes | Comma-separated hostnames |
| CELERY_BROKER_URL | No | Redis URL for alerts |
| CELERY_RESULT_BACKEND | No | Redis URL for task results |

---

## API endpoints

| Method | URL | Auth | Purpose |
|---|---|---|---|
| GET | /api/health/ | None | Health and DB readiness check |
| POST | /api/auth/token/ | None | Get API token |
| POST | /api/auth/session-login/ | None | Session login for staff |
| POST | /api/merchants/ | None | Register a merchant |
| GET | /api/merchants/ | Any auth | List merchants |
| GET | /api/merchants/{id}/ | Any auth | Get one merchant |
| POST | /api/financing/requests/ | None | Submit financing request |
| GET | /api/financing/requests/ | Staff or Lender | List all requests |
| PATCH | /api/financing/requests/{id}/ | Any auth | Update request status |
| GET | /api/alerts/ | None | Alert log (async evidence) |
| GET | /api/audit/ | Any auth | Audit trail |

---

## Async alerts

When a financing request is created or updated, Celery fires a background alert.
Esther gets her 201 immediately. The SMS-style alert fires separately.
This is like M-PESA — you get "processing" instantly, the confirmation comes after.

Start the worker:

```bash
celery -A imara_project worker --loglevel=info
```

---

## Test suite

Tests are in the `tests/` folder:

| File | What it covers |
|---|---|
| tests/test_models.py | Model behavior, constraints, defaults |
| tests/test_api.py | API integration, validation, error shape, audit log |
| tests/test_security.py | Auth endpoints, RBAC, access control boundaries |

Run all tests:

```bash
python -m pytest -v
```

---

## Key documents

| File | Purpose |
|---|---|
| ADR.md | Architecture decision: disbursement as separate resource |
| DECISION_LOG.md | F2 compliance decisions: auth, RBAC, audit |
| BUG_REPORT.md | Summative bugs found, fixed, and regression evidence |
| DEPLOYMENT.md | Full deployment and runtime guide |

---

## Stakeholders

- **David** — wants launch readiness and external confidence
- **Amina** — wants stable, testable, deployable system
- **Neema** — wants audit and privacy guarantees through release hardening
- **Brian** — field agent who registers merchants and submits financing requests
- **Esther** — merchant in Kisumu who uses the platform

---

## Summative: Release Hardening — what changed

Three bugs were found and fixed. See `BUG_REPORT.md` for full analysis.

Summary:
- `MerchantViewSet` was open to anonymous access even after F2 added auth
- `AuditLog` writes had no error handling so a DB failure crashed the response
- `requirements.txt` was corrupted and missing celery, pytest, gunicorn

The test suite was expanded to 40+ tests covering models, API behavior,
error response shape, audit log writes, and RBAC boundaries.

A `Dockerfile` and `docker-compose.yml` were added for reproducible deployment.

---

## AI use disclosure

Claude (Anthropic) was used to:
- help understand the structure the test suite and explain pytest-django fixture patterns
- review bug analysis for technical accuracy
- help format DEPLOYMENT.md, BUG_REPORT.md, and this README
- suggest the docker-compose.yml structure for tying Redis and Django together

