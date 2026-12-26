import test from 'node:test'; import assert from 'node:assert/strict'; import {LESSONS, shop} from './kit.mjs'; import {SECRET} from '../src/standin.mjs';
const run = (name, f, o) => test(name, async () => { const s = await shop(o); try { await f(s); } finally { s.close(); } });
const paid = async (s, b, email = 'ana@example.com', lesson) => { const n = await s.buy(b, lesson); assert.equal(await s.send(...s.acts.pay(n, email)), 200); return n; };
const signIn = async (s, email) => { await s.browser().go('/sign-in', {email}); const key = s.mails.at(-1).text.match(/key=(\S+)/)?.[1], b = s.browser(); return {b, key, r: await b.go('/open', {key})}; };

run('pay, and the video opens with a pass for this video', async s => {
  const b = s.browser(); assert.equal((await b.go('/watch/sauce')).status, 403); const n = await paid(s, b), r = await b.go(`/thanks?sale=${n}`); assert.equal(r.to, '/watch/sauce');
  const w = await b.go(r.to), token = s.pass(w.text); assert.equal(w.status, 200); assert.equal(w.headers.get('cache-control'), 'no-store');
  assert.deepEqual([s.video.check(token, 'ID1').ok, s.video.check(token, 'ID2').why, s.video.check(token, 'ID1', 't').why], [true, 'for another video', 'for something else']);
  assert.equal(s.video.check(token, 'ID1', 'v', Date.now() + 119 * 60_000).ok, true); assert.equal(s.video.check(token, 'ID1', 'v', Date.now() + 121 * 60_000).why, 'out of time');
  assert.equal((await b.go('/watch/chords')).status, 403); assert.match(b.me, /^me=/); assert.match((await s.browser().go('/buy', {lesson: 'sauce'})).cookie, /HttpOnly; SameSite=Lax/);
});
run('the free part ends where the signature says', async s => {
  const {text} = await s.browser().go('/'), token = s.pass(text), {claims} = s.video.check(token, 'ID1'); assert.deepEqual([claims.asset_start_time, claims.asset_end_time], ['0', '20']);
  const [h, p, sig] = token.split('.'), longer = Buffer.from(JSON.stringify({...JSON.parse(String(Buffer.from(p, 'base64url'))), asset_end_time: '999'})).toString('base64url'); assert.equal(s.video.check(`${h}.${longer}.${sig}`, 'ID1').why, 'signed by somebody else');
  assert.doesNotMatch(text, /storyboard-token/); // its little pictures would show the whole lesson
});
run('a friend with the address gets nothing', async s => {
  const b = s.browser(), n = await paid(s, b); await b.go(`/thanks?sale=${n}`); const friend = s.browser();
  assert.equal((await friend.go('/watch/sauce')).status, 403); assert.equal((await friend.go(`/thanks?sale=${n}`)).to, '/sign-in'); await friend.go('/buy', {lesson: 'sauce'}); assert.equal((await friend.go(`/thanks?sale=${n}`)).to, '/sign-in');
});
run('typing another buyer’s email at the payment opens only what you paid for', async s => {
  const ana = s.browser(); await ana.go(`/thanks?sale=${await paid(s, ana, 'ana@example.com', 'chords')}`); const thief = s.browser(), n = await paid(s, thief, 'Ana@example.com', 'sauce'); await thief.go(`/thanks?sale=${n}`);
  assert.equal((await thief.go('/watch/sauce')).status, 200); assert.equal((await thief.go('/watch/chords')).status, 403);
});
run('a refund closes the door, and half a refund does not', async s => {
  const b = s.browser(), n = await paid(s, b); await b.go(`/thanks?sale=${n}`); await s.send(...s.acts.refund(n, 900)); assert.equal((await b.go('/watch/sauce')).status, 200); await s.send(...s.acts.refund(n, 1000)); assert.equal((await b.go('/watch/sauce')).status, 403); assert.equal(s.book.sale(n).why, 'refunded');
  s.mails.length = 0; await s.browser().go('/sign-in', {email: 'ana@example.com'}); assert.equal(s.mails.length, 0);
});
run('a dispute closes it, winning opens it again, losing does not', async s => {
  const b = s.browser(), n = await paid(s, b); await b.go(`/thanks?sale=${n}`); await s.send(...s.acts.dispute(n)); assert.equal((await b.go('/watch/sauce')).status, 403); await s.send(...s.acts.settle(n, 'won')); assert.equal((await b.go('/watch/sauce')).status, 200);
  const m = await paid(s, b, 'x@example.com', 'chords'); await b.go(`/thanks?sale=${m}`); await s.send(...s.acts.dispute(m)); await s.send(...s.acts.settle(m, 'lost')); assert.equal((await b.go('/watch/chords')).status, 403);
});
run('a bank payment opens nothing until the money is there', async s => {
  const b = s.browser(), n = await s.buy(b); await s.send(...s.acts.pay(n, 'bo@example.com', {slow: true})); assert.match((await b.go(`/thanks?sale=${n}`)).text, /on its way/); assert.equal(s.mails.length, 0); assert.equal((await b.go('/watch/sauce')).status, 403);
  await s.send(...s.acts.arrive(n)); assert.equal(s.mails.length, 1); assert.equal((await b.go(`/thanks?sale=${n}`)).to, '/watch/sauce');
});
run('the internet dies right after paying: the mail still goes out, once', async s => {
  const b = s.browser(), n = await s.buy(b), e = s.acts.pay(n, 'cy@example.com'); await Promise.all([s.send(...e), s.send(...e), s.send(...e), b.go('/')]); await s.send(...e); assert.equal(s.mails.length, 1); assert.match(s.mails[0].text, /sign-in/);
  const {r, b: phone} = await signIn(s, 'CY@example.com '); assert.equal(r.to, '/watch/sauce'); assert.equal((await phone.go(r.to)).status, 200);
});
run('a sign-in link works once, looking does not use it up, and strangers learn nothing', async s => {
  await paid(s, s.browser()); await s.browser().go('/sign-in', {email: 'ana@example.com'}); const key = s.mails.at(-1).text.match(/key=(\S+)/)[1]; await s.browser().go(`/open?key=${key}`); await s.browser().go(`/open?key=${key}`);
  assert.equal((await s.browser().go('/open', {key})).status, 303); assert.equal((await s.browser().go('/open', {key})).status, 410); assert.equal((await s.browser().go('/open', {key: 'nope'})).status, 410);
  const count = s.mails.length, a = await s.browser().go('/sign-in', {email: 'ana@example.com'}), z = await s.browser().go('/sign-in', {email: 'nobody@example.com'}), none = await s.browser().go('/sign-in', {email: ''}); assert.equal(a.text, z.text); assert.equal(a.text, none.text); assert.equal(s.mails.length, count);
});
run('a link key is not a cookie', async s => { const n = await paid(s, s.browser()); assert.ok(n); await s.browser().go('/sign-in', {email: 'ana@example.com'}); const key = s.mails.at(-1).text.match(/key=(\S+)/)[1]; assert.equal((await s.browser().go('/watch/sauce', null, {cookie: `me=${key}`})).status, 403); });
run('messages that Stripe did not sign, and forms from other sites, are refused', async s => {
  const n = await s.buy(s.browser()), [type, object] = s.acts.pay(n, 'eve@example.com'), body = JSON.stringify({type, data: {object}}); assert.equal((await fetch(`${s.site}/stripe`, {method: 'POST', body})).status, 400); assert.equal(s.book.sale(n), undefined);
  const old = s.stripe.webhooks.generateTestHeaderString({payload: body, secret: SECRET, timestamp: Math.floor(Date.now() / 1000) - 3600}); assert.equal((await fetch(`${s.site}/stripe`, {method: 'POST', body, headers: {'stripe-signature': old}})).status, 400);
  assert.equal((await s.browser().go('/buy', {lesson: 'sauce'}, {origin: 'https://evil.example'})).status, 403); assert.equal((await s.browser().go('/thanks?sale=../../x')).status, 404);
});
run('something else that you sell is not our business', async s => { const n = await s.buy(s.browser()); s.sales.get(n).metadata = {}; assert.equal(await s.send(...s.acts.pay(n, 'a@b.co')), 200); assert.equal(s.book.sale(n), undefined); });
run('an old answer never lands on top of a newer one', async s => {
  const n = await paid(s, s.browser()); await Promise.all([s.shop.sync(n), (async () => { await new Promise(r => setTimeout(r, 5)); await s.send(...s.acts.refund(n)); })()]); assert.equal(s.book.sale(n).open, 0);
}, {change: stripe => { const real = stripe.checkout.sessions.retrieve; let first = true, calls = 0; stripe.checkout.sessions.retrieve = async (...a) => { const answer = await real(...a); if (++calls === 2 && first) { first = false; await new Promise(r => setTimeout(r, 60)); } return answer; }; }});
test('when the mail service is down, Stripe hears “no” and the next try sends it', async () => {
  let down = true; const got = [], s = await shop({mail: async to => { if (down) throw new Error('mail is down'); got.push(to); }}); try { const n = await s.buy(s.browser()), e = s.acts.pay(n, 'dee@example.com'); assert.equal(await s.send(...e), 500); down = false; assert.equal(await s.send(...e), 200); assert.deepEqual(got, ['dee@example.com']); } finally { s.close(); }
});
run('after a crash, catching up finds sales that nobody told us about', async s => { const n = await s.buy(s.browser()); s.acts.pay(n, 'fay@example.com'); assert.equal(s.book.sale(n), undefined); assert.equal(await s.shop.catchUp(), 1); assert.equal(s.book.sale(n).open, 1); });
run('200 random stories: the door always agrees with Stripe', async s => {
  let seed = 7; const rnd = k => (seed = (seed * 48271) % 2147483647) % k; const {access} = await import('../src/rules.mjs');
  for (let i = 0; i < 200; i++) {
    const n = await s.buy(s.browser(), LESSONS[rnd(2)].id), slow = rnd(3) === 0, late = [s.acts.pay(n, `b${i}@example.com`, {slow})], st = {paid: !slow, amount: s.sales.get(n).amount_total, refunded: 0, disputes: []};
    for (let k = rnd(4); k--;) { const a = rnd(4); if (!st.paid) { late.push(s.acts.arrive(n)); st.paid = true; } else if (a < 2) { const c = 1 + rnd(st.amount); st.refunded = Math.min(st.amount, st.refunded + c); late.push(s.acts.refund(n, c)); } else if (!st.disputes.length) { late.push(s.acts.dispute(n)); st.disputes = ['needs_response']; } else { st.disputes = [a === 2 ? 'won' : 'lost']; late.push(s.acts.settle(n, st.disputes[0])); } }
    for (const e of late.concat(late.slice(0, rnd(3))).sort(() => rnd(2) - .5)) await s.shop.onEvent({type: e[0], data: {object: e[1]}}); // any order, some of them twice
    assert.equal(Boolean(s.book.sale(n).open), access(st).open, JSON.stringify(st));
  }
});
