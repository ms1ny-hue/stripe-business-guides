// Who may watch? One answer, worked out from what Stripe says right now.
// No Node code in here: the demo in the web guide runs this same file.

// Questions from a bank, and disputes that you won, do not close the video. Every other kind does, also kinds that are new to us.
const HARMLESS = ['won', 'prevented', 'warning_needs_response', 'warning_under_review', 'warning_closed'];

// [guide:rule]
/** @param {{paid: boolean, amount: number, refunded: number, disputes: string[]}} sale amounts in cents */
export function access({paid, amount, refunded, disputes}) {
  if (!paid) return {open: false, why: 'not paid yet'}; // a bank payment can be "processing" for days
  if (refunded > 0 && refunded >= amount) return {open: false, why: 'refunded'}; // half a refund keeps the video open
  if (disputes.includes('lost')) return {open: false, why: 'dispute lost'};
  if (disputes.some(d => !HARMLESS.includes(d))) return {open: false, why: 'dispute open'};
  return {open: true, why: 'paid'};
}
// [/guide:rule]

/** How long one pass lasts. If it ends while somebody watches, the video stops, so leave room for a pause and a coffee. */
export const passMinutes = lessonMinutes => Math.max(120, Math.ceil(lessonMinutes * 3));
