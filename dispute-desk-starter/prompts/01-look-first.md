# Look at what we have

> What happens today when a dispute comes in, and what is missing

Read our code and tell me what happens today when a customer disputes a payment. Change nothing.

Answer in a table: where we hear about it, who looks at it, where the proof lives (order, delivery, messages, policy, logs), how we answer, and how we know the deadline.

Then list the gaps, the most expensive first. Look for these on purpose:
- Nobody is told when `charge.dispute.created` arrives, or nobody owns it.
- The deadline (`evidence_details.due_by`) is not shown anywhere.
- We cannot find the delivery page or the messages for an old order.
- The refund policy is not saved as the customer saw it on the day of the sale.
- Code or a tool can answer or accept a dispute without a person. Check whether Stripe's Smart Disputes auto-respond is on: ask me, do not guess.

End with the three smallest changes that would help most.
