# 4. Score fraud inside the authorisation window

Date: 2026-06-08

## Status

Accepted

## Context

Card fraud was scored after authorisation, so a fraudulent payment was
approved before anyone looked at it.

## Decision

The Authorisation Service asks the Fraud Engine for a score before it
answers the scheme, with a 40 ms budget. Without an answer in time, it
falls back to rules.

## Consequences

Most fraud is declined at the till. The Fraud Engine is now on the card
payment's critical path, and REQ-003's 100 ms budget includes it.
