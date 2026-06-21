# DEPLOYMENT.md
## Imara Financial Services — Deployment and Runtime Guide

---

## Local development setup

### 1. Clone and enter the repo

```bash
git clone <your-repo-url>
cd advanced-python-imara-VeronicahWanjuu
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` and set a real SECRET_KEY. Never use the default in production.

### 5. Run migrations

```bash
python manage.py migrate --noinput
```

### 6. Create a superuser for testing auth

```bash
python manage.py createsuperuser
```

### 7. Start the Django development server

```bash
python manage.py runserver
```

### 8. Start the Celery worker (in a second terminal)

```bash
celery -A imara_project worker --loglevel=info
```

Redis must be running for Celery to work. Start Redis with:

```bash
docker run -d -p 6379:6379 redis:alpine
```

---

## Running tests

```bash
python -m pytest -q
```

To see detailed output:

```bash
python -m pytest -v
```

---

## Docker deployment

### Build the image

```bash
docker build -t imara-api .
```

### Run the container

```bash
docker run -d \
  -p 8000:8000 \
  -e SECRET_KEY=your-real-secret-key \
  -e DEBUG=False \
  -e ALLOWED_HOSTS=yourdomain.com \
  imara-api
```

### Run migrations inside the container

```bash
docker exec <container_id> python manage.py migrate --noinput
```

---

## Environment variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| SECRET_KEY | Yes | dev-only-key | Django signing key. Must be changed in production. |
| DEBUG | Yes | True | Set to False in production. |
| ALLOWED_HOSTS | Yes | localhost,127.0.0.1 | Comma-separated list of allowed hostnames. |
| CELERY_BROKER_URL | No | redis://localhost:6379/0 | Redis URL for async alerts. |
| CELERY_RESULT_BACKEND | No | redis://localhost:6379/0 | Redis URL for task results. |

---

## Health check
GET /api/health/

Returns `{"status": "ok", "service": "imara-api"}` when the system is running.

---

## Known limitations for this release

- SQLite is used for development. For production, switch to PostgreSQL by updating DATABASES in settings.py.
- Celery alerts are best-effort. If Redis is unavailable, alerts are skipped and logged but not retried indefinitely.
- Token auth does not expire. Rotation and expiry are deferred to the next release cycle.