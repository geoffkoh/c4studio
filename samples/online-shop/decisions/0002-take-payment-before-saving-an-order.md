# 2. Take payment before saving an order

Date: 2026-05-18

## Status

Accepted

Supersedes [1. Save orders first](0001-save-orders-first.md)

## Context

One order in forty was saved and never paid for. Staff cancelled them by hand.

## Decision

The Orders API takes the payment first, and saves the order when it succeeds.

## Consequences

Every saved order is paid for. When the payment provider is down, the shop
takes no orders.
