import test from 'node:test'; import assert from 'node:assert/strict';
import {PRICES, SETUPS, cardFee, follow, lowestCut, month} from '../src/money.mjs'; import {partOf, split} from '../src/split.mjs';
import {standIn} from '../src/standin.mjs'; import {createCheckout, createSeller, refund, takeBack, takeBackAll} from '../src/calls.mjs';

test('examples from Stripe’s own docs and videos', () => {
  assert.equal(cardFee(10000), 320);
  assert.deepEqual(follow({setup: 'direct', amount: 1000, share: 877}).end, {customer: -1000, you: 123, seller: 818, stripe: 59}); // docs.stripe.com/connect/direct-charges
  assert.equal(follow({setup: 'destination', amount: 1000, share: 877}).end.you, 64); // docs.stripe.com/connect/destination-charges
  assert.equal(split(10000, [{seller: 'restaurant', cents: 7000}, {seller: 'driver', cents: 2000}]).afterCardFee, 680); // docs.stripe.com/connect/separate-charges-and-transfers
  assert.equal(follow({setup: 'separate', amount: 1000, share: 900}).end.you, 41); // video 7
  assert.equal(month({amount: 2000, cutRate: .05, sales: 1, sellers: 0, subscription: true}).perSale, -2); // video 8, with today's prices
});
test('one refund, three ways to press the button', () => {
  const you = undo => follow({setup: 'destination', amount: 10000, share: 8000, what: 'refund', undo}).end;
  assert.deepEqual([you('just').you, you('just').seller], [-8320, 8000]); assert.deepEqual([you('back').you, you('back').seller], [1680, -2000]); assert.deepEqual([you('both').you, you('both').seller], [-320, 0]);
});
test('no cent appears or disappears, in 5 x 3 x 3 x 2 endings and 300 amounts', () => {
  let n = 0; for (let i = 0; i < 300; i++) { const amount = 100 + i * 977, share = Math.round(amount * (i % 100) / 100);
    for (const setup in SETUPS) for (const what of ['good', 'refund', 'accepted', 'lost', 'won']) for (const undo of ['just', 'back', 'both']) for (const gone of [false, true]) { const {end, steps} = follow({setup, amount, share, what, undo, gone}); assert.equal(end.customer + end.you + end.seller + end.stripe, 0); assert.ok(steps.every(s => Number.isInteger(s.cents))); n++; } }
  assert.equal(n, 27000);
});
test('the pictures and the calls to Stripe end with the same balances', async () => {
  const UNDO = {direct: ['both'], destination: ['both'], separate: ['back']};
  for (const setup of Object.keys(SETUPS)) for (const what of ['good', 'refund', 'accepted', 'lost', 'won']) {
    const w = standIn(), s = w.stripe, a = await createSeller(s, {id: 'ana', email: 'ana@example.com', name: 'Ana'}); w.money[a.id] += 50000; // from other sales: taking back $100 needs $100 in the balance, and this sale left less
    const sale = await createCheckout(s, {setup, order: 'o', name: 'Class', amount: 10000, cut: 2000, account: a.id, site: 'https://example.com'}); w.pays(sale);
    const payment = w.things.get(sale.id).payment_intent, charge = w.things.get(w.things.get(payment).latest_charge), share = setup === 'separate' ? await s.transfers.create({amount: 8000, currency: 'usd', destination: a.id, source_transaction: charge.id}) : null;
    if (what === 'refund') { await refund(s, {setup, payment, account: a.id, key: 'r'}); if (share) await takeBack(s, {transfer: share.id, cents: 8000, total: 8000}); }
    else if (what !== 'good') { const d = w.disputes(sale); if (what !== 'accepted') w.answers(d, what === 'won'); if (what !== 'won' && share) await takeBack(s, {transfer: share.id, cents: 8000, total: 8000}); if (what !== 'won' && setup === 'destination') await takeBackAll(s, {transfer: charge.transfer, cents: 10000}); }
    const undo = setup === 'direct' && what !== 'refund' ? 'just' : UNDO[setup][0], {end} = follow({setup, amount: 10000, share: 8000, what, undo});
    assert.deepEqual({customer: w.money.customer, you: w.money.you, seller: w.money[a.id] - 50000, stripe: w.money.stripe}, end, `${setup} ${what}`);
  }
});
test('with only this sale in the balance, a refund in the first two setups is refused', async () => {
  for (const setup of ['direct', 'destination']) {
    const w = standIn(), s = w.stripe, a = await createSeller(s, {id: 'ana', email: 'ana@example.com', name: 'Ana'}), sale = await createCheckout(s, {setup, order: 'o', name: 'Class', amount: 10000, cut: 2000, account: a.id, site: 'https://example.com'}); w.pays(sale);
    await assert.rejects(refund(s, {setup, payment: w.things.get(sale.id).payment_intent, account: a.id, key: 'r'}), {code: 'balance_insufficient'});
  }
});
test('split: rounding, limits and mistakes', () => {
  const s = split(9999, [{seller: 'a', percent: 33.33}, {seller: 'b', percent: 33.33}]); assert.equal(s.shares[0].cents + s.shares[1].cents + s.yours, 9999);
  assert.ok(split(200, [{seller: 'a', percent: 90}]).afterCardFee < 0);
  for (const bad of [[0, []], [10.5, []], [100, [{seller: 'a', percent: 60}, {seller: 'b', percent: 50}]], [100, [{seller: 'a', percent: 10}, {seller: 'a', percent: 10}]], [100, [{seller: 'a', percent: 0}]], [100, [{seller: 'a', cents: -5}]], [100, [{seller: 'a'}]]]) assert.throws(() => split(...bad));
  assert.equal(partOf(8000, 5000, 10000), 4000); assert.equal(partOf(3333, 10000, 10000), 3333); assert.equal(partOf(3333, 99999, 10000), 3333);
});
test('a month: the lowest cut really is the border', () => {
  const input = {amount: 5000, sales: 200, sellers: 10, payouts: 4, refunds: .03, disputes: 1}, border = lowestCut(input);
  assert.ok(month({...input, cutRate: border}).left >= 0); assert.ok(month({...input, cutRate: border - .002}).left < 0);
  assert.ok(month({...input, cutRate: .2, careful: false}).left < month({...input, cutRate: .2}).left); assert.equal(lowestCut({...input, amount: 20}), null);
  assert.equal(PRICES.dispute, 1500);
});
