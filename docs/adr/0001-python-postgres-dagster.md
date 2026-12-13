# 0001: Python, Postgres and Dagster

Status: accepted

## Context

The platform ingests external sources, resolves entities, classifies text with LLMs and
serves structured queries. The data-engineering tooling for these jobs (orchestration,
probabilistic record linkage, LLM agent frameworks) is Python-first. The dataset is
hundreds to low thousands of companies, which is small.

## Decision

- Python 3.13, managed with uv, one package in src layout.
- Postgres as the single store for raw, staging and canonical data. `pg_trgm` covers
  fuzzy name matching.
- Dagster for orchestration, chosen for software-defined assets, partitions, backfills and
  asset checks.
- Hexagonal layout: `core` holds domain types and rules and imports no IO or vendor
  library. `adapters` hold everything that talks to the outside world. An architecture
  test enforces the boundary.

## Consequences

- No distributed warehouse or stream processor until data volume demands one.
- Vendor libraries (LLM SDKs, agent frameworks) are replaceable by adding an adapter.
- Contributors need Docker and uv to run the full test suite.
