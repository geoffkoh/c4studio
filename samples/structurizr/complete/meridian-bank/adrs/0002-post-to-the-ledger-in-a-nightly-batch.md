# 2. Post to the ledger in a nightly batch

Date: 2026-03-16

## Status

Superseded by [3. Post to the ledger as events](0003-post-to-the-ledger-as-events.md)

## Context

The ledger was built for a branch bank. Card and payment systems kept
their own balances during the day and the ledger caught up overnight.

## Decision

Keep the nightly batch for the first release of the app.

## Consequences

Balances in the app could be hours out of date, and two systems had to
agree on every balance.
