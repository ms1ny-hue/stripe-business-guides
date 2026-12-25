import test from 'node:test'; import assert from 'node:assert/strict'; import {luhn, mask, unmask} from './mask.mjs';
const m = (t, names) => mask(t, {names}).text;
test('card numbers: with spaces, dashes and none', () => { for (const c of ['4242 4242 4242 4242', '4242-4242-4242-4242', '4242424242424242', '3782 822463 10005']) assert.equal(m(`Card ${c}, thanks`), 'Card [CARD NUMBER 1], thanks', c); assert.equal(luhn('4242424242424241'), false); });
test('a long number that is not a card is masked, and marked as not sure', () => { const r = mask('Ref 4242 4242 4242 4241'); assert.equal(r.text, 'Ref [LONG NUMBER 1]'); assert.equal(r.parts[1].sure, false); });
test('emails, phones, Stripe IDs, keys, bank accounts', () => {
  assert.equal(m('a.b+c@ex-ample.co.uk!'), '[EMAIL 1]!'); for (const p of ['+1 212 555 0142', '(212) 555-0142', '212-555-0142', '+442079460958', '020 7946 0958']) assert.equal(m(`Call ${p}.`), 'Call [PHONE 1].', p);
  assert.equal(m('ch_3PabcdEFGH12345678 and cus_Qabc12345678'), '[STRIPE ID 1] and [STRIPE ID 2]'); assert.equal(m('sk_test_abcdefghijkl'), '[SECRET KEY 1]'); assert.equal(m('IBAN GB82 WEST 1234 5698 7654 32 ok'), 'IBAN [BANK ACCOUNT 1] ok');
});
test('dates and amounts are not phones', () => { for (const t of ['Paid $1,280.00 on 2026-12-03', 'December 3, 2026', '89.00 412.50 37.25', 'Invoice 1042']) assert.equal(m(t), t); });
test('names: full, part, any case, and one tag for one person', () => {
  assert.equal(m('Maria Lopez paid. MARIA LOPEZ wrote. Ms Lopez called.', ['Maria Lopez']), '[NAME 1] paid. [NAME 1] wrote. Ms [NAME 1] called.');
  assert.equal(m('Sam Carter and Ben Carter', ['Sam Carter', 'Ben Carter']), '[NAME 1] and [NAME 2]'); assert.equal(m('grace period', ['Grace Lee']), 'grace period'); assert.equal(m('José Ñíguez', ['José Ñíguez']), '[NAME 1]');
});
test('names it was not given: found after a greeting or a family word, and marked', () => { const r = mask('Hi Karin, call his wife Anna Berg first.\nThanks,\nTom'); assert.equal(r.text, 'Hi [NAME 1], call his wife [NAME 2] first.\nThanks,\n[NAME 3]'); assert.ok(r.parts.filter(p => p.tag).every(p => p.sure === false)); assert.equal(m('Hi there, hello Team'), 'Hi there, hello Team'); });
test('it says what it cannot decide', () => { const r = mask('She is in hospital. We met Karin. Paid $412.50 on 2026-11-20. Gate code 4471.'); assert.deepEqual(r.look.map(l => l.why).sort(), ['name', 'number', 'pair', 'private', 'private']); });
test('a name at the start of a sentence is pointed at, not masked', () => { const r = mask('Nobody came. Karin was home. Payment was late. On Fridays only.'); assert.deepEqual(r.look, [{why: 'name', t: 'Karin'}]); });
test('street addresses, best effort', () => { assert.equal(m('Come to 12 North Mill Road, Apt 4 please'), 'Come to [ADDRESS 1] please'); assert.equal(m('It took 12 days'), 'It took 12 days'); });
test('parts rebuild the text, and unmask puts everything back', () => { const t = 'Hi Tom Becker, t@x.com owes $5. +1 212 555 0142, Tom Becker'; const r = mask(t, {names: ['Tom Becker']}); assert.equal(r.parts.map(p => p.t).join(''), t); assert.equal(unmask(r.text, r.key), t); });
test('ten names do not mix up tag 1 and tag 10', () => { const names = Array.from({length: 12}, (_, i) => `Person${String.fromCharCode(65 + i)}x`), t = names.join(' '), r = mask(t, {names}); assert.equal(unmask(r.text, r.key), t); });
test('a long text does not hang', () => { const t = '1 '.repeat(20000) + 'A'.repeat(20000) + ' x@'.repeat(5000), s = performance.now(); mask(t); assert.ok(performance.now() - s < 3000); });
import {guessAction, maskTable} from './csv.mjs';
test('a table: one person, one tag, in every row and in the notes', () => {
  const head = ['id', 'Amount', 'Customer Name', 'Customer Email', 'Description'], rows = [{id: 'ch_1', Amount: '89.00', 'Customer Name': 'Maria Lopez', 'Customer Email': 'm@x.com', Description: 'Call Lopez on +1 212 555 0142'}, {id: 'ch_2', Amount: '5.00', 'Customer Name': 'Tom Becker', 'Customer Email': 't@x.com', Description: 'We met Karin'}, {id: 'ch_3', Amount: '7.00', 'Customer Name': 'maria lopez', 'Customer Email': '', Description: ''}];
  const actions = Object.fromEntries(head.map(h => [h, guessAction(h)])); assert.deepEqual(Object.values(actions), ['remove', 'keep', 'name', 'remove', 'clean']);
  const r = maskTable({head, rows, actions}); assert.deepEqual(r.head, ['Amount', 'Customer Name', 'Description']); assert.deepEqual(r.rows.map(x => x['Customer Name']), ['[NAME 1]', '[NAME 2]', '[NAME 1]']); assert.equal(r.rows[0].Description, 'Call [NAME 1] on [PHONE 1]'); assert.deepEqual(r.look, [{row: 2, why: 'name', t: 'Karin'}]);
  assert.ok(!JSON.stringify([r.rows]).match(/Lopez|Becker|x\.com|555/));
});
