# Architecture principles

- **One book of record.** Balances live in the Ledger. Nothing else keeps
  its own.
- **Screen before money moves.** Fraud and sanctions checks happen before
  a payment leaves, not after.
- **Card numbers stay in the vault.** Everything else holds a token.
- **Events, not batches.** A system that changes money publishes it, as
  it happens.
- **Data has an owner.** Each kind of data has one system of record; the
  lakehouse holds copies, never originals.
