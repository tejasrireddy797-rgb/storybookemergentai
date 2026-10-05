# Support operations

This runbook describes implemented behavior, not a refund policy or a promise of provider
readiness. Operators must verify their deployed configuration and staff the support inbox.

## Customer: create → preview → pay → print → track

1. Register/login; create a storybook with permitted photos, labels, consent, and wishes.
   New books generate 20 illustrated pages before payment; generation can fail or be flagged.
2. Preview at `/book/:id`; inspect every page and photo cover. Cover metadata can be edited
   without new illustrations. Do not tell a customer a failed/incomplete book is ready.
3. Pay at `/checkout/:id` through hosted Stripe Checkout for one printed copy. Price comes
   from server/admin pricing (default $35.99 with standard shipping); paid orders retain their
   recorded amount. Never request card details through support.
4. Payment does **not** submit printing. Review the completed book, go to `/print/:id`, enter
   the shipping address, explicitly approve, and place the prepaid order.
5. Track the local/RPI order status on `/print/:id` and `/orders`. RPI acceptance means
   received, with later file/address validation still pending; tracking appears when supplied.
   Avoid promises about shipment dates without provider confirmation.

Gift links grant recipient read access and can be revoked. They are private access tokens, not
public support attachments. Re-enabling sharing currently reuses the old token; previous links
work again. Storybook deletion removes the book/source photos but does not
refund a charge or cancel an RPI order. Do not delete records while investigating fulfillment.

## Admin: receive → reply → customer email → resolve

1. Sign in at `/admin/login` as the seeded administrator; `ADMIN_EMAIL`/`ADMIN_PASSWORD`
   configure the seed account. Customer accounts cannot use admin APIs.
2. At `/admin`, inspect contact messages, previous replies, flagged content, payment orders,
   print tracking, and pricing. Locate the specific record before taking action.
3. Send a concise plain-text reply to the customer. Check Resend delivery events and the
   saved reply; do not infer inbox arrival from a successful send response.
4. Resolve only once handled. For messages needing no email, use the separate **Resolve**
   button after investigation.

**Known UI/backend discrepancy:** the frontend has separate **Send Reply** and **Resolve**
buttons, but `backend/admin.py:reply_message()` calls `send_email` directly, then saves the
reply and sets `resolved=True` automatically on success. The resolved ticket hides the reply
form. A failed send is not saved/resolved. Replies do not currently leave a ticket open.
The `send_support_reply` helper's canned follow-up instructions are not used by this route.
Include the approved support address manually when appropriate; do not promise that replying
to the outbound sender will reach support. This change documents, rather than changes, that behavior.

## Email delivery and mailbox setup

- **Resend is the transport.** Set `RESEND_API_KEY` and `RESEND_FROM_EMAIL` privately on
  Render. If the sender is empty, `SMTP_FROM_EMAIL` is a legacy **sender-address fallback**,
  not an SMTP server/transport fallback. No configured key/sender means mail is skipped.
- Admin contact/order notifications use `ADMIN_NOTIFICATION_EMAIL`, then legacy
  `ADMIN_EMAIL_FOR_NOTIFICATIONS`, then **storieswewrote777@gmail.com**.
  This destination is separate from the admin login address.
- A contact message is saved before attempting an admin notification, with the customer as
  Reply-To. Order/webhook processing can succeed even when mail fails; inspect saved state
  before resubmitting. Payment confirmation and print submission are distinct notifications.
- Verify the sending domain in Resend using its required DNS records and confirm production
  recipient permissions. Restricted/test accounts may only send to approved recipients.
  Domain verification authorizes sending; it **does not create an inbox**.
- The operator must separately provision/control an incoming mailbox or forwarding service,
  ensure the Gmail destination is accessible and monitored, assign staff, and test inbound mail.
  Setting an environment address creates neither a mailbox nor forwarding.
  If using `noreply@storieswewrote.com`, do not assume it accepts replies.
  The direct admin reply route does not set Reply-To; test the received headers and include
  `storieswewrote777@gmail.com` (or the operator's approved replacement) for follow-ups.

## Troubleshooting

| Symptom | Check / safe next step |
| --- | --- |
| Generation stuck/failed or flagged | Book status, review flags, Render/OpenAI availability and quota. Preserve records; do not repeatedly regenerate at customer expense or expose photos/prompts. |
| Unpaid preview shows "Illustration generation failed for page …" | The customer can click **Retry Illustration Generation** (`POST /api/storybooks/{id}/retry-generation`). It re-illustrates only the failed/flagged pages of the same book, keeps text and details, uses no daily preview, and can be repeated. Logs show `retry generation initiated for book {id}`. Paid books are not retried this way; use the admin regenerate flow. |
| Payment cancelled/failed | Stripe event/session in the correct mode and account, book ownership, server price, signed webhook delivery. Do not treat the return URL as proof of payment or ask the customer to pay again until reconciled. |
| Paid but printing blocked | Book must be ready, current 20-page format, paid, explicitly approved, and unclaimed. Check health `rpiprint.problems` and webhook fields. A configured flag does not validate credentials. |
| RPI rejects a file/address | Compare webhook/local status and RPI record; verify the SKU-specific PDF dimensions/page count/bleed/spine and address. A later `FAILED` status is possible after initial acceptance. Escalate before reprinting. |
| Print submission times out / `NEEDS_REVIEW` | **Stop retries.** Look up RPI by `customerOrderId`; acceptance may have occurred. Keep the claim/PDF assets until the operator reconciles the provider record. |
| Missing tracking | Check RPI status and callback delivery, configured webhook URL/secret, and local order. An accepted order is not yet a shipped order; do not manufacture tracking. |
| Contact email not arriving | Confirm message exists in admin inbox; check key/sender, domain verification, destination, Resend rejection/suppression/delivery events, then inbox/spam. Do not resubmit the same customer message as a mail retry. |
| Admin reply fails | Verify Resend configuration and delivery result; failure leaves the ticket unresolved with no saved reply. Correct the issue before one deliberate retry. |
| Reply sent but ticket closed | This is the documented automatic resolution behavior, not a separate customer-confirmed closure. Check delivery and follow up via approved support channels if needed. |
| Login/network errors after deploy | Check static SPA rewrite, frontend API origin, CORS, database, and auth configuration. Environment changes require rebuilding the frontend. |

Backend mail logs contain generic status/failure messages, not delivery confirmation.
Successful Resend API submission is not proof of inbox delivery. Failed print notifications may
retry on later webhooks; payment confirmation is tied to the transition to paid, not repeated
status reads. Review provider logs rather than replaying charges/orders to provoke email.

## Escalation and refunds

- Collect only necessary book/order/message ID, timestamp/timezone, visible status, sanitized
  provider event ID, and browser/device. Keep customer email only in approved private support
  systems when needed to locate the account. Redact names, addresses, photos, card data,
  auth headers, gift links, and callback query tokens from shared logs/screenshots/PRs.
- **Duplicate charges/orders:** stop further submissions; reconcile Stripe transactions and
  every local/RPI order. Escalate to the authorized operator and provider. Never clear a claim
  or edit payment state just to let the customer try again.
- **Ambiguous RPI response:** timeouts, connection errors, 5xx, 408, and 409 retain the paid-copy
  claim. Definitive rejection has a different retry path; verify the actual provider/local record
  before advising retry. Do not interpret ambiguity as rejection.
- **Refunds/cancellations:** no customer-facing refund/cancellation operation is provided here.
  Follow the operator-approved policy using authorized Stripe/RPI tools. Verify provider results
  before promising a refund. A Stripe refund does not retract an accepted print job; contact RPI
  and reconcile fulfillment separately.
- Escalate failed paid books, disputed payments, duplicate fulfillment, privacy/security incidents,
  or conflicting provider states before modifying records. Do not send secrets or customer
  payloads to public issues. Agree on who owns follow-up; no response-time SLA is assumed.

## Deployment and rollback

1. Run safe release checks in [TESTING.md](TESTING.md) and review the hero at mobile/tablet/desktop
   sizes. External AI/payment/print/mail checks need explicit staging approval.
2. Deploy the reviewed commit in Render (verify auto-deploy or manually select it). Keep
   backend build/start commands and `/api/live` health path from `render.yaml`.
3. For the frontend use root `frontend`, build `npm install --legacy-peer-deps && npm run build`,
   publish `build`, set `REACT_APP_BACKEND_URL` to the separate backend origin, and preserve
   `/* → /index.html`. Verify direct route refresh and `/hero-illustration.svg`.
4. Confirm mailbox staffing, verified sender, administrator access, and provider modes privately.
   Activate Actions repository variables/manual smoke run per [MONITORING.md](MONITORING.md).
   Do not announce live printing until the operator confirms sandbox/end-to-end evidence.
5. For regression, select the last known-good reviewed commit in Render for each affected
   service, restore any changed environment/dashboard settings privately, and redeploy/rebuild.
   Verify routing and health; disable the monitor temporarily only if it is misconfigured.
6. Code rollback does not undo Mongo changes, sent emails, Stripe charges, or RPI submissions.
   Preserve records and reconcile outstanding orders; never use rollback as a duplicate-order retry.
