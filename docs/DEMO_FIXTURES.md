# SYNTHETIC scenarios

Run python -m scripts.gateway_smoke from the repository root. The script binds an ephemeral loopback port, checks health, readiness and graph summaries, resolves outage evidence, checks cross-session denial and renders HTML.

* register-v1 preserves the original 25 fictional institutions, 12 vendors, 90 nodes and 112 edges. shared_tsp_outage uses the configured target. Incomplete dependencies leave 38 services indeterminate. Do not count them as available.
* complete-v2 in backend/services/fixtures.py isolates one synthetic UPI service with criticality 5. The primary and ready backup share region:shared. correlated_backup_failure disables both. independent_backup_mitigation adds vendor:independent hosted in region:other as READY on a copy. The modeled service is restored under this failure only. VERIFIED here denotes stipulated fixture facts. No operational failover was tested.
