// A small stand-in for Stripe, so that everything runs without an account. It keeps balances, follows the rules that Stripe's docs
// describe for refunds, disputes and transfers, and says no when they do. It is not Stripe: no cards, no timing, no taxes, US prices.
import {PRICES, cardFee} from './money.mjs';

export class No extends Error { constructor(message, code) { super(message); this.type = 'StripeInvalidRequestError'; this.code = code; } }
class Silence extends Error { type = 'StripeConnectionError'; }

export function standIn() {
  const money = {you: 0, stripe: 0, customer: 0}, bank = {}, things = new Map(), keys = new Map(), log = []; let n = 0, silent = false;
  const id = p => `${p}_${++n}`, keep = t => (things.set(t.id, t), t), move = (from, to, cents, why) => { money[from] -= cents; money[to] = (money[to] ?? 0) + cents; log.push({from, to, cents, why}); };
  const need = (who, cents) => { if ((money[who] ?? 0) < cents) throw new No(`Insufficient funds in ${who}: has ${money[who] ?? 0}, needs ${cents}`, 'balance_insufficient'); };
  const event = (type, object) => ({id: id('evt'), type, data: {object: structuredClone(object)}});
  /** The same key gives the same answer, and does the work once. */
  const once = work => async (...args) => {
    const key = args.at(-1)?.idempotencyKey, body = JSON.stringify(args); if (key && keys.has(key)) { const old = keys.get(key); if (old.body !== body) throw new No('This key was used with other values', 'idempotency_error'); if (old.error) throw old.error; return structuredClone(old.answer); }
    let answer, error; try { answer = work(...args); } catch (e) { error = e; } if (key) keys.set(key, {body, answer, error}); if (error) throw error;
    if (silent) { silent = false; throw new Silence('The line went dead'); } return structuredClone(answer);
  };
  const reverse = (t, cents, feeBack = false) => {
    if (cents > t.amount - t.amount_reversed) throw new No('More than what is left of this transfer'); need(t.destination, cents); move(t.destination, 'you', cents, 'taken back'); t.amount_reversed += cents;
    if (feeBack && t.fee) move('you', t.destination, Math.round(t.fee * cents / t.amount), 'cut returned');
  };
  const chargeOf = pi => things.get(things.get(pi).latest_charge);
  const stripe = {
    v2: {core: {accounts: {
      create: once(p => { const a = keep({id: id('acct'), object: 'v2.core.account', configuration: {recipient: {capabilities: {stripe_balance: {stripe_transfers: {status: 'active'}}}}}, metadata: p.metadata}); money[a.id] = 0; bank[a.id] = 0; return a; }),
      retrieve: once(a => things.get(a)),
    }}},
    checkout: {sessions: {create: once((p, o = {}) => keep({id: id('cs_test'), object: 'checkout.session', payment_status: 'unpaid', client_reference_id: p.client_reference_id, amount_total: p.line_items[0].price_data.unit_amount, payment_intent: null, wants: p.payment_intent_data, on: o.stripeAccount ?? 'you'}))}},
    paymentIntents: {retrieve: once(p => things.get(p))},
    transfers: {
      create: once(p => { const c = things.get(p.source_transaction); if (!c) need('you', p.amount); if (things.get(p.destination)?.closed) throw new No('This account cannot receive transfers', 'insufficient_capabilities_for_transfer');
        const t = keep({id: id('tr'), amount: p.amount, amount_reversed: 0, destination: p.destination, metadata: p.metadata, transfer_group: c?.transfer_group}); move('you', p.destination, p.amount, 'share'); return t; }),
      createReversal: once((t, p) => { reverse(things.get(t), p.amount, p.refund_application_fee); return {id: id('trr'), amount: p.amount}; }),
      list: once(p => ({data: [...things.values()].filter(t => t.id.startsWith('tr_') && t.destination === p.destination && t.transfer_group === p.transfer_group)})),
    },
    refunds: {create: once((p, o = {}) => {
      const c = chargeOf(p.payment_intent), cents = p.amount ?? c.amount - c.amount_refunded, home = o.stripeAccount ?? 'you'; if (cents > c.amount - c.amount_refunded) throw new No('More than what is left of this payment');
      if (p.reverse_transfer) reverse(things.get(c.transfer), Math.round(c.amount * cents / c.amount), p.refund_application_fee);
      if (home !== 'you') need(home, cents); move(home, 'customer', cents, 'refund'); if (home !== 'you' && p.refund_application_fee) move('you', home, Math.round(c.fee * cents / c.amount), 'cut returned');
      c.amount_refunded += cents; return {id: id('re'), amount: cents};
    })},
  };
  return {stripe, money, bank, log, things,
    /** The customer pays. Bank payments are confirmed later, with bankSays(). */
    pays(session, {byBank = false} = {}) {
      const s = things.get(session.id), w = s.wants ?? {}, pi = keep({id: id('pi'), metadata: w.metadata ?? {}, latest_charge: null}), c = keep({id: id('ch'), payment_intent: pi.id, amount: s.amount_total, amount_refunded: 0, fee: w.application_fee_amount ?? 0, transfer_group: w.transfer_group, home: s.on});
      pi.latest_charge = c.id; s.payment_intent = pi.id; if (byBank) return event('checkout.session.completed', s);
      s.payment_status = 'paid'; move('customer', s.on, c.amount, 'sale'); move(s.on, 'stripe', cardFee(c.amount), 'card fee');
      if (w.transfer_data) { const t = keep({id: id('tr'), amount: c.amount, amount_reversed: 0, destination: w.transfer_data.destination, fee: c.fee, metadata: {}}); c.transfer = t.id; move('you', t.destination, t.amount, 'share'); move(t.destination, 'you', c.fee, 'cut'); }
      else if (s.on !== 'you') move(s.on, 'you', c.fee, 'cut');
      return event('checkout.session.completed', s);
    },
    bankSays(session, yes) { const s = things.get(session.id), c = chargeOf(s.payment_intent); if (!yes) { move('you', 'stripe', PRICES.failedBank, 'failed bank payment'); return event('checkout.session.async_payment_failed', s); } s.payment_status = 'paid'; move('customer', 'you', c.amount, 'sale'); return event('checkout.session.async_payment_succeeded', s); },
    refunded: session => event('charge.refunded', chargeOf(things.get(session.id).payment_intent)),
    disputes(session) { const c = chargeOf(things.get(session.id).payment_intent), d = keep({id: id('dp'), payment_intent: c.payment_intent, amount: c.amount - c.amount_refunded, status: 'needs_response', home: c.home}); move(c.home, 'customer', d.amount, 'dispute'); move(c.home, 'stripe', PRICES.dispute, 'dispute fee'); return event('charge.dispute.created', d); },
    answers(e, won) { const d = things.get(e.data.object.id); move(d.home, 'stripe', PRICES.answer, 'answer fee'); d.status = won ? 'won' : 'lost'; if (won) { move('customer', d.home, d.amount, 'dispute won'); move('stripe', d.home, PRICES.answer, 'answer fee back'); } return event('charge.dispute.closed', d); },
    cashesOut(account) { bank[account] += money[account]; money[account] = 0; },
    goSilent(on = true) { silent = on; }, forgetsKeys() { keys.clear(); }, close(account) { things.get(account).closed = true; },
  };
}
