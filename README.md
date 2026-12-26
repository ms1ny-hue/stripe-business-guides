# Stripe business guides

Seven independent, practical starter projects accompanying interactive guides on [Agentic Finance HQ](https://agenticfinancehq.com/resources). Each starter includes its own setup instructions, sample data or stand-ins, implementation prompts and tests.

| Guide | Starter |
| --- | --- |
| [Will your next update break checkout?](https://agenticfinancehq.com/resources/will-an-update-break-checkout) | [checkout-rehearsal-starter](./checkout-rehearsal-starter/) |
| [They paid. Did they get it?](https://agenticfinancehq.com/resources/paid-but-never-delivered) | [paid-and-delivered-starter](./paid-and-delivered-starter/) |
| [Why is your deposit smaller than your sales?](https://agenticfinancehq.com/resources/deposit-smaller-than-sales) | [deposit-check-starter](./deposit-check-starter/) |
| [Can AI read your payments without sending them out?](https://agenticfinancehq.com/resources/private-ai-for-payments) | [ask-your-payments-privately](./ask-your-payments-privately/) |
| [Should you fight this chargeback?](https://agenticfinancehq.com/resources/fight-this-chargeback) | [dispute-desk-starter](./dispute-desk-starter/) |
| [Why did the payment fail?](https://agenticfinancehq.com/resources/why-did-the-payment-fail) | [declined-payments-starter](./declined-payments-starter/) |
| [Which customers cost more than they pay?](https://agenticfinancehq.com/resources/customers-who-cost-more-than-they-pay) | [cost-per-customer-starter](./cost-per-customer-starter/) |

## Start safely

Read the individual README before running a starter. Use synthetic fixtures or a dedicated Stripe sandbox only. Never put live API keys, customer records, or payment credentials in the repository. Some test suites require Docker services or local model runtimes; the offline checks are independent of any live Stripe account. Do not use these examples to authorize live payments, disputes, refunds, customer access, or fulfillment without designing and validating the appropriate controls.

The examples are educational reference implementations, not production services, security certifications, accounting advice, or official Stripe products.

Each starter includes its own MIT license.

- [How much of this sale is really yours?](https://agenticfinancehq.com/resources/how-much-of-this-sale-is-yours) ([share-a-sale-starter](share-a-sale-starter/))

- [Turn what you know into a business](https://agenticfinancehq.com/resources/turn-what-you-know-into-a-business) ([sell-a-lesson-starter](sell-a-lesson-starter/))
