# A payment, step by step

1. Core banking sends an instruction to the payment router.
2. The router asks for a fraud score. The supplier is not chosen yet: see the open point `OPN-002`.
3. It looks up which scheme the receiving bank takes.
4. It books the payment in the ledger and sends it to the scheme.
5. It publishes what happened, so other systems need not ask.

A payment the router cannot match waits in the operations console, where a
payments analyst clears it.

> The router is sized for a score and a routing decision inside one second.
> That is an assumption, `ASM-008`, until the load tests.
