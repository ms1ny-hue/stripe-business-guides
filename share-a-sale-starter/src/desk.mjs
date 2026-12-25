// The rules. Stripe tells the desk what happened, and the desk decides whose money moves.
// 1. A share goes out only when the customer's money is real, the work is done and nobody disputes the payment.
// 2. When the customer gets money back, the same part of every share comes back. It does not matter who pressed Refund, or where.
// 3. What a seller cannot give back today is written down, and comes off their next share.
import {sendShare, takeBack} from './calls.mjs'; import {partOf} from './split.mjs';

export const usd = c => `${c < 0 ? '-' : ''}$${(Math.abs(c) / 100).toFixed(2)}`;
const noAnswer = e => !e?.type || e.type === 'StripeConnectionError' || e.type === 'StripeAPIError' || e.type === 'StripeRateLimitError'; // not a no: try again later
const idOf = x => typeof x === 'string' ? x : x?.id;

/** @param {(line: string) => void} say */
export function openDesk(stripe, book, say = _ => {}) {
  const order = id => book.get('SELECT *, MIN(amount, refunded + lost) AS undone FROM orders WHERE id = ?', id);
  const shares = id => book.all('SELECT s.*, x.account FROM shares s JOIN sellers x ON x.id = s.seller WHERE order_id = ? ORDER BY seller', id);

  // [guide:release]
  /** Sends every share of an order that may go out. Safe to call as often as you like. */
  async function release(id) {
    const o = order(id); if (!o?.paid || !o.delivered || o.disputed) return;
    for (const s of shares(id)) {
      const claim = book.together(() => { // one worker wins, and an old debt comes off first
        const skipped = partOf(s.cents, order(id).undone, o.amount), {owes} = book.get('SELECT owes FROM sellers WHERE id = ?', s.seller);
        const kept = Math.min(owes, s.cents - skipped), sending = s.cents - skipped - kept;
        const won = book.run(`UPDATE shares SET state = 'sending', sending = ?, kept = ?, skipped = ? WHERE order_id = ? AND seller = ? AND state = 'waiting'`, sending, kept, skipped, id, s.seller).changes;
        if (won) book.run('UPDATE sellers SET owes = owes - ? WHERE id = ?', kept, s.seller);
        return won ? {...s, sending} : null;
      });
      if (claim) await send(o, claim);
    }
    if (order(id).undone > o.undone) await undo(id); // a refund arrived while we were sending
  }
  // [/guide:release]
  async function send(o, s) {
    const sent = transfer => book.run(`UPDATE shares SET state = 'sent', sent = sending, transfer = ?, note = NULL WHERE order_id = ? AND seller = ? AND state = 'sending'`, transfer, o.id, s.seller);
    if (!s.sending) return void sent(null);
    try { const t = await sendShare(stripe, {order: o.id, seller: s.seller, account: s.account, cents: s.sending, charge: o.charge, tries: s.tries}); sent(t.id); say(`${s.seller} gets ${usd(s.sending)} for ${o.id}`); }
    catch (e) {
      if (noAnswer(e)) throw e; // it may have gone out. catchUp() asks Stripe
      // A clear no: the share waits again, with a new key, because Stripe repeats its old answer to an old key.
      book.together(() => { book.run('UPDATE sellers SET owes = owes + (SELECT kept FROM shares WHERE order_id = ? AND seller = ?) WHERE id = ?', o.id, s.seller, s.seller); book.run(`UPDATE shares SET state = 'waiting', sending = 0, kept = 0, skipped = 0, tries = tries + 1, note = ? WHERE order_id = ? AND seller = ?`, e.message, o.id, s.seller); });
      say(`${s.seller} could not be paid for ${o.id}: ${e.message}`);
    }
  }

  // [guide:undo]
  /** Brings every share down to the part that the customer still pays for. The same message twice changes nothing. */
  async function undo(id) {
    const o = order(id);
    for (const s of shares(id).filter(s => s.state === 'sent')) {
      const settled = s.skipped + s.back + s.owed, total = partOf(s.cents, o.undone, o.amount), cents = total - settled; if (cents <= 0) continue;
      const take = Math.min(cents, s.sent - s.back); let got = 0, why = null; // never more than what went out
      if (take > 0) try { await takeBack(stripe, {transfer: s.transfer, cents: take, total}); got = take; } catch (e) { if (noAnswer(e)) throw e; why = e.message; }
      const owed = cents - got; // the seller's balance is empty: write it down
      book.together(() => {
        const first = book.run('UPDATE shares SET back = back + ?, owed = owed + ?, note = ? WHERE order_id = ? AND seller = ? AND skipped + back + owed = ?', got, owed, why, id, s.seller, settled).changes;
        if (first) book.run('UPDATE sellers SET owes = owes + ? WHERE id = ?', owed, s.seller);
      });
      say(`${s.seller}: ${usd(got)} came back for ${id}${owed ? `, and ${usd(owed)} comes off the next share` : ''}`);
    }
  }
  // [/guide:undo]

  /** Finds our order for a payment, also when its messages arrive in the wrong order. */
  async function orderOf(payment) {
    const id = idOf(payment), known = book.get('SELECT id FROM orders WHERE payment = ?', id); if (known) return known.id;
    const {metadata} = await stripe.paymentIntents.retrieve(id); if (!metadata?.order || !order(metadata.order)) return null;
    book.run('UPDATE orders SET payment = ? WHERE id = ?', id, metadata.order); return metadata.order;
  }
  async function paid(session) {
    const id = session.client_reference_id; if (!order(id)) return say(`A payment for an order that we do not know: ${id}`);
    if (session.payment_status !== 'paid') return say(`${id}: the bank has not confirmed the money. Nobody gets a share yet.`);
    const payment = idOf(session.payment_intent), {latest_charge} = await stripe.paymentIntents.retrieve(payment);
    book.run('UPDATE orders SET paid = 1, payment = ?, charge = ? WHERE id = ?', payment, idOf(latest_charge), id); await release(id);
  }

  // [guide:events]
  const rules = {
    'checkout.session.completed': paid,
    'checkout.session.async_payment_succeeded': paid, // a bank payment, confirmed days later
    'checkout.session.async_payment_failed': async session => say(`${session.client_reference_id}: the bank payment failed. Nobody was paid too early.`),
    'charge.refunded': async charge => {
      const id = await orderOf(charge.payment_intent); if (!id) return;
      book.run('UPDATE orders SET refunded = MAX(refunded, ?) WHERE id = ?', charge.amount_refunded, id); await undo(id);
    },
    'charge.dispute.created': async dispute => { const id = await orderOf(dispute.payment_intent); if (id) book.run('UPDATE orders SET disputed = 1 WHERE id = ?', id); }, // hold what has not gone out
    'charge.dispute.closed': async dispute => {
      const id = await orderOf(dispute.payment_intent); if (!id) return;
      if (dispute.status === 'lost') book.run('UPDATE orders SET lost = ? WHERE id = ?', dispute.amount, id);
      book.run('UPDATE orders SET disputed = 0 WHERE id = ?', id); await undo(id); await release(id);
    },
  };
  // [/guide:events]
  return {
    order, shares, release,
    delivered: async id => { book.run('UPDATE orders SET delivered = 1 WHERE id = ?', id); await release(id); },
    /** Only for events with a checked signature. A finished one is ignored the second time, a failed one runs again. */
    onEvent: async e => {
      const rule = rules[e.type]; if (!rule) return 'not for us'; if (book.get('SELECT done FROM events WHERE id = ?', e.id)?.done) return 'seen before';
      book.run('INSERT OR IGNORE INTO events (id, type) VALUES (?, ?)', e.id, e.type); await rule(e.data.object); book.run('UPDATE events SET done = 1 WHERE id = ?', e.id); return 'done';
    },
    /** Run it at the start and every hour. A share that says "sending" may have gone out before a crash, so ask Stripe first. */
    catchUp: async () => {
      for (const s of book.all(`SELECT s.*, x.account FROM shares s JOIN sellers x ON x.id = s.seller WHERE state = 'sending'`)) {
        const o = order(s.order_id), {data} = await stripe.transfers.list({destination: s.account, transfer_group: o.id, limit: 100}), gone = data.find(t => t.metadata.order === o.id && t.metadata.seller === s.seller);
        if (gone) book.run(`UPDATE shares SET state = 'sent', sent = ?, transfer = ? WHERE order_id = ? AND seller = ?`, gone.amount, gone.id, o.id, s.seller); else await send(o, s);
      }
      for (const {id} of book.all('SELECT id FROM orders WHERE paid = 1')) { await undo(id); await release(id); }
    },
  };
}
