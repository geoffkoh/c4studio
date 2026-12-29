# 6. Move statements to the data platform

Date: 2026-11-30

## Status

Proposed

## Context

The End-of-Day Batch renders statements from the ledger database, which
is busiest at night.

## Decision

Render statements from the lakehouse, which already holds every posting.

## Consequences

The ledger database does less at night. A statement waits for the
lakehouse's copy, which is minutes behind.
