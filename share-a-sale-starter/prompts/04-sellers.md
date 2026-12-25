# Let sellers sign up

> Stripe asks for the name, the ID and the bank account, not you

Add sign-up for sellers with Stripe Connect. Use the Accounts v2 API and read docs.stripe.com/connect/accounts-v2 first. Do not use the old account types (Standard, Express, Custom), which many tutorials still show.

- Create the account with the responsibilities from our choice of setup: who pays Stripe's fees, and who carries a negative balance. Show me both values before you write them. They cannot be changed later.
- Send the seller to Stripe's own form with an account link. Make a new link each time. Never mail it or save it.
- Coming back from the form does not mean that it is finished. Ask Stripe whether the seller can receive money, and show "one thing is missing" with a new link if not.
- Listen for changes, because Stripe can ask for more papers months later.

Prove it in a sandbox: one seller who finishes the form, one who leaves in the middle, and one who comes back the next day.
