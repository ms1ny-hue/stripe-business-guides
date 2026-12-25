// One week with shared sales, on a stand-in for Stripe. Run: node demo.mjs
import {openBook} from './src/book.mjs'; import {openDesk, usd} from './src/desk.mjs'; import {standIn} from './src/standin.mjs'; import {createCheckout, createSeller, refund} from './src/calls.mjs'; import {split} from './src/split.mjs'; import {compare} from './check-books.mjs';
const world = standIn(), {stripe} = world, book = openBook(), desk = openDesk(stripe, book, line => console.log(`   ${line}`)), acct = {};
for (const id of ['ana', 'ben', 'studio']) { acct[id] = (await createSeller(stripe, {id, email: `${id}@example.com`, name: id})).id; book.addSeller(id, acct[id]); }
const sell = async (order, amount, shares) => { book.addOrder(order, amount, split(amount, shares).shares); return createCheckout(stripe, {setup: 'separate', order, name: order, amount, site: 'https://example.com'}); };
const pay = async (s, o) => desk.onEvent(world.pays(s, o)), title = t => console.log(`\n${t}`);

title('Monday. A class for $100. Ana gets 80%. The money waits until the class is over.');
const a = await sell('pottery', 10000, [{seller: 'ana', percent: 80}]); await pay(a); await desk.delivered('pottery');
title('Tuesday. Two people share one sale: Ben 50%, the studio 25%.');
const b = await sell('weekend', 20000, [{seller: 'ben', percent: 50}, {seller: 'studio', percent: 25}]); await pay(b); await desk.delivered('weekend');
title('Wednesday. Somebody presses Refund in the Dashboard: half of the weekend. Both shares shrink.');
const order = book.get('SELECT payment FROM orders WHERE id = ?', 'weekend'); await refund(stripe, {setup: 'separate', payment: order.payment, cents: 10000, key: 'half'}); await desk.onEvent(world.refunded(b));
title('Thursday. A company pays $400 by bank. The payment fails on Friday, and nobody was paid too early.');
const c = await sell('workshop', 40000, [{seller: 'ben', percent: 80}]); await pay(c, {byBank: true}); await desk.delivered('workshop'); await desk.onEvent(world.bankSays(c, false));
title('Friday. Ana cashes out. Then the pottery customer wins a dispute.');
world.cashesOut(acct.ana); const d = world.disputes(a); await desk.onEvent(d); await desk.onEvent(world.answers(d, false));
title('Next week. Ana sells again. What she owes comes off first.');
const e = await sell('glazing', 15000, [{seller: 'ana', percent: 80}]); await pay(e); await desk.delivered('glazing');
const books = await compare(stripe, book);
console.log(`\nYou: ${usd(world.money.you)}. Ana: ${usd(world.bank[acct.ana] + world.money[acct.ana])}. Ben: ${usd(world.money[acct.ben])}. Studio: ${usd(world.money[acct.studio])}. Stripe: ${usd(world.money.stripe)}.`);
console.log(books.length ? books.join('\n') : 'The book and the stand-in agree, share by share.');
