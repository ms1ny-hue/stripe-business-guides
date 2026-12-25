# Retry with care, and know when to stop

> every wasted try can make banks trust you less

Make our automatic retries careful.

- If Stripe Billing already retries for us (Smart Retries), do not add a second layer. Tell me what is switched on.
- Obey `outcome.advice_code`: after do_not_try_again, never charge that card again for this payment. After confirm_card_data, ask the customer.
- Never retry a card after expired_card, lost_card, stolen_card, pickup_card or a withdrawn permission. Ask for a new card instead, once, politely.
- At most eight tries for one payment, spread over days. Stripe recommends that maximum.
- Use an idempotency key per try, so that a crash cannot charge twice.
- Stop at once when the customer pays another way.

Prove it with a fake clock and a stand-in for Stripe: an expired card is tried once; insufficient funds is tried again on later days and stops after success; a crash between the charge and our own record does not charge twice.
