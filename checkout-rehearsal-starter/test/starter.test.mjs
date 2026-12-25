// Runs without Docker: the stand-in against Stripe's own code package, the settings, and the list of practice mistakes.
import test from 'node:test'; import assert from 'node:assert/strict'; import {readFileSync} from 'node:fs'; import http from 'node:http'; import {execFileSync} from 'node:child_process'; import Stripe from 'stripe';
import {sign, standIn} from '../stand-in/stripe.mjs'; import {change} from '../breaks/apply.mjs'; import {readSettings} from '../src/settings.mjs'; import {STEPS} from '../rehearsal/steps.mjs';
const key = 'sk_test_pretend', secret = 'whsec_pretend', listen = s => new Promise(d => s.listen(0, '127.0.0.1', () => d(s.address().port))), file = f => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
async function room(answer = () => 200) {
  const got = [], shop = http.createServer(async (q, r) => { let b = ''; for await (const c of q) b += c; got.push({body: b, sig: q.headers['stripe-signature']}); r.statusCode = answer(got.length); r.end(); }), at = await listen(shop);
  const bank = standIn({key, secret, sendTo: `http://127.0.0.1:${at}/`, pageAt: 'http://pay', pause: 5}), port = await listen(bank.server);
  const stripe = new Stripe(key, {protocol: 'http', host: '127.0.0.1', port, maxNetworkRetries: 0}), base = `http://127.0.0.1:${port}`;
  const pay = (s, card = '4242424242424242') => fetch(`${base}/pay/${s.id}`, {method: 'POST', redirect: 'manual', body: new URLSearchParams({card})});
  return {stripe, got, pay, base, bank, port, end: () => { shop.close(); bank.server.close(); shop.closeAllConnections(); bank.server.closeAllConnections(); }};
}
const order = (cents = 6400) => ({mode: 'payment', client_reference_id: 'o1', success_url: 'http://shop/thanks', line_items: [{quantity: 1, price_data: {currency: 'usd', unit_amount: cents, product_data: {name: 'Box'}}}]});

test('a paid page sends a message that Stripe’s own package accepts', async t => {
  const x = await room(); t.after(x.end); const s = await x.stripe.checkout.sessions.create(order()); assert.equal(s.amount_total, 6400);
  const r = await x.pay(s); assert.equal(r.status, 303); assert.equal(r.headers.get('location'), 'http://shop/thanks');
  const e = x.stripe.webhooks.constructEvent(x.got[0].body, x.got[0].sig, secret); assert.equal(e.type, 'checkout.session.completed'); assert.equal(e.data.object.payment_status, 'paid');
  assert.throws(() => x.stripe.webhooks.constructEvent(`${x.got[0].body} `, x.got[0].sig, secret)); assert.throws(() => x.stripe.webhooks.constructEvent(x.got[0].body, x.got[0].sig, 'whsec_other'));
  assert.throws(() => x.stripe.webhooks.constructEvent(x.got[0].body, sign(x.got[0].body, secret, Math.floor(Date.now() / 1000) - 301), secret), /tolerance/);
  assert.equal((await x.pay(s)).status, 409); assert.equal(x.got.length, 1);
});
test('it tries again when the shop does not answer well', async t => { const x = await room(n => n < 3 ? 500 : 200); t.after(x.end); await x.pay(await x.stripe.checkout.sessions.create(order())); assert.deepEqual(x.bank.deliveries.map(d => d.status), [500, 500, 200]); });
test('a declined card pays nothing and leaves the page open', async t => { const x = await room(); t.after(x.end); const s = await x.stripe.checkout.sessions.create(order()); assert.equal((await x.pay(s, '4000000000009995')).status, 402); assert.equal(x.got.length, 0); assert.equal((await x.pay(s)).status, 303); });
test('the same label gives the same page, and another request with it is an error', async t => {
  const x = await room(); t.after(x.end); const o = {idempotencyKey: 'k1'}, a = await x.stripe.checkout.sessions.create(order(), o), b = await x.stripe.checkout.sessions.create(order(), o); assert.equal(a.id, b.id);
  await assert.rejects(x.stripe.checkout.sessions.create(order(500), o), /idempotent/);
});
test('refunds: once, not more than was paid, only for a payment', async t => {
  const x = await room(); t.after(x.end); const s = await x.stripe.checkout.sessions.create(order()); await x.pay(s); const p = (await x.stripe.checkout.sessions.retrieve(s.id)).payment_intent;
  await assert.rejects(x.stripe.refunds.create({payment_intent: s.id}), /No such payment_intent/); assert.equal((await x.stripe.refunds.create({payment_intent: p})).amount, 6400); await assert.rejects(x.stripe.refunds.create({payment_intent: p}), /greater/);
});
test('wrong key and tiny amounts are refused', async t => { const x = await room(); t.after(x.end); await assert.rejects(new Stripe('sk_test_other', {protocol: 'http', host: '127.0.0.1', port: x.port, maxNetworkRetries: 0}).checkout.sessions.create(order()), /Invalid API Key/); await assert.rejects(x.stripe.checkout.sessions.create(order(49)), /at least/); assert.equal((await x.stripe.checkout.sessions.create(order(50))).amount_total, 50); });
test('the shop does not start without its settings, or with a live key', () => {
  const env = {STRIPE_KEY: 'sk_test_x', STRIPE_WEBHOOK_SECRET: 'w', ADMIN_TOKEN: 'a', SITE_URL: 'http://s/', DATABASE_URL: 'd'}; assert.equal(readSettings(env).site, 'http://s');
  for (const k of Object.keys(env)) assert.throws(() => readSettings({...env, [k]: ''}), new RegExp(k)); for (const k of ['sk_live_x', 'rk_live_x', 'pk_test_x']) assert.throws(() => readSettings({...env, STRIPE_KEY: k}), /test key/);
});
test('each practice mistake changes one place, and the shop is still valid code', () => {
  const all = JSON.parse(file('breaks/catalog.json')); assert.equal(all.filter(b => !b.ok).length, 8); assert.equal(all.filter(b => b.ok).length, 2);
  for (const b of all) { const text = change(file(b.file), b); assert.notEqual(text, file(b.file)); execFileSync(process.execPath, ['--input-type=module', '--check'], {input: text}); }
});
test('there are ten rehearsal steps with their own names', () => { assert.equal(STEPS.length, 10); assert.equal(new Set(STEPS.map(s => s[0])).size, 10); });
