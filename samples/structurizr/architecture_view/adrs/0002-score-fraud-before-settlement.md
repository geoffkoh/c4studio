# 2. Score fraud before settlement, not at intake

Date: 2026-11-20

## Status

Accepted

## Context

Scoring at intake delayed every claim while the bureau answered, and most
claims never reach payment.

## Decision

The Assessment Service asks Fraud Screening for a score once a claim has
been estimated, before settlement.

## Consequences

Intake is faster. A claim cannot be paid without a score, which REQ-002
requires.
