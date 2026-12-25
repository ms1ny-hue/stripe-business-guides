// A small stand-in for Stripe. It remembers what it was asked, shows a payment page, signs its messages the way Stripe documents, and tries again.
// It is not Stripe: it knows five requests and three pretend cards. No money, no internet.
import http from 'node:http'; import {createHmac, randomBytes} from 'node:crypto';
export const sign = (body, secret, t = Math.floor(Date.now() / 1000)) => `t=${t},v1=${createHmac('sha256', secret).update(`${t}.${body}`).digest('hex')}`;
const CARDS = {'4242424242424242': null, '4000000000000002': 'card_declined', '4000000000009995': 'insufficient_funds'};
export function standIn({key, secret, sendTo, pageAt, tries = 3, pause = 150}) {
  const sessions = new Map(), payments = new Map(), events = new Map(), labels = new Map(), deliveries = [], id = p => `${p}_test_${randomBytes(8).toString('hex')}`;
  async function send(event) {
    for (let i = 1; i <= tries; i++) {
      const body = JSON.stringify(event); let status = 0;
      try { status = (await fetch(sendTo, {method: 'POST', body, headers: {'content-type': 'application/json', 'stripe-signature': sign(body, secret)}, signal: AbortSignal.timeout(3000)})).status; } catch { status = 0; }
      deliveries.push({event: event.id, type: event.type, session: event.data.object.id, status}); if (status >= 200 && status < 300) return true; await new Promise(d => setTimeout(d, pause * i));
    } return false;
  }
  const tell = (type, object) => { const e = {id: id('evt'), object: 'event', api_version: 'stand-in', created: Math.floor(Date.now() / 1000), type, data: {object: structuredClone(object)}}; events.set(e.id, e); return send(e); };
  const fail = (code, message, extra) => Object.assign(new Error(message), {code, body: {error: {type: 'invalid_request_error', message, ...extra}}});
  const API = {
    'POST /v1/checkout/sessions'(f) {
      const cents = Number(f.get('line_items[0][price_data][unit_amount]')), n = Number(f.get('line_items[0][quantity]'));
      if (f.get('mode') !== 'payment' || !f.get('success_url')) throw fail(400, 'Missing required param.');
      if (!Number.isInteger(cents) || cents < 0 || !(n >= 1)) throw fail(400, 'Invalid integer: line_items[0][price_data][unit_amount]', {param: 'line_items[0][price_data][unit_amount]'});
      if (cents * n < 50) throw fail(400, 'The total must be at least $0.50 usd.', {code: 'amount_too_small'});
      const s = {id: id('cs'), object: 'checkout.session', mode: 'payment', status: 'open', payment_status: 'unpaid', payment_intent: null, currency: f.get('line_items[0][price_data][currency]'), amount_total: cents * n, client_reference_id: f.get('client_reference_id'), success_url: f.get('success_url'), cancel_url: f.get('cancel_url')};
      s.url = `${pageAt}/pay/${s.id}`; sessions.set(s.id, s); return s;
    },
    'POST /v1/refunds'(f) {
      const p = payments.get(f.get('payment_intent')); if (!p) throw fail(404, `No such payment_intent: '${f.get('payment_intent')}'`, {code: 'resource_missing', param: 'payment_intent'});
      const cents = Number(f.get('amount') ?? p.amount - p.refunded); if (!(cents > 0) || cents > p.amount - p.refunded) throw fail(400, 'Refund amount is greater than the unrefunded amount.', {code: 'charge_already_refunded'});
      p.refunded += cents; return {id: id('re'), object: 'refund', amount: cents, payment_intent: p.id, status: 'succeeded'};
    },
  };
  const server = http.createServer(async (q, r) => {
    const url = new URL(q.url, 'http://x'), at = `${q.method} ${url.pathname}`, answer = (code, body) => { r.writeHead(code, {'content-type': 'application/json', 'request-id': id('req')}); r.end(JSON.stringify(body)); };
    let body = ''; for await (const c of q) body += c; const form = new URLSearchParams(body);
    try {
      if (at === 'GET /health') return answer(200, {ok: true});
      if (url.pathname.startsWith('/v1/')) {
        if (q.headers.authorization !== `Bearer ${key}`) return answer(401, {error: {type: 'invalid_request_error', message: 'Invalid API Key provided.'}});
        const get = url.pathname.match(/^\/v1\/checkout\/sessions\/(\w+)$/); if (get && q.method === 'GET') { const s = sessions.get(get[1]); if (!s) throw fail(404, 'No such checkout.session'); return answer(200, s); }
        if (!API[at]) throw fail(404, `Unrecognized request URL (${at})`);
        // The same label with the same request gives the same answer again. With another request it is an error.
        const label = q.headers['idempotency-key'], old = label && labels.get(label); if (old) { if (old.body !== at + body) throw fail(400, 'Keys for idempotent requests can only be used with the same parameters.', {type: 'idempotency_error'}); return answer(200, old.result); }
        const result = structuredClone(API[at](form)); if (label) labels.set(label, {body: at + body, result}); return answer(200, result);
      }
      const pay = url.pathname.match(/^\/pay\/(\w+)$/), s = pay && sessions.get(pay[1]);
      if (s) {
        const dollars = `$${(s.amount_total / 100).toFixed(2)}`, show = (code, note) => { r.writeHead(code, {'content-type': 'text/html; charset=utf-8'}); r.end(`<!doctype html><title>Pretend payment page</title><h1>Pay ${dollars}</h1><p>${note}</p>${s.status === 'open' ? `<form method="post"><label>Pretend card <input name="card" value="4242424242424242"></label> <button>Pay ${dollars}</button></form>` : ''}`); };
        if (q.method === 'GET') return show(200, s.status === 'open' ? 'This is a stand-in, not Stripe. No money moves.' : 'This page has ended.');
        if (s.status !== 'open') return show(409, 'This page has ended.');
        const card = (form.get('card') ?? '').replace(/\D/g, ''); if (!(card in CARDS)) return show(402, 'Use one of the pretend cards.'); if (CARDS[card]) return show(402, `Your card was declined (${CARDS[card]}).`);
        const p = {id: id('pi'), amount: s.amount_total, refunded: 0}; payments.set(p.id, p); Object.assign(s, {status: 'complete', payment_status: 'paid', payment_intent: p.id});
        await tell('checkout.session.completed', s); r.writeHead(303, {location: s.success_url}); return r.end();
      }
      // Handles for the rehearsal. Stripe has no such addresses.
      const t = url.pathname.match(/^\/_\/(session|resend|expire|refunded)\/(\w+)$/);
      if (t?.[1] === 'session') { const x = sessions.get(t[2]); return x ? answer(200, x) : answer(404, {}); }
      if (t?.[1] === 'refunded') { const p = payments.get(sessions.get(t[2])?.payment_intent); return answer(200, {refunded: p?.refunded ?? 0}); }
      if (t?.[1] === 'resend') { const e = [...events.values()].find(e => e.data.object.id === t[2]); return answer(200, {delivered: e ? await send(e) : false}); }
      if (t?.[1] === 'expire') { const x = sessions.get(t[2]); if (x?.status !== 'open') return answer(409, {}); x.status = 'expired'; return answer(200, {delivered: await tell('checkout.session.expired', x)}); }
      answer(404, {});
    } catch (e) { answer(e.code ?? 500, e.body ?? {error: {message: e.message}}); }
  });
  return {server, deliveries, sessions};
}
if (process.argv[1]?.endsWith('stripe.mjs')) {
  const {STRIPE_KEY: key, STRIPE_WEBHOOK_SECRET: secret, SEND_TO: sendTo, PAGE_AT: pageAt} = process.env;
  standIn({key, secret, sendTo, pageAt}).server.listen(4010, () => console.log('Pretend Stripe is open')); process.on('SIGTERM', () => process.exit(0));
}
