# SQLite review

backend/services/ledger.py creates the v1 schema in a serialized BEGIN IMMEDIATE transaction with WAL, synchronous FULL, secure_delete and foreign keys enabled. Server snapshots key by hash. Sessions have unique digests and a snapshot reference. Records have owner and replay uniqueness constraints, revision checks and cascading ownership. Computation runs outside writes. The application closes the ledger after shutdown. The gateway serializes operations per session.

On startup an empty database migrates from 0 to 1. Version 1 reopens with exact table DDL and foreign-key checks before pruning. Unknown versions and even non-identical v1 table definitions fail closed. This is deliberately strict for a demo. No v2 transition was required. Never edit user_version to bypass a failure.

test_maturity covers interruption, concurrency, durable replay, failed writes, expiry and restart. test_readiness rejects a changed schema retaining version 1. The rollback drill verifies a snapshot, owner and run under the prior release. Use a disposable path. On failure quarantine the affected copy, inspect schema and integrity in isolation and reseed synthetic data in a fresh directory. Never expose these bearer digests as institutional credentials.
