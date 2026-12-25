# Build a stand-in for the payment company

> So that the rehearsal needs no internet and no key

The rehearsal needs a small server that plays our payment company. Write one with no packages, only for the requests that our code really sends. Look them up in our code first and list them.

It must:
- remember what it was asked, so that a payment page that was created can be paid, declined or expire
- refuse a wrong key, amounts that are not whole numbers, and amounts below the payment company's minimum
- give the same answer for the same idempotency key, and an error if the request differs
- send its messages signed the way the payment company documents, and try again when we do not answer with success
- have test-only addresses to send a message again and to let a payment page expire

Check the format against the official documentation, not from memory, and link the pages in a comment. Prove the signatures with the payment company's own code package: a good message is accepted, a changed one, one with another secret and one that is six minutes old are refused.

Say in the README that it is a stand-in and what it does not know.
