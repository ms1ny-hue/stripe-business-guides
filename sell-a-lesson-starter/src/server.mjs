// The site: a page with your lessons, a Buy button, a room for buyers, and the door for Stripe's messages.
// Sandbox only: it refuses live keys.
import {createServer} from 'node:http'; import {readFile} from 'node:fs/promises'; import Stripe from 'stripe'; import Mux from '@mux/ts';
import {hash, openBook, tidy} from './book.mjs'; import {openShop} from './shop.mjs'; import {openPasses} from './passes.mjs'; import * as pages from './pages.mjs';

/** @param {{stripe: Stripe, webhookSecret: string, mux: Mux, book: ReturnType<typeof openBook>, lessons: any[], site: string, player?: string, checkoutHost?: string, mail: (to: string, subject: string, text: string) => Promise<unknown>}} parts */
export function makeSite({stripe, webhookSecret, mux, book, lessons, site, player = 'https://player.mux.com', checkoutHost = 'https://checkout.stripe.com', mail}) {
  const shop = openShop({stripe, book, lessons, site, welcome: (email, l) => mail(email, `Your lesson: ${l.title}`, `Thank you. Watch it here, on any device: ${site}/sign-in\nUse this email address.`)});
  const passes = openPasses(mux, player), secure = site.startsWith('https:') ? '; Secure' : '';
  const cookies = q => Object.fromEntries(String(q.headers.cookie ?? '').split(/; */).map(c => c.split('=')).filter(c => c.length === 2));
  const cookie = key => ({'set-cookie': `me=${key}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${90 * 86_400}${secure}`});
  const html = (body, status = 200, more = {}) => [status, body, more], go = (to, more = {}) => [303, '', {location: to, ...more}];
  const body = async q => { const parts = []; let size = 0; for await (const p of q) { if ((size += p.length) > 1e6) throw Object.assign(new Error('Too large'), {status: 413}); parts.push(p); } return Buffer.concat(parts); };
  const form = async q => Object.fromEntries(new URLSearchParams(String(await body(q)))), lately = new Map();
  const routes = {
    'GET /': async () => html(pages.home(await Promise.all(lessons.map(async l => ({...l, src: await passes.taste(l)}))))),
    'POST /buy': async q => {
      const l = shop.lesson((await form(q)).lesson); if (!l) return html(pages.note('We do not have that lesson', 'Choose one from the list.'), 404);
      const mine = cookies(q).me, me = book.goodKey('browser', mine) ? mine : book.newKey('browser', 90);
      return go((await shop.checkout(l, me)).url, cookie(me));
    },
    // [guide:thanks]
    'GET /thanks': async (q, url) => {
      const id = url.searchParams.get('sale') ?? '', sale = /^cs_\w+$/.test(id) && await shop.sync(id), me = cookies(q).me;
      if (!sale) return html(pages.note('We cannot find that payment', 'If you paid, look for our email, or sign in with the address that you used.'), 404);
      if (sale.why === 'not paid yet') return html(pages.note('Your payment is on its way', 'Some banks need a few days. We write to you when it has arrived.'));
      if (!me || hash(me) !== sale.browser) return go('/sign-in'); // somebody else's browser. They can use the email link
      book.grant(me, 'sale', id); return go(`/watch/${sale.lesson}`);
    },
    // [/guide:thanks]
    // [guide:watch]
    'GET /watch': async (q, url) => {
      const l = shop.lesson(url.pathname.split('/')[2]); if (!l) return html(pages.note('We do not have that lesson', 'Choose one from the list.'), 404);
      if (!book.mayWatch(cookies(q).me, l.id)) return html(pages.note('This one is for buyers', `Did you buy “${l.title}”? Sign in with the email that you paid with.`, '<p><a class="b" href="/sign-in">Sign in</a></p>'), 403);
      return html(pages.watch(l, await passes.full(l))); // a new pass for each visit
    },
    // [/guide:watch]
    'GET /sign-in': async () => html(pages.signIn),
    'POST /sign-in': async q => {
      const email = tidy((await form(q)).email), t = Date.now(); for (const [e, at] of lately) if (t - at > 60_000) lately.delete(e);
      if (book.hasBought(email) && !lately.has(email)) { lately.set(email, t); const key = book.newKey('link', 30 / 1440); book.grant(key, 'email', email); await mail(email, 'Your link', `Open your lessons: ${site}/open?key=${key}\nIt works once, for 30 minutes.`); }
      return html(pages.note('Look in your mail', 'If this address bought a lesson, a link is on its way.')); // the same words for everybody, so nobody can test who your customers are
    },
    'GET /open': async (q, url) => html(pages.openLink(url.searchParams.get('key'))), // mail programs open links to check them. Only the press uses it up
    'POST /open': async q => {
      const grants = book.useKey('link', (await form(q)).key); if (!grants) return html(pages.note('This link is used up', 'Ask for a new one.', '<p><a class="b" href="/sign-in">New link</a></p>'), 410);
      const me = book.newKey('browser', 90); for (const g of grants) book.grant(me, g.kind, g.value);
      const first = lessons.find(l => book.mayWatch(me, l.id)); return go(first ? `/watch/${first.id}` : '/', cookie(me));
    },
    // [guide:door]
    'POST /stripe': async q => {
      let event; try { event = stripe.webhooks.constructEvent(await body(q), String(q.headers['stripe-signature'] ?? ''), webhookSecret); } catch { return [400, 'Not signed by Stripe', {}]; }
      await shop.onEvent(event); return [200, 'ok', {}]; // if this throws, we answer 500, and Stripe sends it again
    },
    // [/guide:door]
  };
  const server = createServer(async (q, r) => {
    let status = 404, out = pages.note('Nothing here', 'This page does not exist.'), more = {};
    try {
      const url = new URL(q.url ?? '/', site), path = url.pathname.startsWith('/watch/') ? '/watch' : url.pathname, key = `${q.method} ${path}`, route = Object.hasOwn(routes, key) && routes[key];
      const foreign = q.method === 'POST' && path !== '/stripe' && q.headers.origin !== new URL(site).origin; // a form on another site
      if (foreign) [status, out] = [403, pages.note('Start here', 'Please use the form on this site.')]; else if (route) [status, out, more] = await route(q, url);
    } catch (e) { console.error(e.message); status = e.status ?? 500; if (status < 400 || status > 599) status = 500; out = pages.note('Something went wrong', 'It is in the log. Please try again in a minute.'); }
    r.writeHead(status, {'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', 'referrer-policy': 'strict-origin-when-cross-origin',
      'content-security-policy': `default-src 'none'; style-src 'unsafe-inline'; frame-src ${new URL(player).origin}; form-action 'self' ${checkoutHost}; frame-ancestors 'none'; base-uri 'none'`, ...more}).end(out);
  });
  return {server, shop};
}

if (import.meta.main ?? process.argv[1]?.endsWith('server.mjs')) {
  const {STRIPE_SECRET_KEY: key = '', STRIPE_WEBHOOK_SECRET: webhookSecret = '', MUX_SIGNING_KEY: jwtSigningKey = '', MUX_PRIVATE_KEY: jwtPrivateKey = '', SITE: site = 'http://localhost:4400', BOOK = 'book.db'} = process.env;
  if (!/^(sk|rk)_test_/.test(key)) throw new Error('Set STRIPE_SECRET_KEY to a sandbox key (sk_test_...). Live keys are refused.');
  if (!webhookSecret || !jwtSigningKey || !jwtPrivateKey) throw new Error('Set STRIPE_WEBHOOK_SECRET, MUX_SIGNING_KEY and MUX_PRIVATE_KEY. See .env.example.');
  const lessons = JSON.parse(await readFile(new URL('../lessons.json', import.meta.url), 'utf8'));
  // Replace this with your mail service. Until then, links show up in this window.
  const mail = async (to, subject, text) => console.log(`\nMail to ${to}\n${subject}\n${text}\n`);
  const {server, shop} = makeSite({stripe: new Stripe(key), webhookSecret, mux: new Mux({tokenId: null, tokenSecret: null, jwtSigningKey, jwtPrivateKey}), book: openBook(BOOK), lessons, site, mail});
  const again = () => shop.catchUp().catch(e => console.error(`Catching up failed: ${e.message}`)); await again(); setInterval(again, 6 * 3_600_000).unref();
  server.listen(4400, '127.0.0.1', () => console.log('Open http://localhost:4400'));
}
