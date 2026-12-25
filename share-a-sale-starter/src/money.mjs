// Where every cent goes when one payment is shared. Whole cents only, no Stripe account needed.
// The calculators in the guide run this same file.

/** Stripe's US list prices, read in December 2026. Yours may differ: change them here. */
export const PRICES = {
  cardRate: 0.029, cardFixed: 30,        // each card payment
  billingRate: 0.007,                    // on top, if it is a subscription
  dispute: 1500, answer: 1500,           // each dispute, and each answer by hand (the second comes back if you win)
  failedBank: 400,                       // a US bank debit that fails
  account: 200, payoutRate: 0.0025, payoutFixed: 25, // Connect: each seller paid in a month, and each payout
};
export const cardFee = cents => Math.round(cents * PRICES.cardRate) + PRICES.cardFixed;

export const SETUPS = {
  direct: 'The customer pays the seller',
  destination: 'The customer pays you, one seller gets a share at once',
  separate: 'The customer pays you, you send the shares later',
};

/**
 * Follows one sale to its end.
 * what: good | refund | accepted | lost | won     (the last three are a dispute)
 * undo: just | back | both     just = only pay the customer back
 *                              back = also take back what the seller got
 *                              both = also return your own cut to the seller
 * gone: the seller has already moved the money to their bank
 */
export function follow({setup, amount, share, what = 'good', undo = 'just', gone = false}) {
  const cut = amount - share, fee = cardFee(amount), direct = setup === 'direct', all = setup === 'destination' ? amount : share;
  if (!(Number.isInteger(amount) && Number.isInteger(share) && share >= 0 && share <= amount)) throw new Error('Use whole cents, and a share that is not larger than the sale');
  const steps = [], go = (from, to, cents, say, refused = false) => { if (cents > 0) steps.push({from, to, cents, say, refused}); };
  const home = direct ? 'seller' : 'you'; // the account that holds the payment also pays for what goes wrong

  // The sale
  go('customer', home, amount, direct ? 'The customer pays. The money lands with the seller.' : 'The customer pays. The money lands with you.');
  go(home, 'stripe', fee, 'Stripe takes its card fee.');
  if (direct) go('seller', 'you', cut, 'Your cut moves to you as an application fee.');
  else if (setup === 'destination') { go('you', 'seller', amount, 'Stripe sends the whole amount on to the seller, in the same moment.'); go('seller', 'you', cut, 'Your cut comes back to you as an application fee.'); }
  else go('you', 'seller', share, 'You send the seller their share.');
  if (what === 'good') return finish(steps);

  // What goes wrong
  const dispute = what !== 'refund', fought = what === 'lost' || what === 'won';
  if (dispute) {
    go(home, 'customer', amount, 'The customer disputes the payment. Their bank takes all of it back.');
    go(home, 'stripe', PRICES.dispute, 'Stripe takes its dispute fee. It never comes back.');
    if (fought) go(home, 'stripe', PRICES.answer, 'You answer the bank by hand. That costs a second fee.');
    if (what === 'won') { go('customer', home, amount, 'The bank agrees with you. The money comes back.'); go('stripe', home, PRICES.answer, 'The second fee comes back too.'); return finish(steps); }
  } else if (direct && gone) {
    go('seller', 'customer', amount, 'You press Refund, but the seller’s balance is empty. The refund waits, for up to 45 days, and then it fails.', true);
    return finish(steps);
  } else if (setup === 'destination' && gone && undo !== 'just') {
    go('you', 'customer', amount, 'You press Refund and ask for the share back. The seller’s balance is empty, so Stripe refuses both.', true);
    go('you', 'customer', amount, 'You refund the customer from your own money.');
    return finish(steps);
  } else go(home, 'customer', amount, direct ? 'The refund comes out of the seller’s balance.' : 'The refund comes out of your balance.');

  // Who ends up paying for it
  if (direct) { if (undo === 'both') go('you', 'seller', cut, 'You return your cut to the seller.'); }
  else if (undo !== 'just') {
    if (gone) go('seller', 'you', all, 'You ask for the share back. The seller’s balance is empty, so Stripe refuses.', true);
    else {
      go('seller', 'you', all, setup === 'destination' ? 'You take back the transfer. That is the whole amount, not only the share.' : 'You take back the share that you sent.');
      if (setup === 'destination' && undo === 'both') go('you', 'seller', cut, 'You return your cut to the seller.');
    }
  }
  return finish(steps);
}
function finish(steps) {
  const end = {customer: 0, you: 0, seller: 0, stripe: 0}, after = [];
  for (const s of steps) { if (!s.refused) { end[s.from] -= s.cents; end[s.to] += s.cents; } after.push({...end}); }
  return {steps, after, end};
}

/** A month of sales: what is left of your cut. Everything in cents, except cutRate, refunds and the counts. */
export function month({amount, cutRate, cutFixed = 0, sales, sellers, payouts = 4, refunds = 0, disputes = 0, subscription = false, careful = true}) {
  const cut = Math.min(amount, Math.round(amount * cutRate) + cutFixed), share = amount - cut, fee = cardFee(amount) + (subscription ? Math.round(amount * PRICES.billingRate) : 0);
  const undone = Math.round(sales * refunds) + disputes, good = Math.max(0, sales - undone), sent = good * share;
  const connect = sellers * PRICES.account + Math.min(sellers * payouts, good) * PRICES.payoutFixed + Math.round(sent * PRICES.payoutRate);
  const lines = {cuts: good * cut, cardFees: -sales * fee, disputeFees: -disputes * PRICES.dispute, connect: -connect, notTakenBack: careful ? 0 : -undone * share};
  const left = Object.values(lines).reduce((a, b) => a + b, 0);
  return {cut, share, fee, perSale: cut - fee, good, undone, lines, left};
}
/** The smallest cut, as a share of the price, that leaves nothing and loses nothing over the month. */
export function lowestCut(input) {
  let low = 0, high = 1; if (month({...input, cutRate: 1, cutFixed: 0}).left < 0) return null;
  for (let i = 0; i < 40; i++) { const mid = (low + high) / 2; if (month({...input, cutRate: mid, cutFixed: 0}).left >= 0) high = mid; else low = mid; }
  return high;
}
