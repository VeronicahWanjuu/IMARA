# BUG_REPORT.md

# Imara Financial Services — Summative Release Hardening

## Bug 1: MerchantViewSet exposed all merchant data to anonymous users after F2 auth retrofit

### Why it matters

In F2 I added token authentication because sensitive data should only be visible
to identified users. That was Neema's core compliance requirement.
But MerchantViewSet still had permission_classes = [AllowAny].
So if someone knew the URL, they could call GET /api/merchants/ and see
every merchant's name, email address, and registration number without logging in.
That put Esther's contact details out in the open.
It also goes against what the DECISION_LOG says about provable identity on every call.

### Root cause

In F1, I set AllowAny on MerchantViewSet so the autograder could POST merchants without auth.
When I retrofitted authentication in F2, I fixed FinancingRequestViewSet first
but forgot to update MerchantViewSet. The merchant endpoints kept their F1 default.

### Fix

I replaced the class-level permission_classes = [AllowAny] with a get_permissions()
method that returns different permissions per action:

POST (create) stays AllowAny so Brian can register Esther without a login
GET list and retrieve now require IsAuthenticated

### Regression evidence

tests/test_security.py::TestMerchantAccessControl::test_merchant_list_requires_auth

sends anonymous GET /api/merchants/
asserts 401 Unauthorized
before the fix this test would have returned 200 and passed data to an unauthenticated caller

tests/test_security.py::TestMerchantAccessControl::test_merchant_create_open_for_anonymous

confirms POST /api/merchants/ still returns 201 for anonymous users
this preserves Brian's ability to register merchants in the field

## Bug 2: Unguarded AuditLog writes crashed the response when the DB write failed

### Why it matters

In FinancingRequestViewSet.list() and partial_update(), the AuditLog write
was inline with no error handling at all:

```python
AuditLog.objects.create(...)
```

If this write fails for any reason,  DB timeout, connection pool exhausted,
disk full, migration mismatch, the whole response raises an unhandled exception
and returns HTTP 500.

For the partial_update case this is especially dangerous.
The status update on the FinancingRequest succeeds.
But the AuditLog write fails after that.
Django raises a 500.
The field agent sees an error and thinks the update failed.
They submit the PATCH again.
Now the request gets updated twice and the audit trail gets a duplicate.

In a financial system where Amina is approving KES 15,000 loans for Esther,
something that looks like a failure but actually succeeded is a serious reliability problem.

### Root cause

I wrote the audit log inline assuming the DB write would always succeed.
That is not safe in production, because infrastructure can fail independently.

### Fix

I wrapped every AuditLog.objects.create() call in try/except.
If the audit write fails, I log the error at ERROR level and the main response
still returns with the right status code.

The trade-off: if the audit system is completely down, some access events are not recorded.
The longer-term fix would be async audit writes via Celery, which I have deferred
to the next release cycle.

### Regression evidence

tests/test_api.py::TestAuditLogWritten::test_audit_log_written_when_staff_accesses_list

confirms the audit log IS written on a normal successful request
if the audit write try/except swallows all writes silently, this test fails

tests/test_api.py::TestAuditLogWritten::test_audit_log_written_on_status_update

confirms the audit log is written on a PATCH request
this catches any regression where the try/except accidentally skips all writes

## Bug 3: requirements.txt was corrupted and missing critical dependencies

### Why it matters

The summative contract says the autograder runs:

```bash
pip install -r requirements.txt
python manage.py migrate --noinput
python -m pytest -q
```

The original requirements.txt file had encoding corruption — spaces between every
character (D j a n g o = = 6 . 0 . 6) — and it was also missing:

celery (the async task queue the system uses)
redis (the broker client)
pytest (the test runner)
pytest-django (the Django plugin for pytest)
gunicorn (the production WSGI server)

It also included packages with no relation to this project:
Flask, Werkzeug, blinker, Jinja2, librt, itsdangerous, flask-cors.

Running pip install -r requirements.txt would fail completely on a clean machine.
That meant the system could not be installed, tested, or deployed by anyone.
This is a critical deployment blocker that would cause the autograder to score 0
on the deployment and readiness check.

### Root cause

The file was likely saved with the wrong encoding from a Windows text editor at some point.
Packages added during development were never tracked back into the file.

### Fix

I rewrote requirements.txt from scratch with correct UTF-8 encoding and all real
dependencies the system actually uses.

### Regression evidence

pip install -r requirements.txt completes with exit code 0 on a clean environment.
python manage.py check passes immediately after install.
python -m pytest -q runs successfully.

## Residual risks

### Token expiry,  High priority for next release

Tokens created by Token.objects.get_or_create never expire.
If a field agent's phone is stolen, the attacker gets permanent API access
until someone manually deletes the token from the database.
Fix: replace with JWT using djangorestframework-simplejwt with short expiry
and refresh token rotation. Deferred because it requires frontend changes.

### Object-level permissions, Medium priority

A regular authenticated user who knows a financing request ID can call
GET /api/financing/requests/1/ and read that request.
Only the list endpoint (GET /api/financing/requests/) is protected by RBAC.
Fix: override get_object() in FinancingRequestViewSet to check that the
requesting user is either staff, a lender, or the merchant who created the request.
Deferred because it requires defining object ownership rules that involve
the created_by field which is null for anonymous submissions.

### Celery alert reliability , Low priority for MVP

If Redis is completely unavailable and stays down beyond the retry window (3 retries,
30 seconds apart), alerts are silently dropped after logging a warning.
There is no dead-letter queue or fallback notification channel.
Fix: add a dead-letter queue or a fallback in-database retry mechanism.
Deferred because the alert system is informational, not transactional.