# Customer support operations

This guide describes the behavior present in the application. It is not a refund policy, legal opinion, or promise that a provider delivered a message. The configured support mailbox must be staffed and monitored by the operator.

## Customer workflows

- Customers create an account, add optional photos they have permission to use, label each image, and accept the Photo Upload Policy before submitting photos. A Storybook preview contains 20 illustrated story pages and photo covers. Customers can edit cover details in preview; story text, source photos, theme, and art style are not editable there.
- Payment is for one printed Storybook at the server's current price, including standard shipping by default. A successful payment is not a print order: customers must review the completed book and explicitly approve printing and provide a shipping address. The public product is a printed book; do not direct customers to a digital-download purchase flow.
- Customers can view their own books/orders, share a book using its gift link, revoke sharing, and delete books/photos. Do not send a gift-link URL to anyone other than its intended recipient; treat it as an access link.
- Customers can submit a message from `/contact`. The backend saves it and attempts an admin notification. Customers should not include passwords, card details, authentication tokens, or unnecessary sensitive information in a support message.

## Admin support inbox and known reply behavior

1. An administrator signs in through `/admin/login`; admin APIs require an admin role. Open Contact messages and inspect the request and any previous replies.
2. Before replying, check the account/book/order state and use only information needed to respond. Send a concise plain-text response without including secrets or another customer's information.
3. Check the resulting status and provider delivery record. Resolve a message only when the issue is actually handled; retain enough non-sensitive notes for follow-up.

**Important implementation discrepancy:** the dashboard presents separate **Send reply** and **Resolve** buttons, but `POST /api/admin/messages/{id}/replies` currently sends the email and then also sets `resolved: true`. The dashboard hides the reply form once a message is resolved. Thus reply and resolution are not independent in the current workflow; do not promise that a ticket remains open after sending a reply. The route calls `send_email` directly; `send_support_reply` in `backend/email_service.py` is not wired to that route. The route's email therefore does not use that helper's longer canned message/contact instructions. This documentation records the behavior; it does not change it.

## Email setup and delivery troubleshooting

- The mail transport is Resend. `RESEND_API_KEY` and a sender address are required to attempt delivery. Sender selection uses `RESEND_FROM_EMAIL` first and falls back to legacy `SMTP_FROM_EMAIL` only when the canonical value is empty.
- Admin support notifications go to `ADMIN_NOTIFICATION_EMAIL`, then legacy `ADMIN_EMAIL_FOR_NOTIFICATIONS`, then the code's default address `storieswewrote777@gmail.com`. Confirm the selected mailbox exists, is controlled by the operator, and is monitored; setting a destination address does not create or provision a mailbox.
- Verify the sender domain and sender identity with Resend before production use. Domain verification is not mailbox provisioning and does not guarantee placement in an inbox. Test-account restrictions and recipient verification may apply.
- For a missing notification or reply, inspect the relevant Resend event/delivery logs using the message/order timestamp and recipient. Then check backend logs for the generic delivery result and verify the saved support message/order state. Use provider logs for delivery state; do not claim delivery based only on a successful UI action or health flag. The API logs avoid message body and credentials, but operators should still avoid copying payloads into tickets.
- If the provider reports rejection or suppression, fix the sender/domain/recipient configuration or follow Resend's recovery process. Do not repeatedly submit customer messages as a delivery retry workaround. A failed notification does not undo a saved contact message, payment, or order event.

## Payment, generation, and print escalations

- **Generation failed or content was refused:** Check the Storybook status and review/moderation flags in the admin dashboard. Do not tell a customer an incomplete Storybook is ready to pay for or print. Escalate provider/API failures using the timestamp and Storybook ID, without sending uploaded photos or prompt/customer payloads into logs or a ticket. If the customer has already paid, verify the Stripe payment/order before discussing a refund; this repository does not provide a customer-facing refund workflow or authorize a refund. Follow the operator's approved Stripe refund policy and record the provider result.
- **Payment status or amount is unclear:** Compare the customer's account/book, the immutable amount recorded for the Stripe payment, and Stripe's dashboard/event delivery. Do not request a card number or trust a browser success page as proof. Verify Stripe test mode vs live mode before any manual action. Admin retail pricing is stored as integer USD cents; e.g. `3599` means $35.99 and affects new checkout sessions, not already-created payments.
- **Print validation failed:** Check the backend print-order record, RPI dashboard/webhook message, and customer order status/tracking. A successful RPI create response means accepted/received, not that final file/address validation succeeded.
- **Print submission was ambiguous** (timeout, connection failure, 5xx, 408, or 409): The backend keeps the one-order claim to prevent duplicate printing. Search the RPI dashboard by `customerOrderId` and reconcile the provider status with the local order before asking for a retry. Do not submit the order again while its acceptance is uncertain. A definitive provider rejection has a different retry path; verify the stored state and provider response first.
- **Refund requests:** This application has no customer-facing refund operation; its Stripe webhook records a refund event and updates the payment/order state. Follow the operator-approved payment/refund policy and use Stripe's authorized dashboard/process only after confirming the payment and order. Do not promise eligibility or completion until it is confirmed. A refund does not cancel or retract a print job already accepted by RPI; reconcile both providers and contact RPI when necessary.

## Safe diagnostics and escalation

Collect only the minimum needed: the customer's account email (if required to locate the record), Storybook/order/message ID, approximate timestamp and timezone, visible error/status, browser/device, and relevant provider event ID. Ask for synthetic screenshots with names, addresses, photos, payment data, URLs containing tokens, API keys, authorization headers, and webhook query strings removed. Never ask a customer to send credentials, full card data, or a child's photo again through an unapproved channel.

`GET /api/live` confirms only that the backend process responds. `GET /api/health` reports the database availability flag and integration configuration/readiness without testing transactions. Neither proves provider credential validity or end-to-end delivery. For generation, payments, printing, and email, inspect the corresponding provider's own dashboard and reconcile it with the application record.

If a case may involve a duplicate charge or print, a privacy/security incident, a failed paid order, or conflicting provider status, stop retries and escalate to the operator before changing records or promising a refund/reprint. Do not infer that an LLC has been formed or give legal/tax assurances.

## Rollout and rollback

Deploy only after review and operator approval. Verify the support mailbox, sender-domain status, Resend account limits, and administrator access before announcing availability. If reply behavior or email delivery regresses, preserve the message/order record, check provider logs, and escalate rather than deleting evidence or resubmitting an ambiguous print order. A code rollback does not reverse an email already sent, a Stripe charge, or an RPI order.
