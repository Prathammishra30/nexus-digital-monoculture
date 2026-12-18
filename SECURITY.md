# Security boundary

Run NEXUS locally with fictional information only. Keep the listener on loopback, use a private directory and a single worker. PUBLIC_DEMO is a restricted sample mode. No production banking environment is supported. Do not publish an internet-facing service from these instructions.

For suspected exposure, stop the demo, restrict access to artifacts and logs, revoke affected credentials at their issuer, invalidate sessions and preserve redacted evidence privately. Replace credentials in the operator secret store, restart with new values and verify old access fails. Never commit environment files or put keys in NEXT_PUBLIC variables. Do not post vulnerabilities or data publicly. Use a private channel agreed with the repository owner. A monitored disclosure contact is pending.

See [hardening evidence](docs/production-readiness/security-review.md), [monitoring](docs/production-readiness/monitoring-guide.md) and [recovery](docs/production-readiness/backup-and-recovery.md).
