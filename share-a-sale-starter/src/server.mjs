// A tiny server: the door for Stripe's messages, a form link for sellers, a button for "the work is done".
// Sandbox only: it refuses live keys. Put your own sign-in in front of everything except /stripe.
import {createServer} from 'node:http'; import Stripe from 'stripe';
import {openBook} from './book.mjs'; import {openDesk} from './desk.mjs'; import {createCheckout, createSeller, sellerForm, sellerReady} from './calls.mjs'; import {split} from './split.mjs';

/** @param {{stripe: Stripe, book: ReturnType<typeof openBook>, secrets: string[], ownKey: string, site: string}} parts */
export function makeServer({stripe, book, secrets, ownKey, site}) {
  const desk = openDesk(stripe, book, line => console.log(line));
  const body = async q => { const parts = []; let size = 0; for await (const p of q) { if ((size += p.length) > 1e6) throw Object.assign(new Error('Too large'), {status: 413}); parts.push(p); } return Buffer.concat(parts); };
  const routes = {
    // [guide:door]
    'POST /stripe': async q => {
      const raw = await body(q), signature = String(q.headers['stripe-signature'] ?? ''); let event;
      for (const secret of secrets) try { event = stripe.webhooks.constructEvent(raw, signature, secret); break; } catch { /* the next secret may fit */ }
      if (!event) return [400, {error: 'Not signed by Stripe'}]; // anybody on the internet can call this address
      return [200, {result: await desk.onEvent(event)}]; // if this throws, we answer 500 and Stripe sends it again
    },
    // [/guide:door]
    'POST /sellers': async q => { const {id, email, name} = JSON.parse(String(await body(q))), account = await createSeller(stripe, {id, email, name}); book.addSeller(id, account.id); return [200, {account: account.id}]; },
    'POST /sellers/form': async q => { const {id} = JSON.parse(String(await body(q))), s = book.get('SELECT * FROM sellers WHERE id = ?', id); return [200, {url: (await sellerForm(stripe, s.account, {back: `${site}/back`, again: `${site}/again`})).url, ready: await sellerReady(stripe, s.account)}]; },
    'POST /orders': async q => {
      const {id, name, amount, shares} = JSON.parse(String(await body(q))), s = split(amount, shares); if (s.afterCardFee < 0) return [400, {error: 'Your cut does not cover the card fee', yours: s.yours}];
      book.addOrder(id, amount, s.shares); return [200, {pay: (await createCheckout(stripe, {setup: 'separate', order: id, name, amount, site})).url}];
    },
    'POST /delivered': async q => { const {id} = JSON.parse(String(await body(q))); await desk.delivered(id); return [200, {shares: desk.shares(id)}]; },
  };
  const server = createServer(async (q, r) => {
    let status = 404, out = {error: 'Not here'};
    try {
      const path = `${q.method} ${q.url?.split('?')[0]}`, route = routes[path];
      if (route) [status, out] = path !== 'POST /stripe' && q.headers.authorization !== `Bearer ${ownKey}` ? [401, {error: 'Your own key is missing'}] : await route(q);
    } catch (e) { console.error(e.message); status = e.status ?? 500; out = {error: 'Something went wrong. It is in the log.'}; }
    r.writeHead(status, {'content-type': 'application/json'}).end(JSON.stringify(out));
  });
  return {server, desk};
}

if (import.meta.main ?? process.argv[1]?.endsWith('server.mjs')) {
  const {STRIPE_SECRET_KEY: key = '', STRIPE_WEBHOOK_SECRETS = '', OWN_KEY: ownKey = '', SITE: site = 'http://localhost:4300', BOOK = 'book.db'} = process.env;
  if (!/^(sk|rk)_test_/.test(key)) throw new Error('Set STRIPE_SECRET_KEY to a sandbox key (sk_test_...). Live keys are refused.');
  if (!STRIPE_WEBHOOK_SECRETS || ownKey.length < 16) throw new Error('Set STRIPE_WEBHOOK_SECRETS, and an OWN_KEY of 16 characters or more.');
  const {server, desk} = makeServer({stripe: new Stripe(key), book: openBook(BOOK), secrets: STRIPE_WEBHOOK_SECRETS.split(','), ownKey, site});
  const tick = () => desk.catchUp().catch(e => console.error(`Catching up failed: ${e.message}`)); await tick(); setInterval(tick, 3_600_000).unref();
  server.listen(4300, '127.0.0.1', () => console.log('Listening on http://127.0.0.1:4300'));
}
