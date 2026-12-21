---
title: Integration Patterns
updated: 2026-08-18
---
# Integration Patterns

## Retry with backoff
When a request returns HTTP 429 or a 5xx status, retry with exponential backoff and jitter, and honour the Retry-After header. Cap retries at 5 attempts and surface the error after that.

## Idempotency keys
For POST requests that create resources, send an Idempotency-Key header with a unique value such as a UUID. Zentrix stores keys for 24 hours and returns the original response for a repeated key, so network retries never create duplicates.

## Webhook handler checklist
Verify the X-Zentrix-Signature header before parsing the body, respond with a 2xx status within 10 seconds, and process the event asynchronously from a queue. Make handlers idempotent using the event id, because the same event can be delivered more than once.

## Batching and client-side throttling
Use a client-side token bucket sized below your plan's rate limit so bursts never trigger 429 responses. The bulk endpoint accepts up to 100 items per request and counts as one request against the monthly quota, so batching reduces both rate-limit pressure and overage cost.
