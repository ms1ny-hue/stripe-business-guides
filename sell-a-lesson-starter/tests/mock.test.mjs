// Sends our calls to stripe-mock, Stripe's own test server. It checks their form. Start it first: STRIPE_MOCK=12111 npm test
import test from 'node:test'; import assert from 'node:assert/strict'; import Stripe from 'stripe'; import {openBook} from '../src/book.mjs'; import {openShop} from '../src/shop.mjs'; import {LESSONS} from './kit.mjs';
const port = process.env.STRIPE_MOCK;
test('our calls have the right form', {skip: !port && 'stripe-mock is not running'}, async () => {
  const stripe = new Stripe('sk_test_123', {host: '127.0.0.1', port: Number(port), protocol: 'http', maxNetworkRetries: 0}), shop = openShop({stripe, book: openBook(), lessons: LESSONS, site: 'https://example.com'});
  assert.match((await shop.checkout(LESSONS[0], 'key')).id, /^cs_/); await shop.sync('cs_test_1'); await shop.onEvent({type: 'charge.refunded', data: {object: {payment_intent: 'pi_1'}}}); assert.ok(Array.isArray((await stripe.disputes.list({payment_intent: 'pi_1'})).data)); assert.equal(typeof (await shop.catchUp()), 'number');
  await assert.rejects(stripe.checkout.sessions.create(/** @type {any} */ ({mode: 'payment', nonsense: 1})));
});
