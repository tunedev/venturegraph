# VentureGraph

An open-source company-intelligence data platform. It ingests heterogeneous public sources,
resolves company identities, classifies corporate relationships from text with evidence,
and answers structured discovery queries with provenance, measured correctness and
measured cost.

Status: early development. Labelling rules live in
[`evaluations/annotation_guide.md`](evaluations/annotation_guide.md).

## Quickstart

Requires Docker and [uv](https://docs.astral.sh/uv/).

    make up     # Postgres
    make test   # unit and integration tests
    make down
