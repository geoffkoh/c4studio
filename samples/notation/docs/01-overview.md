# Overview

The bank sends its payments in one batch a night. The payments hub replaces
it: each payment is accepted, checked and routed when it arrives, and the
ledger and every other system hear about it at once.

This page is an example of documentation kept beside a model. It is a Markdown
file in `docs/`, and both the DSL and the CALM version show it.

## What changes

| | Today | With the hub |
| --- | --- | --- |
| When a payment goes out | Overnight | Within seconds |
| Who picks the scheme | A person, by rule book | The payment router |
| What an analyst sees | A report the next morning | Payments waiting, as they stop |

## How it gets there

![Three stages: the batch alone, the batch and the hub side by side, then the hub alone](images/cut-over.svg)

The batch and the hub run side by side until the hub has carried a full month
of payments. The batch is then switched off: see the decision to
[send payments as they arrive](../decisions/0001-send-payments-as-they-arrive.md).

Next: [a payment, step by step](02-a-payment-step-by-step.md).
