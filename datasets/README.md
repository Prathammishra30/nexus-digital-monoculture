# NEXUS Datasets Directory

This directory stores raw repository manifests, extracted dependency trees, and sample benchmarking data:

- `raw/`: Unprocessed repository dumps, raw manifest JSON/XML/YAML files, and external dataset mirrors.
- `processed/`: Normalized dependency graph JSON lines, node/edge export tables, and historical snapshot data.
- `samples/`: Lightweight curated manifests used for local development, unit tests, and CI/CD validation.

`samples/coop_banks_demo.csv` is an all-`SYNTHETIC` Institution Vendor Register
fixture for the co-operative-bank MVP. It contains no real institution, vendor,
customer, or incident data.
