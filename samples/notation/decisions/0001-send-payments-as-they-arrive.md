# 1. Send payments as they arrive

Date: 2026-06-15

## Status

Accepted

## Context

Payments leave in one batch a night, so a customer's payment can take a day,
and a mistake is found the next morning.

## Decision

A payments hub accepts, checks and routes each payment when it arrives. The
batch is retired once the hub is live.

## Consequences

The ledger and the console must keep up all day. The batch and the hub run side
by side for a month, which has to be reconciled.
