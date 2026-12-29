# 1. Save orders first

Date: 2026-03-02

## Status

Superseded by [2. Take payment before saving an order](0002-take-payment-before-saving-an-order.md)

## Context

A customer who has filled a basket should not lose it when something fails.

## Decision

The Orders API saves the order, then takes the payment.

## Consequences

Orders that were never paid for have to be found and cancelled.
