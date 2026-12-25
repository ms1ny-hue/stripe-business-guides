import test from 'node:test'; import assert from 'node:assert/strict'; import Stripe from 'stripe';
import {openBook} from '../src/book.mjs'; import {makeServer} from '../src/server.mjs'; import {standIn} from '../src/standin.mjs'; import {createSeller} from '../src/calls.mjs'; import {checkoutParams, createCheckout, refund, sendShare, takeBack, takeBackAll} from '../src/calls.mjs';

test('the door: only messages that Stripe signed, and only with our own key', async () => {
  const w = standIn(), real = new Stripe('sk_test_offline'), book = openBook(), secrets = ['whsec_old', 'whsec_new'], ownKey = 'a-long-random-key', stripe = {...w.stripe, webhooks: real.webhooks};
  const {server, desk} = makeServer({stripe, book, secrets, ownKey, site: 'https://example.com'}); await new Promise(r => server.listen(0, '127.0.0.1', r)); const at = `http://127.0.0.1:${server.address().port}`;
  const ask = async (path, body, headers = {authorization: `Bearer ${ownKey}`}) => { const r = await fetch(at + path, {method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body), headers}); return [r.status, await r.json()]; };
  const signed = (e, secret) => { const payload = JSON.stringify(e); return [payload, {'stripe-signature': real.webhooks.generateTestHeaderString({payload, secret})}]; };
  try {
    const a = await createSeller(w.stripe, {id: 'ana', email: 'ana@example.com', name: 'Ana'}); book.addSeller('ana', a.id);
    assert.equal((await ask('/orders', {}, {}))[0], 401); assert.equal((await ask('/nothing', {}))[0], 404);
    assert.deepEqual((await ask('/orders', {id: 'cheap', name: 'Sticker', amount: 200, shares: [{seller: 'ana', percent: 90}]}))[0], 400);
    assert.equal((await ask('/orders', {id: 'o1', name: 'Class', amount: 10000, shares: [{seller: 'ana', percent: 80}]}))[0], 200);
    const sale = [...w.things.values()].find(t => t.object === 'checkout.session'), e = w.pays(sale);
    assert.equal((await ask('/stripe', e, {}))[0], 400); assert.equal((await ask('/stripe', ...signed(e, 'whsec_wrong')))[0], 400);
    const [text, head] = signed(e, 'whsec_new'); assert.equal((await ask('/stripe', text.replace('paid', 'PAID'), head))[0], 400); assert.equal(desk.order('o1').paid, 0);
    assert.deepEqual(await ask('/stripe', text, head), [200, {result: 'done'}]); assert.deepEqual(await ask('/stripe', ...signed(e, 'whsec_old')), [200, {result: 'seen before'}]);
    assert.equal((await ask('/delivered', {id: 'o1'}))[1].shares[0].state, 'sent'); assert.equal(w.money[a.id], 8000);
  } finally { server.close(); }
});
test('stripe-mock accepts the shape of every v1 call', {skip: !process.env.STRIPE_MOCK && 'set STRIPE_MOCK=localhost:12111 with stripe-mock running'}, async () => {
  const [host, port] = process.env.STRIPE_MOCK.split(':'), stripe = new Stripe('sk_test_123', {host, port: Number(port), protocol: 'http', maxNetworkRetries: 0}), account = 'acct_1032D82eZvKYlo2C';
  for (const setup of ['direct', 'destination', 'separate']) { assert.ok(checkoutParams({setup, order: 'o1', name: 'Class', amount: 10000, cut: 2000, account, site: 'https://example.com'})); assert.match((await createCheckout(stripe, {setup, order: `o-${setup}`, name: 'Class', amount: 10000, cut: 2000, account, site: 'https://example.com'})).object, /checkout.session/); assert.equal((await refund(stripe, {setup, payment: 'pi_1', cents: 5000, account, key: `r-${setup}`})).object, 'refund'); }
  const t = await sendShare(stripe, {order: 'o1', seller: 'ana', account, cents: 8000, charge: 'ch_1'}); assert.equal(t.object, 'transfer');
  assert.equal((await takeBack(stripe, {transfer: t.id, cents: 4000, total: 4000})).object, 'transfer_reversal'); assert.equal((await takeBackAll(stripe, {transfer: t.id, cents: 8000})).object, 'transfer_reversal');
  assert.ok((await stripe.transfers.list({destination: account, transfer_group: 'o1', limit: 100})).data); assert.equal((await stripe.paymentIntents.retrieve('pi_1')).object, 'payment_intent');
  await assert.rejects(stripe.transfers.create({amount: 1, currency: 'usd', destination: account, nonsense: true})); // so that a pass means something
});
