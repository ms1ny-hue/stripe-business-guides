# When the customer gets money back

> The shares follow, whoever pressed Refund

Make every refund and every lost dispute bring the same part of each share back.

- React to Stripe's message `charge.refunded`, not to our own button. Then a refund from the Stripe Dashboard works as well.
- `amount_refunded` is the total so far. Work out what should have come back in total, and take only the difference.
- A dispute opens: hold what has not gone out, and take nothing back yet. Lost: undo the sale for everybody. Won: send what we held.
- If the seller's balance is empty, Stripe refuses. Write down what they owe, and take it off their next share. Show it to them.
- In a setup with an application fee, decide whether our cut goes back too. If it stays, the seller pays for the customer's change of mind.

Prove it: half a refund and then the rest, the same message twice, a refund before the share went out, a refund after the seller cashed out, and a dispute that we win.
