// Ten pretend sales. Each one starts from the shop's front page, like a customer, and stands on its own.
// ctx: {shop, bank, admin, price}: the address of the shop, of the Stripe stand-in, the shop's admin token and the price that customers should see.
const ok = (yes, why) => { if (!yes) throw new Error(why); };
const get = (url, o = {}) => fetch(url, {redirect: 'manual', signal: AbortSignal.timeout(5000), ...o}).catch(e => { throw new Error(`${new URL(url).host} does not answer`); });
const GOOD = '4242424242424242', NO_MONEY = '4000000000009995';

/** Opens the front page, finds the Buy button and presses it. */
async function pressBuy({shop}) {
  const page = await get(shop), text = await page.text(); ok(page.status === 200, `The front page answers ${page.status}`);
  const action = text.match(/<form[^>]*action="([^"]+)"/)?.[1]; ok(action, 'There is no Buy button');
  const go = await get(new URL(action, shop), {method: 'POST'}), to = go.headers.get('location'); ok(go.status === 303 && to, `Buy answers ${go.status}: "${(await go.text()).match(/<h1>(.*?)<\/h1>/)?.[1] ?? ''}"`);
  const pay = await get(to); ok(pay.status === 200, `The payment page answers ${pay.status}`); return {pay: to, session: to.split('/').at(-1), text: await pay.text()};
}
const pay = (at, card) => get(at, {method: 'POST', body: new URLSearchParams({card})});
const session = async (c, id) => (await get(`${c.bank}/_/session/${id}`)).json();
const order = async (c, id) => (await get(`${c.shop}/admin/orders/${id}`, {headers: {'x-admin-token': c.admin}})).json();
/** Messages take a moment. Looks again for up to two seconds, then says what it saw last. */
async function becomes(c, id, want) {
  let o; for (let i = 0; i < 20; i++) { o = await order(c, id); if (Object.entries(want).every(([k, v]) => o[k] === v)) return; await new Promise(d => setTimeout(d, 100)); }
  const say = x => [x.state, x.delivered !== undefined && `delivered ${x.delivered} times`].filter(Boolean).join(' and ').replace('1 times', 'once'); throw new Error(`The order should be ${say(want)}, but it is ${say(o)}`);
}
const dollars = n => `$${n.toFixed(2)}`;

// [guide:steps]
export const STEPS = [
  ['open', 'The front page opens', async c => {
    const r = await get(c.shop); ok(r.status === 200, `It answers ${r.status}`);
  }],
  ['buy', 'Buy leads to a payment page', async c => { await pressBuy(c); }],
  ['amount', 'The payment page asks for the right amount', async c => {
    const {text} = await pressBuy(c), seen = text.match(/Pay (\$[\d.]+)/)?.[1];
    ok(seen === dollars(c.price), `It asks for ${seen}, not ${dollars(c.price)}`);
  }],
  ['paid', 'A paid order is delivered', async c => {
    const b = await pressBuy(c); await pay(b.pay, GOOD);
    await becomes(c, (await session(c, b.session)).client_reference_id, {state: 'paid', delivered: 1});
  }],
  ['back', 'The customer comes back to a page that works', async c => {
    const b = await pressBuy(c), r = await pay(b.pay, GOOD), back = await get(r.headers.get('location'));
    ok(back.status === 200, `The thank-you page answers ${back.status}`);
    ok(/Thank you/.test(await back.text()), 'It does not say thank you');
  }],
  // [/guide:steps]
  ['declined', 'A declined card delivers nothing, and a second card works', async c => {
    const b = await pressBuy(c), id = (await session(c, b.session)).client_reference_id, r = await pay(b.pay, NO_MONEY);
    ok(r.status === 402, `A card without money got ${r.status}`); await becomes(c, id, {state: 'waiting', delivered: 0});
    await pay(b.pay, GOOD); await becomes(c, id, {state: 'paid', delivered: 1});
  }],
  ['leaves', 'A customer who walks away gets nothing', async c => {
    const b = await pressBuy(c), id = (await session(c, b.session)).client_reference_id;
    await get(`${c.bank}/_/expire/${b.session}`); await becomes(c, id, {state: 'expired', delivered: 0});
  }],
  ['twice', 'The same message twice delivers once', async c => {
    const b = await pressBuy(c), id = (await session(c, b.session)).client_reference_id; await pay(b.pay, GOOD); await becomes(c, id, {state: 'paid'});
    await get(`${c.bank}/_/resend/${b.session}`); await get(`${c.bank}/_/resend/${b.session}`); const o = await order(c, id); ok(o.delivered === 1, `Delivered ${o.delivered} times`);
  }],
  ['fake', 'A forged "paid" message is refused', async c => {
    const b = await pressBuy(c), s = await session(c, b.session), body = JSON.stringify({id: 'evt_forged', type: 'checkout.session.completed', data: {object: {...s, payment_status: 'paid', payment_intent: 'pi_forged'}}});
    const r = await get(`${c.shop}/stripe`, {method: 'POST', body, headers: {'content-type': 'application/json', 'stripe-signature': 't=1,v1=00'}});
    ok(r.status === 400, `The shop answered ${r.status}`); await becomes(c, s.client_reference_id, {state: 'waiting', delivered: 0});
  }],
  ['refund', 'A refund sends the money back', async c => {
    const b = await pressBuy(c), id = (await session(c, b.session)).client_reference_id; await pay(b.pay, GOOD); await becomes(c, id, {state: 'paid'});
    const r = await get(`${c.shop}/admin/orders/${id}/refund`, {method: 'POST', headers: {'x-admin-token': c.admin}}); ok(r.status === 200, `The shop answered ${r.status}`);
    const {refunded} = await (await get(`${c.bank}/_/refunded/${b.session}`)).json(); ok(refunded === c.price * 100, `Sent back ${dollars(refunded / 100)}`);
  }],
];
/** Runs them all, one after the other. A failure does not stop the rest, so you see everything that is wrong at once. */
export async function rehearse(c, say = () => {}) {
  const out = []; for (const [id, title, run] of STEPS) { const t = performance.now(); let why = null; try { await run(c); } catch (e) { why = e.message; } out.push({id, title, ok: !why, why, ms: Math.round(performance.now() - t)}); say(out.at(-1)); } return out;
}
