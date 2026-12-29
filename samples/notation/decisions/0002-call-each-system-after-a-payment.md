# 2. Call each system after a payment

Date: 2026-07-06

## Status

Superseded by [3. Publish payment events](0003-publish-payment-events.md)

## Context

Several systems need to know that a payment was booked.

## Decision

The router calls each of them in turn.

## Consequences

The router has to know every system that cares, and waits for the slowest.
