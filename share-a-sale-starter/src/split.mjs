// Turns one payment into shares, in whole cents. Your cut is what remains, so nothing gets lost in rounding.
import {cardFee} from './money.mjs';

// [guide:split]
/** shares: [{seller: 'ana', percent: 80}] or [{seller: 'ana', cents: 5000}] */
export function split(amount, shares) {
  if (!Number.isSafeInteger(amount) || amount <= 0) throw new Error('The amount must be whole cents');
  const out = shares.map(({seller, percent, cents}) => ({seller, cents: cents ?? Math.round(amount * percent / 100)}));
  if (new Set(out.map(s => s.seller)).size !== out.length) throw new Error('A seller is in the list twice');
  if (out.some(s => !s.seller || !Number.isSafeInteger(s.cents) || s.cents <= 0)) throw new Error('Every share needs a seller and whole cents');
  const yours = amount - out.reduce((sum, s) => sum + s.cents, 0);
  if (yours < 0) throw new Error('The shares are larger than the payment');
  return {shares: out, yours, afterCardFee: yours - cardFee(amount)}; // below zero: you pay to make this sale
}
// [/guide:split]

/** How much of a share has to come back when `refunded` of `amount` went back to the customer. */
export const partOf = (share, refunded, amount) => refunded >= amount ? share : Math.round(share * refunded / amount);
