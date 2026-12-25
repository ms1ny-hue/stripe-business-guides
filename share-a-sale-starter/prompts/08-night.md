# Compare every night, and get ready for real money

> The book and Stripe must say the same

Write a job that compares our book with Stripe every night: for each share, one transfer, the same cents sent and the same cents returned. It prints each difference in one line and changes nothing.

Then go through this list with me. Do not tick anything that you did not see in the code or in a sandbox:
- The agreement tells sellers when they are paid, and that a refund or a lost dispute takes their share back.
- Whoever answers customers knows who gives refunds, and what happens to the share.
- Our balance at Stripe can carry a bad day: refunds need money that is there.
- Somebody owns the messages that failed, and the shares that wait with a reason.
- We asked a tax adviser about the yearly forms for sellers (in the US: 1099), and about sales tax.
- Live keys are kept apart from sandbox keys, and nobody pasted one into a chat.
