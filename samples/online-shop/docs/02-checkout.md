# How a checkout works

![Basket, payment, order saved, confirmation sent](images/checkout.svg)

1. The customer confirms the basket.
2. The Orders API takes the payment.
3. It saves the order only once the payment has gone through.
4. It sends the confirmation.

If the payment provider is down, no order is taken. We chose that on purpose:
see [take payment before saving an order](../decisions/0002-take-payment-before-saving-an-order.md).
