---
title: Rate Limits
updated: 2026-03-01
---
# Rate Limits

## Limits per plan
Requests are limited per API key per minute. Free allows 60 requests per minute. Pro allows 600 requests per minute. Enterprise limits are set in the contract and default to 5,000 requests per minute.

## Handling 429 responses
When you exceed the limit the API returns HTTP 429 with a `Retry-After` header giving the number of seconds to wait. Use exponential backoff with jitter. Do not retry immediately in a tight loop, because repeated violations can lead to a temporary key block of up to 15 minutes.

## Bursts
Short bursts up to twice the per-minute limit are tolerated for up to 10 seconds. Sustained traffic above the limit is always throttled.
