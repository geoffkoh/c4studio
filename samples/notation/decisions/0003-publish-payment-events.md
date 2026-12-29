# 3. Publish payment events

Date: 2026-09-21

## Status

Accepted

## Context

Calling each system after a payment (see
[the earlier decision](0002-call-each-system-after-a-payment.md)) made the router wait, and
a new system meant a new release.

## Decision

The router publishes one event for each change of state. Whoever needs it
reads it.

## Consequences

Systems hear of a payment a moment after it is booked, not in the same step.
Events become a contract, so their format is versioned.
