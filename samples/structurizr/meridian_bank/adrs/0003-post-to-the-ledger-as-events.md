# 3. Post to the ledger as events

Date: 2026-05-11

## Status

Accepted

## Context

Instant payments settle in seconds, at any hour. A balance that is right
only after the nightly batch lets customers spend money twice.

## Decision

Every system that moves money publishes a posting to Kafka. The Ledger
consumes postings in order, per account, and posts them as they arrive.
The nightly batch keeps interest, fees and statements only.

## Consequences

Balances are current to the second, and the Notification Service can
tell the customer at once (REQ-005). The Ledger must be idempotent: a
posting can arrive twice.
