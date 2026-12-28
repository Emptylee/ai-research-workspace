# Data Retention

Raw meter readings are retained according to the project's plan: 30 days on
Starter, 12 months on Team, and a configurable window on Enterprise.
Aggregated hourly rollups are kept for 5 years on all paid plans.

Deleting a project removes raw readings within 24 hours, but rollups and audit
logs are retained for 90 days for compliance. Changing a retention setting
applies to new data only; existing data is not backfilled or re-deleted.
Retention is enforced by a nightly job.
