---
title: Getting Started
updated: 2026-02-10
---
# Getting Started with Zentrix Cloud

## Creating an account
Sign up at the Zentrix console with a work email. New accounts start on the Free plan. Verify your email to unlock the dashboard.

## API keys and authentication
Create an API key in the console under Settings > API Keys. Send it on every request in the Authorization header as a Bearer token: `Authorization: Bearer <your-key>`. The base URL for all requests is `https://api.zentrix.example/v1`. Keys are shown only once, so store them in a secrets manager and never commit them to git.

## Key rotation
Zentrix recommends rotating API keys every 90 days. You can keep two active keys per project, which lets you rotate without downtime. Revoke a leaked key immediately from the console.
