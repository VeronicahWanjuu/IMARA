# DECISION_LOG.md
## Imara Financial Services — Formative 2 Compliance Retrofit

---

## Decision 1: Token Authentication for API Consumers

### What risk this addresses
Before F2, every endpoint was open to anonymous access. Anyone with the URL
could read financing requests, merchant details, and alert logs. For a financial
platform serving merchants in different regions, that is a serious data exposure risk.
Neema flagged this, identity controls are weak and there is poor visibility into
who can view sensitive financial records.

### What I decided
I added DRF's built-in Token Authentication for API consumers mobile apps,
field agent tools, and lending partner integrations. A caller exchanges
credentials once at `POST /api/auth/token/` and receives a token. That token
goes in the Authorization header for every subsequent request.

### Which stakeholder benefits most
Neema benefits most she gets provable identity on every API call.
David also benefits because token auth adds minimal friction for field agents.
They log in once and the app handles the token automatically.

### What trade-off this creates
Token auth requires storing tokens in the database. If a token is stolen,
the attacker has access until the token is manually revoked. A more secure
approach would be short-lived JWTs with refresh tokens, but that adds
infrastructure complexity that is not justified for the MVP.

### What I am deliberately not solving yet
Token expiry and rotation. For F2 tokens are permanent until revoked.
Expiry logic is deferred to the Summative.

---

## Decision 2: Role-Based Access on the Financing Request List

### What risk this addresses
A regular merchant user should not be able to see all financing requests
from every merchant on the platform. That is a privacy violation  Esther
in Kisumu should not see how much Grace in Nakuru is borrowing.

### What I decided
I created an `IsStaffOrLender` permission class. The financing request list
(`GET /api/financing/requests/`) is restricted to staff users (Imara employees)
and users in the `lenders` group (lending partner accounts).
Regular authenticated users get a 403. Unauthenticated users get a 401.

### Which stakeholder benefits most
Neema benefits most  she gets enforceable role separation.
Amina also benefits because the permission logic lives in one file
(`api/permissions.py`) and is not scattered across views.

### What trade-off this creates
Field agents cannot browse the full list, which means they cannot check
the status of requests they submitted on behalf of merchants.
A future version could add a filtered `GET /api/financing/requests/?agent=me`
endpoint that returns only the requesting agent's submissions.

### What I am deliberately not solving yet
Object-level permissions  a merchant being able to see only their own requests.
That requires per-object permission checks and is deferred to the Summative.

---

## Decision 3: Database-Backed Audit Logging

### What risk this addresses
Neema needs provable compliance. If a compliance officer asks "who accessed
Esther's financing request last Tuesday?", the system currently cannot answer.
There is no record of who read what.

### What I decided
I added an `AuditLog` model and write a row every time a sensitive endpoint
is accessed  specifically the financing request list and every status update.
Each row stores the user, the action, the resource, the resource ID, and a
timestamp. I also added `created_by` fields on `Merchant` and `FinancingRequest`
so every record knows who created it.

### Which stakeholder benefits most
Neema benefits most  she gets a queryable audit trail that can answer
compliance questions without digging through server logs.

### What trade-off this creates
Writing an audit row on every list access adds a small database write to
every request. For low traffic this is negligible. At high volume it could
become a bottleneck. A more scalable approach would be async audit writes,
but that adds complexity not justified at this stage.

### What I am deliberately not solving yet
Field-level audit logging  tracking which specific fields were changed
on an update. The current implementation logs that an update happened,
not what the old value was. That is deferred to the Summative.