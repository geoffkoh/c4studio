# How money moves

Every movement of money ends as a posting to the **Ledger**, the bank's
book of record (decision 3).

1. A customer starts a payment in the app or online, or a licensed third
   party starts one through the **Open Banking Gateway**.
2. The **Payments Hub** validates it, has it screened for fraud and
   sanctions, and routes it to the instant payments scheme.
3. The router posts the debit to the Ledger as an event, and the
   **Notification Service** tells the customer.

Card payments take the same last step: the **Card Platform** authorises
the tap, with a fraud score inside the authorisation window (decision 4),
and posts it to the Ledger.
