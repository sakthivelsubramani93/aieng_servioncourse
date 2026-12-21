---
title: Webhooks
updated: 2026-01-20
---
# Webhooks

## Events and delivery
Zentrix sends webhook events such as `invoice.paid`, `key.revoked` and `quota.exceeded` as HTTPS POST requests with a JSON body. Your endpoint must respond with a 2xx status within 10 seconds.

## Verifying signatures
Every webhook carries an `X-Zentrix-Signature` header containing an HMAC-SHA256 of the raw request body, computed with your webhook secret. Always verify the signature before trusting the payload, and reject requests older than 5 minutes to prevent replay.

## Retry policy
If delivery fails, Zentrix retries up to 5 times with exponential backoff, starting at 30 seconds and capped at 24 hours. After the final failure the event is marked failed and can be replayed manually from the console.
