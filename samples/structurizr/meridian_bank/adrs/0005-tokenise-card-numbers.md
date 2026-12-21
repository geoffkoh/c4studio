# 5. Tokenise card numbers on arrival

Date: 2026-07-20

## Status

Accepted

## Context

Card numbers reached the ledger, the lakehouse and the contact centre,
and every one of them was in scope for PCI DSS.

## Decision

The Token Vault, behind a hardware security module, is the only place a
card number is stored. Everything else holds a token.

## Consequences

PCI DSS scope shrinks to the Card Platform (REQ-004). Detokenising is a
call to the vault, so it is kept out of every path that does not need
the number.
