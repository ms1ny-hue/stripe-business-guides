// The shop: opens Stripe's payment page, and keeps our book the same as what Stripe says.
import {access} from './rules.mjs'; import {hash} from './book.mjs';

/** @param {{stripe: import('stripe').default, book: ReturnType<typeof import('./book.mjs').openBook>, lessons: any[], site: string, welcome?: (email: string, lesson: any) => Promise<unknown>}} parts */
export function openShop({stripe, book, lessons, site, welcome}) {
  const lesson = id => lessons.find(l => l.id === id);
  // [guide:checkout]
  /** Opens Stripe's own payment page. We never see a card number. */
  const checkout = (l, browserKey) => stripe.checkout.sessions.create({
    mode: 'payment',
    line_items: [{quantity: 1, price_data: {currency: 'usd', unit_amount: l.price, product_data: {name: l.title}}}],
    metadata: {lesson: l.id, browser: hash(browserKey)}, // later, only this browser may collect the sale
    success_url: `${site}/thanks?sale={CHECKOUT_SESSION_ID}`, cancel_url: `${site}/`,
  });
  // [/guide:checkout]

  // [guide:sync]
  /** Asks Stripe how this sale stands, and writes the answer down. Safe to run ten times, in any order. */
  async function look(id) {
    const sale = await stripe.checkout.sessions.retrieve(id, {expand: ['payment_intent.latest_charge']});
    if (!lesson(sale.metadata?.lesson)) return null; // somebody bought something else from you
    const payment = /** @type {any} */ (sale.payment_intent), charge = payment?.latest_charge;
    const disputes = charge?.disputed ? (await stripe.disputes.list({payment_intent: payment.id})).data : [];
    const state = access({paid: sale.payment_status !== 'unpaid', amount: charge?.amount ?? sale.amount_total, refunded: charge?.amount_refunded ?? 0, disputes: disputes.map(d => d.status)});
    book.saveSale({id, email: sale.customer_details?.email, lesson: sale.metadata.lesson, amount: sale.amount_total, ...state});
    if (welcome && sale.customer_details?.email && book.tellOnce(id)) await welcome(sale.customer_details.email, lesson(sale.metadata.lesson)).catch(e => { book.untell(id); throw e; }); // Stripe asks again, so we try again
    return {...state, lesson: sale.metadata.lesson, browser: sale.metadata.browser};
  }
  // [/guide:sync]
  // One look at a time for each sale. Otherwise an old answer could land on top of a newer one.
  const line = new Map();
  const sync = id => { const next = (line.get(id) ?? Promise.resolve()).catch(() => {}).then(() => look(id)); line.set(id, next); const done = () => { if (line.get(id) === next) line.delete(id); }; next.then(done, done); return next; };

  // [guide:events]
  async function onEvent(event) {
    const it = event.data.object;
    switch (event.type) {
      case 'checkout.session.completed': case 'checkout.session.async_payment_succeeded': case 'checkout.session.async_payment_failed':
        return sync(it.id);
      case 'charge.refunded': case 'refund.failed': case 'charge.dispute.created': case 'charge.dispute.updated': case 'charge.dispute.closed': {
        if (!it.payment_intent) return null;
        const [sale] = (await stripe.checkout.sessions.list({payment_intent: it.payment_intent, limit: 1})).data;
        return sale ? sync(sale.id) : null;
      }
      default: return null;
    }
  }
  // [/guide:events]

  /** After a crash or a holiday: look again at every finished sale of the last days. */
  async function catchUp(days = 4) { let n = 0; for await (const s of stripe.checkout.sessions.list({status: 'complete', created: {gte: Math.floor(Date.now() / 1000) - days * 86_400}, limit: 100})) if (await sync(s.id)) n++; return n; }
  return {lesson, checkout, sync, onEvent, catchUp};
}
