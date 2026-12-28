# Audit Logs

Audit logs record security-relevant actions: sign-ins, key creation and
rotation, role changes, and SSO configuration edits. Each entry carries a
timestamp, actor, action, and target.

Logs are immutable and exported daily to your configured storage. They are
retained for 18 months on Team and Enterprise. API requests themselves are not
written to the audit log.
