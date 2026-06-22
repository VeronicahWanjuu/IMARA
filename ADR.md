# ADR — Disbursement as a Separate Resource

## Decision Title

Keep disbursement records in their own table instead of adding payment fields onto the financing request.

---

## Context

When I was designing the data model for the Imara MVP, I had to decide where to store
the record that money actually moved to a merchant like Esther Mwangi in Kisumu.

The two options were:
- add `amount_sent` and `sent_at` fields directly onto `FinancingRequest`
- create a separate `Disbursement` model with a `OneToOneField` back to the request

The pressure from Peter was real honestly beacuse he wanted small, fast responses for lenders on mobile.
Adding a second model means an extra API call to get the full picture of a loan. That cost mattered.

But the pressure from Amina was also real too,,,clean resource boundaries, one table answering one question.

---

## Options Considered

**Option A — fields on FinancingRequest**
Add `amount_sent`, `sent_at`, and `disbursement_status` directly onto the financing request row.

Pros: one table, one API call, simpler schema.
Cons: the duplicate-payment check becomes a field-level check inside a complex object.
Easier to miss. No database-level guarantee.

**Option B — separate Disbursement model with OneToOneField**
Create a `Disbursement` table. Use `OneToOneField` to `FinancingRequest` so the database
itself enforces one disbursement per loan.

Pros: the duplicate check is one query — does a row exist? The database constraint runs
even if application code has a bug. Clean separation.
Cons: a developer needs two API calls to see the full loan picture.

---

## Chosen Option

Option B — separate Disbursement model.

---

## Why This Option

The financing request answers: what was asked for, and what did the lender decide?
The disbursement answers: did money actually move?

These are different questions. Mixing them makes both harder to read at a glance.

The safety case is what settled it. `OneToOneField` makes it impossible to create two
disbursements for the same loan not just at the application level, but at the database level.
If my serializer validation has a bug, the database still blocks the duplicate.
That kind of double protection matters in a financial system.

**Stakeholder who benefits most:** Amina because she gets clean, single-responsibility models
that are easier to maintain and extend.

**Non-functional concern supported:** Data integrity. Specifically, preventing double
disbursement, which in a market like Kisumu or Kigali is very hard to reverse once money has moved.

---

## Trade-offs

Peter bears a real cost. A lender who wants the full picture of a loan ,request details
and payment confirmation has to make two API calls. On a slow Safaricom connection
that extra round trip is not nothing.

I accepted this because a slow response is recoverable (retry, wait, reload).
Sending KES 15,000 twice to the same merchant is not recoverable in the same way.

A future version could add a `GET /api/financing/requests/{id}/full/` endpoint that
returns the request and its disbursement together, removing the extra call without
touching the underlying schema.

---

## Deferred Work

- Role-based access control on who can create a disbursement (deferred to F2)
- The composite "full" endpoint described above
- Disbursement failure handling and retry logic