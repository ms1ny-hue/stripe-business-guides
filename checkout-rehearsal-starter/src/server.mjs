// Fern & Kettle, a made-up shop with one product. Small on purpose: the interesting part is how it gets tested.
import http from 'node:http'; import {timingSafeEqual} from 'node:crypto'; import Stripe from 'stripe'; import pg from 'pg';
import {readSettings} from './settings.mjs';
const set = readSettings(), PRICE = 64, PRODUCT = 'Tea gift box';
const stripe = new Stripe(set.key, {maxNetworkRetries: 1, timeout: 5000, ...(set.stripeAt && {protocol: set.stripeAt.protocol.slice(0, -1), host: set.stripeAt.hostname, port: set.stripeAt.port})});
const db = new pg.Pool({connectionString: set.database}); db.on('error', e => console.error('database', e.message));

const page = (title, body) => `<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>${title}</title><style>body{font:18px/1.5 system-ui;max-width:34rem;margin:3rem auto;padding:0 1rem;color:#223}button{font:inherit;padding:.6rem 1.4rem;background:#245;color:#fff;border:0;border-radius:.5rem}</style><h1>${title}</h1>${body}</html>`;
const read = async (q, max = 1e6) => { const parts = []; let n = 0; for await (const c of q) { n += c.length; if (n > max) throw new Error('too long'); parts.push(c); } return Buffer.concat(parts); };
const isAdmin = q => { const a = Buffer.from(String(q.headers['x-admin-token'] ?? '')), b = Buffer.from(set.adminToken); return a.length === b.length && timingSafeEqual(a, b); };
const json = (r, code, body) => { r.writeHead(code, {'content-type': 'application/json'}); r.end(JSON.stringify(body)); };
const html = (r, code, body) => { r.writeHead(code, {'content-type': 'text/html; charset=utf-8'}); r.end(body); };

async function buy(q, r) {
  const {orderNumber} = await import('./order-number.mjs'); // loaded only when somebody buys
  const id = orderNumber();
  await db.query("insert into orders (id, state) values ($1, 'waiting')", [id]);
  const session = await stripe.checkout.sessions.create({
    mode: 'payment', client_reference_id: id,
    line_items: [{quantity: 1, price_data: {currency: 'usd', unit_amount: PRICE * 100, product_data: {name: PRODUCT}}}],
    success_url: `${set.site}/thanks?order=${id}`, cancel_url: `${set.site}/`,
  }, {idempotencyKey: `buy-${id}`});
  await db.query('update orders set session = $2 where id = $1', [id, session.id]);
  r.writeHead(303, {location: session.url}); r.end();
}

/** Stripe's messages. Paid orders are delivered here, because customers do not always come back to the shop. */
async function message(q, r) {
  const body = await read(q); let event;
  try { event = stripe.webhooks.constructEvent(body, q.headers['stripe-signature'], set.webhookSecret); }
  catch (e) { console.error('message refused:', e.message.split('\n')[0]); return json(r, 400, {error: 'not from Stripe'}); }
  const s = event.data.object, id = s.client_reference_id;
  // Bank payments can take days. Stripe then sends the second kind of message when the money is there.
  if (['checkout.session.completed', 'checkout.session.async_payment_succeeded'].includes(event.type) && s.payment_status === 'paid') {
    const c = await db.connect();
    try {
      await c.query('begin');
      // Only a waiting order can become paid. So a message that comes twice delivers once.
      const {rowCount} = await c.query("update orders set state = 'paid', payment = $2 where id = $1 and state = 'waiting'", [id, s.payment_intent]);
      if (rowCount) await c.query('insert into deliveries (order_id) values ($1)', [id]);
      await c.query('commit');
    } catch (e) { await c.query('rollback'); throw e; } finally { c.release(); }
  }
  if (event.type === 'checkout.session.expired') await db.query("update orders set state = 'expired' where id = $1 and state = 'waiting'", [id]);
  json(r, 200, {received: true});
}

async function refund(id, r) {
  const {rows: [order]} = await db.query("select * from orders where id = $1 and state in ('paid', 'refund pending')", [id]);
  if (!order) return json(r, 409, {error: 'no paid order with this number'});
  const back = await stripe.refunds.create({payment_intent: order.payment}, {idempotencyKey: `refund-${id}`});
  const state = back.status === 'succeeded' ? 'refunded' : 'refund pending';
  await db.query('update orders set state = $2 where id = $1', [id, state]); json(r, 200, {state});
}

const server = http.createServer(async (q, r) => {
  const url = new URL(q.url, 'http://shop'), at = `${q.method} ${url.pathname}`;
  try {
    if (at === 'GET /') return html(r, 200, page('Fern &amp; Kettle', `<p>${PRODUCT}, $${PRICE}</p><form method="post" action="/buy"><button>Buy now</button></form>`));
    if (at === 'GET /health') { await db.query('select 1'); return json(r, 200, {ok: true}); }
    if (at === 'POST /buy') return await buy(q, r);
    if (at === 'POST /stripe') return await message(q, r);
    if (at === 'GET /thanks') return html(r, 200, page('Thank you', '<p>We are packing your order. A receipt is on its way.</p>'));
    const m = url.pathname.match(/^\/admin\/orders\/([\w-]+)(\/refund)?$/);
    if (m && isAdmin(q)) {
      if (m[2] && q.method === 'POST') return await refund(m[1], r);
      const {rows: [o]} = await db.query('select state, (select count(*)::int from deliveries where order_id = id) as delivered from orders where id = $1', [m[1]]); return o ? json(r, 200, o) : json(r, 404, {});
    }
    html(r, 404, page('Not found', ''));
  } catch (e) { console.error(at, e.message); if (!r.headersSent) html(r, 500, page('Something went wrong', '<p>You have not been charged by this page. Please try again.</p>')); else r.end(); }
});
server.listen(set.port, () => console.log(`Fern & Kettle is open on port ${set.port}`));
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { server.close(() => db.end().then(() => process.exit(0))); server.closeIdleConnections(); });
