# Marketing eligibility and remaining release gates

Purchased databases, scraped/public email addresses, a manual recipient entry and
`gdpr_legal_basis` text never automatically grant marketing send permission.
Legacy leads without explicit evidence are blocked by default, including test
messages addressed to those leads. This is a conservative product policy; the
application does not independently certify the customer's evidence or legal basis.

The current implementation accepts customer-recorded evidence in the existing
lead `custom_fields.email_marketing_permission` object. There is no automatic
backfill or assumption of consent. The following example is a schema illustration,
not evidence that consent exists:

```json
{
  "email_marketing_permission": {
    "status": "granted",
    "channel": "email_marketing",
    "tenant_id": "THE-ACTUAL-TENANT-UUID",
    "email": "consenting-recipient@example.org",
    "granted_at": "2026-01-01T12:00:00Z",
    "evidence_reference": "reference-to-the-actual-consent-record",
    "revoked_at": null,
    "expires_at": null
  }
}
```

Permission must match the tenant and current destination email exactly after
email whitespace/case normalization. A timezone-aware, nonfuture grant timestamp
and nonempty evidence reference are required. A nonnull revocation or expired /
invalid expiry blocks sending. Archived or do-not-contact/waiting/rejected/
converted leads are blocked. Changing the recipient email invalidates queued
messages to the old address. Consent is checked during enrollment, queue creation
and immediately before dispatch. Every dispatch and direct campaign test send
also checks the tenant's current suppression list (email or lead ID) and blacklist
rules. Unsubscribes and bounces entered after enrollment therefore block queued
messages. Sender/enrollment ownership must match the queued tenant and recipient.

Direct campaign test sends enforce sender and tenant quotas. Dispatcher preview
mode (`dry_run`) leaves queued messages pending and consumes no recipient steps or
quota; explicit test-message previews do not increment usage. Production workers
claim a pending outbox record atomically before transport to prevent two workers
sending the same queued record. This does not guarantee exactly-once delivery:
a provider acceptance followed by a crash requires reconciliation, not blind retry.

## Not production-complete

- Evidence is customer-recorded JSON, not an independently verified consent record.
  The dedicated `EmailPermissionEditor` and `/api/email-permissions/{lead_id}` API
  record grant/revocation with actor, timestamps and evidence reference in the
  existing audit log. Generic lead creation cannot import the reserved permission
  key; generic updates cannot grant, alter or clear it. Ordinary custom-field
  replacement preserves the existing permission, including when null is supplied.
  Mutation requires the dedicated audited endpoint. This is application-level
  protection, not a claim of independent verification or immutable database storage.
- Signed public unsubscribe confirmation is available at
  `/api/email-permissions/unsubscribe?token=...`. GET only displays confirmation;
  POST revokes permission, creates suppression and cancels pending sends. This is
  not an RFC 8058 one-click header implementation. Signed Resend bounce/complaint
  callbacks now suppress only an exactly matched persisted provider message ID and
  recipient, never a guessed tenant. Provider delivery IDs are retained for new
  queued Resend sends. Missing/ambiguous IDs return a retryable response; old sends,
  SES sends and direct test sends lack this correlation and require reconciliation.
  Real provider callbacks and sender-domain verification still require acceptance tests.
- Production sending requires `EMAIL_UNSUBSCRIBE_SECRET` (independent random
  secret of at least 32 characters) and `EMAIL_PUBLIC_API_URL` (public HTTPS backend
  URL). There are no default secrets or guessed backend origins. Missing config
  leaves queued mail pending with an explanatory error; direct real test sends fail.
  Protect and retain the signing secret: rotation invalidates old unsubscribe links.
  Links carry signed tenant/lead/address scope, not authentication to any other API.
  Signed recipient links can be forwarded; anyone holding one can suppress only
  that scoped recipient. The endpoint reveals no contact details in its responses.
- Sender/tenant daily capacity checks are not atomic reservations across different
  messages/workers. Use one dispatcher until quota reservations are implemented.
- Atomic claim prevents duplicate transport of one outbox row, but enrollment/queue
  creation lacks database uniqueness guarantees under concurrent schedulers.
- Messages stranded in `sending` need provider reconciliation. No automatic retry
  was added because it could duplicate a message already accepted by the provider.
- Direct campaign test sends are not recorded in campaign outbox reporting; sender
  and tenant usage are counted for real sends, but campaign daily counts use outbox.
- Consent withdrawal during an already executing provider request cannot retract
  that request. Checks minimize the window but cannot make remote delivery atomic.
- No live provider, inbox, DNS, suppression callback or multiworker PostgreSQL test
  was performed. All transport in regression tests is mocked, with SQLite storage.

Regression coverage: `backend/tests/test_email_eligibility.py` exercises missing
permission, scope, revocation/expiry, archives/address changes, post-queue
unsubscribe, lead-level bounce, foreign sender, missing enrollment, permitted
mock delivery, test-send suppression/quota, and preview preservation.

API regression tests in `backend/tests/test_email_permissions_api.py` cover audit
actor/scope, required confirmation, tenant isolation, invalid timestamps, read-only
GET, idempotent POST suppression, signature tampering and required link configuration.

## Inbound and domain isolation hardening

Unmatched messages without a proven tenant are quarantined and are neither listed,
assigned nor deleted through tenant endpoints. Recipient ownership resolves only
exact registered sender mailboxes and requires a single tenant. Reply matching
then joins actual sent outbox rows to those mailboxes inside that tenant; there is
no global prospect-email fallback. Two workspaces contacting the same prospect
therefore cannot steal each other's replies merely by sending most recently.

All Resend webhook requests require a configured signature secret, including local
mode. Missing secrets, invalid signatures and timestamps outside a five-minute
window are rejected. Domain updates match an existing provider ID only. Registering
a domain already owned by another tenant fails before provider calls. Provider
"already exists" responses no longer automatically import globally verified domains:
existing provider-only domains need a separately verified administrative migration.
PostgreSQL advisory transaction locks serialize new claims for the same domain.

Provider message feedback follows Resend's `email_id` and recipient event fields
([Resend webhook event visibility](https://www.resend.com/changelog/webhook-event-visibility)).
A signed bounce or complaint cancels waiting campaign mail, suppresses the recipient
inside the correlated tenant and records an audit entry. No delivery event is guessed
from an email address shared across tenants.

Tests: `test_outreach_tenant_security.py` covers quarantine, exact mailbox ownership,
ambiguous recipients, shared-prospect routing, domain claims, signed/fresh webhooks,
provider ID capture and scoped/idempotent bounce/complaint handling. Calls to providers
are mocked; these tests do not establish real DNS ownership or deliverability.

## Send-time sender verification

Every actual campaign dispatch and direct campaign test send now rechecks the
sender's active status, tenant and exact verified domain ownership. IDNA/Punycode
and case normalize consistently. Parent-domain verification does not automatically
permit subdomains; duplicate domain ownership or a provider ID shared across tenants
fails closed. Resend requires a recorded verified provider domain ID. A sender made
in preview mode cannot bypass these checks when live sending is enabled later.
Invalid queued senders stay pending with an explanatory error and a retry delay;
no provider call is made. Verification here uses the locally stored domain status;
provider DNS acceptance must still be tested and kept current via verified callbacks.
