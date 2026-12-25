# Make your page boring for card testers

> if it happened to you once, it can again

Make it hard to test stolen cards on our site. Read https://docs.stripe.com/disputes/prevention/card-testing first.

- Tell me whether we use Stripe Checkout or the Payment Element as Stripe recommends, or something older. If older, plan the move first: Stripe's own protection works best there.
- Find every place where someone without an account can start a payment or save a card. Add a limit per visitor and per session, and a check for robots that our server verifies.
- Think about a minimum amount for gifts, tips and gift cards.
- Make sure that our secret key is nowhere in the website, the app or the repository.
- Give me a way to find and refund the small payments that went through, in one list that I approve before anything is refunded.

Prove it in a sandbox: a script that makes 50 quick attempts is stopped, and a normal customer who types a wrong code twice is not.
