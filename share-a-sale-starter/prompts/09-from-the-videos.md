# You built the app from Stripe's videos

> Bring the newsletter app in Ruby on Rails up to date

Our app follows Stripe's video series "Build and monetize a creator platform with Stripe Connect" from 2023, in Ruby on Rails. Read our code and Stripe's current docs. Then make a list of what is out of date, and wait for my yes before you change anything.

Check these on purpose:
- The versions of Rails and Ruby: do they still get security fixes?
- Accounts: do we create Standard, Express or Custom accounts? Compare with Accounts v2. Which accounts can stay as they are?
- The address that takes Stripe's messages: is the signature checked on the raw body before the message is saved?
- The same message twice: does the second one do nothing?
- `subscription_data[transfer_data][amount_percent]`: with our price, what is left for us after the card fee and Stripe's fee for subscriptions?
- A refund of one month: does the author's part come back?
- `card` written by hand as the only way to pay.

For each point: what we have, what the docs say today with the link, what can go wrong, and how much work the change is.
