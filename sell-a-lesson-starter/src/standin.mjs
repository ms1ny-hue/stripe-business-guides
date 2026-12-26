// Stand-ins for Stripe and Mux, written from their documents. They are not Stripe and not Mux.
// Real parts: Stripe's own library checks the signed messages, and Mux's own library signs the passes.
import {createServer} from 'node:http'; import {createPublicKey, generateKeyPairSync, randomBytes, verify} from 'node:crypto'; import Stripe from 'stripe'; import Mux from '@mux/ts';
import {page, usd} from './pages.mjs';

export const SECRET = 'whsec_only_for_the_demo';
/** Plays Stripe: checkout sessions, payments, refunds and disputes, in memory. */
export function playStripe({site, desk = 'http://localhost:4401'}) {
  const real = new Stripe('sk_test_not_a_key'), sales = new Map(), disputes = [], id = p => `${p}_test_${randomBytes(9).toString('hex')}`;
  const send = async (type, object) => { const payload = JSON.stringify({id: id('evt'), object: 'event', type, data: {object}}); return fetch(`${site}/stripe`, {method: 'POST', body: payload, headers: {'stripe-signature': real.webhooks.generateTestHeaderString({payload, secret: SECRET})}}).then(r => r.status); };
  const view = (s, expand = []) => { const {charge, ...rest} = s, deep = expand.includes('payment_intent.latest_charge'); return structuredClone({...rest, payment_intent: s.payment_intent && (deep ? {id: s.payment_intent, latest_charge: charge} : s.payment_intent)}); };
  const stripe = /** @type {any} */ ({
    webhooks: real.webhooks,
    checkout: {sessions: {
      create: async p => { const s = {id: id('cs'), object: 'checkout.session', status: 'open', payment_status: 'unpaid', amount_total: p.line_items[0].price_data.unit_amount, name: p.line_items[0].price_data.product_data.name, metadata: {...p.metadata}, customer_details: null, payment_intent: null, charge: null, created: Math.floor(Date.now() / 1000), success_url: p.success_url, cancel_url: p.cancel_url}; s.url = `${desk}/pay?sale=${s.id}`; sales.set(s.id, s); return view(s); },
      retrieve: async (n, /** @type {any} */ {expand} = {}) => { if (!sales.has(n)) throw Object.assign(new Error('No such checkout.session'), {status: 404}); return view(sales.get(n), expand); },
      list: (/** @type {any} */ {payment_intent, status} = {}) => { const data = [...sales.values()].filter(s => (!payment_intent || s.payment_intent === payment_intent) && (!status || s.status === status)).map(s => view(s)); return Object.assign(Promise.resolve({data}), {async *[Symbol.asyncIterator]() { yield* data; }}); },
    }},
    disputes: {list: async ({payment_intent}) => ({data: disputes.filter(d => d.payment_intent === payment_intent).map(d => ({...d}))})},
  });
  // What a buyer, a bank or you can do. Each one changes the state first, then sends the message, like the real one.
  const acts = {
    pay(n, email, {slow = false} = {}) { const s = sales.get(n); if (s.status !== 'open') return null; Object.assign(s, {status: 'complete', customer_details: {email}, payment_intent: id('pi'), payment_status: slow ? 'unpaid' : 'paid', charge: {id: id('ch'), amount: s.amount_total, amount_refunded: 0, disputed: false}}); s.charge.payment_intent = s.payment_intent; return ['checkout.session.completed', view(s)]; },
    arrive(n) { const s = sales.get(n); s.payment_status = 'paid'; return ['checkout.session.async_payment_succeeded', view(s)]; },
    refund(n, cents) { const {charge: c} = sales.get(n); c.amount_refunded = Math.min(c.amount, c.amount_refunded + (cents ?? c.amount)); return ['charge.refunded', {...c}]; },
    dispute(n) { const {charge: c} = sales.get(n); c.disputed = true; const d = {id: id('dp'), payment_intent: c.payment_intent, status: 'needs_response'}; disputes.push(d); return ['charge.dispute.created', {...d}]; },
    settle(n, status) { const d = disputes.findLast(x => x.payment_intent === sales.get(n).payment_intent); d.status = status; return ['charge.dispute.closed', {...d}]; },
  };
  return {stripe, acts, send, sales};
}
/** Plays Mux: a real key pair, and a player that checks the pass before it shows anything. */
export function playMux() {
  const {privateKey, publicKey} = generateKeyPairSync('rsa', {modulusLength: 2048}), keyId = 'demo-key';
  const mux = new Mux({tokenId: null, tokenSecret: null, jwtSigningKey: keyId, jwtPrivateKey: Buffer.from(String(privateKey.export({type: 'pkcs1', format: 'pem'}))).toString('base64')});
  return {mux, check: (token, playbackId, kind = 'v', now = Date.now()) => checkPass(token, publicKey, {keyId, playbackId, kind, now})};
}
/** The checks that Mux describes: our key, this video, this kind of pass, and still in time. */
export function checkPass(token, publicKey, {keyId, playbackId, kind, now}) {
  const [h, p, s] = String(token ?? '').split('.'); if (!s) return {ok: false, why: 'no pass'};
  let head, claims; try { head = JSON.parse(String(Buffer.from(h, 'base64url'))); claims = JSON.parse(String(Buffer.from(p, 'base64url'))); } catch { return {ok: false, why: 'not a pass'}; }
  if (head.alg !== 'RS256' || claims.kid !== keyId || !verify('sha256', Buffer.from(`${h}.${p}`), createPublicKey(publicKey.export({type: 'spki', format: 'pem'})), Buffer.from(s, 'base64url'))) return {ok: false, why: 'signed by somebody else'};
  if (claims.sub !== playbackId) return {ok: false, why: 'for another video'}; if (claims.aud !== kind) return {ok: false, why: 'for something else'}; if (!(claims.exp * 1000 > now)) return {ok: false, why: 'out of time'};
  return {ok: true, claims};
}
/** The window where the buyer pays with play money, where you look at your sales, and where the stand-in player lives. */
export function playDesk({stripe, acts, send, sales, check}) {
  const act = async e => e && send(...e), row = s => `<article><h2>${s.name}, ${usd(s.amount_total)}</h2><p>${s.customer_details.email}. Payment: ${s.payment_status}. Refunded: ${usd(s.charge.amount_refunded)}.${s.charge.disputed ? ' Disputed.' : ''}</p>${[['arrive', 'The bank money arrives'], ['refund', 'Refund all of it'], ['dispute', 'The buyer disputes it'], ['won', 'You win the dispute'], ['lost', 'You lose the dispute']].filter(([a]) => a === 'arrive' ? s.payment_status === 'unpaid' : a === 'won' || a === 'lost' ? s.charge.disputed : s.payment_status === 'paid' && !(a === 'dispute' && s.charge.disputed)).map(([a, l]) => `<form method="post" action="/act" style="display:inline"><input type="hidden" name="sale" value="${s.id}"><button name="act" value="${a}">${l}</button></form> `).join('')}</article>`;
  return createServer(async (q, r) => {
    const url = new URL(q.url, 'http://localhost:4401'), say = (b, c = 200, h = {}) => r.writeHead(c, {'content-type': 'text/html; charset=utf-8', ...h}).end(b), s = sales.get(url.searchParams.get('sale'));
    const form = async () => { let t = ''; for await (const p of q) t += p; return Object.fromEntries(new URLSearchParams(t)); };
    if (url.pathname === '/pay' && q.method === 'GET' && s) return say(page('Play money', `<h1>Play money: ${usd(s.amount_total)}</h1><p>This stands in for Stripe’s payment page. No card, no real money.</p><form method="post"><label>Your email<input name="email" type="email" value="buyer@example.com" required></label><button name="how" value="now">Pay ${usd(s.amount_total)}</button> <button name="how" value="slow">Pay by bank. It takes days</button> <button name="how" value="lost">Pay, then lose the internet</button></form>`));
    if (url.pathname === '/pay' && q.method === 'POST' && s) { const f = await form(); await act(acts.pay(s.id, f.email, {slow: f.how === 'slow'})); return f.how === 'lost' ? say(page('Offline', '<h1>Your internet is gone</h1><p>You paid, and you never saw the next page. Look at the window where the demo runs: the mail went out anyway.</p>')) : say('', 303, {location: s.success_url.replace('{CHECKOUT_SESSION_ID}', s.id)}); }
    if (url.pathname === '/act' && q.method === 'POST') { const f = await form(); if (!sales.has(f.sale)) return say('', 404); await act(f.act === 'won' || f.act === 'lost' ? acts.settle(f.sale, f.act) : acts[f.act]?.(f.sale)); return say('', 303, {location: '/'}); }
    if (url.pathname.startsWith('/player/')) {
      const v = check(url.searchParams.get('playback-token'), decodeURIComponent(url.pathname.slice(8)));
      if (!v.ok) return say(`<body style="margin:0;display:grid;place-items:center;height:100vh;color:#ff9ac6;font:600 20px system-ui">The player says no: ${v.why}</body>`, 403);
      const end = Number(v.claims.asset_end_time ?? 0); return say(`<!doctype html><title>Stand-in player</title><style>body{margin:0;height:100vh;display:grid;place-items:center;font:600 22px system-ui;color:#fff;background:linear-gradient(120deg,#5b3df5,#0fb5c8,#ff7ab8);background-size:300% 300%;animation:m 9s infinite alternate}@keyframes m{to{background-position:100% 100%}}</style><p id="t"></p><script>let n=0;const end=${end};const f=()=>{t.textContent=end&&n>=end?'The free part ends here':'Playing, second '+n+++(end?' of '+end+' free ones':'');};f();setInterval(f,1000)</script>`);
    }
    if (url.pathname === '/') { const paid = [...sales.values()].filter(x => x.charge); return say(page('Your sales', `<h1>Your sales</h1><p>This stands in for your Stripe Dashboard. Press something, then load the lesson again.</p>${paid.map(row).join('') || '<p>No sales yet.</p>'}`)); }
    return say('Nothing here', 404);
  });
}
