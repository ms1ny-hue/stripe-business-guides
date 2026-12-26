import test from 'node:test'; import assert from 'node:assert/strict'; import {access, passMinutes} from '../src/rules.mjs';
const sale = o => access({paid: true, amount: 1900, refunded: 0, disputes: [], ...o});
test('paid opens, and nothing else does', () => { assert.equal(sale().open, true); assert.equal(sale({paid: false}).open, false); });
test('a full refund closes, half a refund does not', () => { assert.equal(sale({refunded: 1900}).why, 'refunded'); assert.equal(sale({refunded: 950}).open, true); });
test('a free sale stays open', () => assert.equal(sale({amount: 0}).open, true));
test('disputes: open and lost close, won and questions do not, unknown closes', () => {
  for (const s of ['needs_response', 'under_review', 'appeal_under_review', 'something_new']) assert.equal(sale({disputes: [s]}).open, false, s);
  assert.equal(sale({disputes: ['lost', 'won']}).why, 'dispute lost'); for (const s of ['won', 'prevented', 'warning_closed', 'warning_needs_response']) assert.equal(sale({disputes: [s]}).open, true, s);
});
test('a pass is never shorter than the lesson', () => { for (let m = 1; m < 600; m++) assert.ok(passMinutes(m) >= m * 2); assert.equal(passMinutes(4), 120); assert.equal(passMinutes(90), 270); });
