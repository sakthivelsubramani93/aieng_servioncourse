# Incident Response Runbook

## Severity levels
Severity 1 is a full outage or data loss affecting many customers. Severity 2 is a major feature degraded for some customers. Severity 3 is a minor issue with a workaround.

## Acknowledgement targets
The on-call engineer must acknowledge a Severity 1 page within 5 minutes and a Severity 2 page within 15 minutes. Severity 3 issues are handled during business hours.

## On-call rotation
On-call shifts last 7 days and rotate every Monday at 10:00. Engineers on call receive a stipend of 300 USD per shift week. Swapping shifts needs the approval of the team lead.

## Escalation
If a Severity 1 incident is not mitigated within 30 minutes, the on-call engineer escalates to the engineering manager, and after 60 minutes to the CTO. A status page update must be posted within 15 minutes of declaring the incident.

## Postmortems
A blameless postmortem is required for every Severity 1 and 2 incident and must be published within 5 business days.
