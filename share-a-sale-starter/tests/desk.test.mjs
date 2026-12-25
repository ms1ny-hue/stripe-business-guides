import test from 'node:test'; import assert from 'node:assert/strict';
import {openBook} from '../src/book.mjs'; import {openDesk} from '../src/desk.mjs'; import {standIn} from '../src/standin.mjs'; import {createCheckout, createSeller, refund} from '../src/calls.mjs'; import {split} from '../src/split.mjs'; import {compare} from '../check-books.mjs';

async function shop(...names) {
  const w = standIn(), {stripe} = w, book = openBook(), said = [], desk = openDesk(stripe, book, x => said.push(x)), acct = {};
  for (const id of names) { acct[id] = (await createSeller(stripe, {id, email: `${id}@example.com`, name: id})).id; book.addSeller(id, acct[id]); }
  const sell = async (order, amount, shares) => { book.addOrder(order, amount, split(amount, shares).shares); return createCheckout(stripe, {setup: 'separate', order, name: order, amount, site: 'https://example.com'}); };
  const back = async (order, sale, cents, key = `${order}-${cents}`) => { await refund(stripe, {setup: 'separate', payment: w.things.get(sale.id).payment_intent, cents, key}); return w.refunded(sale); };
  return {w, stripe, book, desk, acct, said, sell, back, has: id => w.money[acct[id]], agree: async () => assert.deepEqual(await compare(stripe, book), [])};
}
const ana = [{seller: 'ana', percent: 80}];

test('a share waits for the payment and for the work', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.release('o1'); assert.equal(s.has('ana'), 0);
  await s.desk.onEvent(s.w.pays(sale)); assert.equal(s.has('ana'), 0); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 8000); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 8000); assert.equal(s.w.money.you, 1680); await s.agree();
});
test('delivered first, paid later', async () => { const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.delivered('o1'); await s.desk.onEvent(s.w.pays(sale)); assert.equal(s.has('ana'), 8000); });
test('a bank payment that is not confirmed pays nobody', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 40000, ana); await s.desk.onEvent(s.w.pays(sale, {byBank: true})); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 0);
  const yes = await s.sell('o2', 40000, ana); await s.desk.onEvent(s.w.pays(yes, {byBank: true})); await s.desk.delivered('o2'); await s.desk.onEvent(s.w.bankSays(yes, true)); assert.equal(s.has('ana'), 32000);
  await s.desk.onEvent(s.w.bankSays(sale, false)); assert.equal(s.has('ana'), 32000);
});
test('a refund from anywhere takes the same part of every share back, once', async () => {
  const s = await shop('ana', 'ben'), sale = await s.sell('o1', 9999, [{seller: 'ana', percent: 50}, {seller: 'ben', percent: 25}]); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1');
  const e = await s.back('o1', sale, 3333); for (let i = 0; i < 3; i++) await s.desk.onEvent({...e, id: `copy${i}`}); assert.equal(s.has('ana'), 5000 - 1667); assert.equal(s.has('ben'), 2500 - 833);
  await s.desk.onEvent(await s.back('o1', sale, 6666)); assert.equal(s.has('ana'), 0); assert.equal(s.has('ben'), 0); assert.equal(s.w.money.you, -320); await s.agree();
});
test('refunded in part before the share went out: the share is smaller, and nothing is taken twice', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); const e = await s.back('o1', sale, 5000); await s.desk.onEvent(e); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 4000);
  await s.desk.onEvent({...e, id: 'again'}); await s.desk.catchUp(); assert.equal(s.has('ana'), 4000); await s.desk.onEvent(await s.back('o1', sale, 5000, 'rest')); assert.equal(s.has('ana'), 0); await s.agree();
});
test('a dispute holds the share. Won: it goes out. Lost: it never does', async () => {
  for (const won of [true, false]) { const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); const d = s.w.disputes(sale); await s.desk.onEvent(d); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 0); await s.desk.onEvent(s.w.answers(d, won)); assert.equal(s.has('ana'), won ? 8000 : 0); await s.agree(); }
});
test('a dispute after the share went out: nothing moves until the bank decides', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); const d = s.w.disputes(sale); await s.desk.onEvent(d); assert.equal(s.has('ana'), 8000); await s.desk.onEvent(s.w.answers(d, false)); assert.equal(s.has('ana'), 0); assert.equal(s.w.money.you, -3320);
});
test('half refunded, and the other half lost in a dispute: all of the share comes back', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); await s.desk.onEvent(await s.back('o1', sale, 5000)); assert.equal(s.has('ana'), 4000); const d = s.w.disputes(sale); await s.desk.onEvent(d); await s.desk.onEvent(s.w.answers(d, false)); assert.equal(s.has('ana'), 0); await s.agree();
});
test('an empty balance becomes a debt, and the debt comes off the next shares', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); s.w.cashesOut(s.acct.ana); await s.desk.onEvent(await s.back('o1', sale, 10000)); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 8000);
  const small = await s.sell('o2', 5000, ana); await s.desk.onEvent(s.w.pays(small)); await s.desk.delivered('o2'); assert.equal(s.has('ana'), 0); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 4000);
  const big = await s.sell('o3', 10000, ana); await s.desk.onEvent(s.w.pays(big)); await s.desk.delivered('o3'); assert.equal(s.has('ana'), 4000); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 0);
  await s.desk.onEvent(await s.back('o3', big, 10000)); assert.equal(s.has('ana'), 0); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 4000); await s.agree();
});
test('the line goes dead after Stripe sent the share: asked first, not sent twice', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); s.w.goSilent(); await assert.rejects(s.desk.delivered('o1')); assert.equal(s.has('ana'), 8000); assert.equal(s.desk.shares('o1')[0].state, 'sending');
  s.w.forgetsKeys(); // Stripe may drop a key after a day
  const later = openDesk(s.stripe, s.book); await later.catchUp(); await later.catchUp(); assert.equal(s.has('ana'), 8000); assert.equal(s.desk.shares('o1')[0].state, 'sent'); await s.agree();
});
test('the line goes dead while a share comes back', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); const e = await s.back('o1', sale, 10000); s.w.goSilent(); await assert.rejects(s.desk.onEvent(e)); assert.equal(await s.desk.onEvent(e), 'done'); assert.equal(await s.desk.onEvent(e), 'seen before'); assert.equal(s.has('ana'), 0); await s.agree();
});
test('a closed seller account: the share waits, the others are paid, and the night check says so', async () => {
  const s = await shop('ana', 'ben'), sale = await s.sell('o1', 10000, [{seller: 'ana', percent: 40}, {seller: 'ben', percent: 40}]); s.w.close(s.acct.ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); assert.equal(s.has('ben'), 4000); assert.match((await compare(s.stripe, s.book))[0], /o1, ana: still waiting/);
});
test('Stripe refuses a share that an old debt came off: the debt is not forgotten', async () => {
  const s = await shop('ana'); s.book.run('UPDATE sellers SET owes = 3000'); const sale = await s.sell('o1', 10000, ana); s.w.close(s.acct.ana); await s.desk.onEvent(s.w.pays(sale)); await s.desk.delivered('o1'); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 3000);
  s.w.things.get(s.acct.ana).closed = false; await s.desk.catchUp(); assert.equal(s.has('ana'), 5000); assert.equal(s.book.get('SELECT owes FROM sellers').owes, 0);
});
test('messages in the wrong order', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana), p = s.w.pays(sale), d = s.w.disputes(sale); await s.desk.onEvent(d); await s.desk.onEvent(p); await s.desk.delivered('o1'); assert.equal(s.has('ana'), 0); await s.desk.onEvent(s.w.answers(d, true)); assert.equal(s.has('ana'), 8000);
});
test('two workers at once send one share', async () => {
  const s = await shop('ana'), sale = await s.sell('o1', 10000, ana); await s.desk.onEvent(s.w.pays(sale)); const other = openDesk(s.stripe, s.book); await Promise.all([s.desk.delivered('o1'), other.delivered('o1'), other.release('o1')]); assert.equal(s.has('ana'), 8000);
});
test('300 weeks of chance: repeats, dead lines, cash-outs, any order', async () => {
  let seed = 7; const dice = n => { seed = seed * 48271 % 2147483647; return seed % n; }; let moves = 0;
  for (let week = 0; week < 300; week++) {
    const s = await shop('ana', 'ben'), sales = [], late = [];
    const tell = async e => { try { await s.desk.onEvent(e); } catch (x) { if (x.type !== 'StripeConnectionError') throw x; late.push(e); } };
    for (let i = 0; i < 3; i++) { const amount = 2000 + dice(20000), sale = await s.sell(`o${i}`, amount, [{seller: 'ana', percent: 10 + dice(40)}, {seller: 'ben', percent: 10 + dice(40)}]); sales.push({sale, id: `o${i}`, amount, left: amount}); late.push(s.w.pays(sale)); }
    for (let step = 0; step < 14; step++) {
      const x = sales[dice(3)], what = dice(7); moves++; if (dice(5) === 0) s.w.goSilent();
      try {
        if (what === 0 || what === 1) await s.desk.delivered(x.id);
        else if (what === 2 && x.left > 100 && !x.d) { const cents = 1 + dice(x.left); x.left -= cents; let e; try { e = await s.back(x.id, x.sale, cents, `k${step}`); } catch { e = s.w.refunded(x.sale); } late.push(e, {...e, id: `${e.id}b`}); }
        else if (what === 3 && !x.d && x.left > 100) { x.d = s.w.disputes(x.sale); late.push(x.d); } else if (what === 4 && x.d && !x.closed) { x.closed = true; x.won = dice(2) === 1; late.push(s.w.answers(x.d, x.won)); }
        else if (what === 5) s.w.cashesOut(s.acct[dice(2) ? 'ana' : 'ben']); else await s.desk.catchUp();
      } catch (e) { if (e.type !== 'StripeConnectionError') throw e; }
      if (late.length) await tell(late.splice(dice(late.length), 1)[0]);
    }
    for (let i = 0; i < 9 && late.length; i++) for (const e of late.splice(0)) await tell(e);
    for (const x of sales) { if (x.d && !x.closed) { x.closed = x.won = true; await tell(s.w.answers(x.d, true)); } try { await s.desk.delivered(x.id); } catch { /* catchUp below */ } }
    for (const e of late.splice(0)) await tell(e); for (let i = 0; i < 3; i++) try { await s.desk.catchUp(); } catch { /* again */ }
    s.w.goSilent(false); await s.desk.catchUp();
    await s.agree();
    for (const who of ['ana', 'ben']) { // what a seller has, minus what they still owe, is their part of what customers really paid
      let right = 0; for (const x of sales) { const o = s.desk.order(x.id), share = s.desk.shares(x.id).find(y => y.seller === who), kept = x.amount - x.left - 0, undone = Math.min(x.amount, kept + (x.d && !x.won ? x.left : 0)); assert.equal(o.undone, undone); right += share.cents - (undone >= x.amount ? share.cents : Math.round(share.cents * undone / x.amount)); }
      assert.equal(s.w.money[s.acct[who]] + s.w.bank[s.acct[who]] - s.book.get('SELECT owes FROM sellers WHERE id = ?', who).owes, right, `week ${week} ${who}`);
    }
  }
  assert.equal(moves, 4200);
});
