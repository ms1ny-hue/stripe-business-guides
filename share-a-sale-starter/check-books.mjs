// Every night: does your book say the same as Stripe? Run: node --env-file=.env check-books.mjs
/** Compares each share with its transfer. Returns one line for each difference, and an empty list when all is well. */
export async function compare(stripe, book) {
  const wrong = [];
  for (const s of book.all('SELECT s.*, o.amount, x.account FROM shares s JOIN orders o ON o.id = s.order_id JOIN sellers x ON x.id = s.seller WHERE o.paid = 1')) {
    const {data} = await stripe.transfers.list({destination: s.account, transfer_group: s.order_id, limit: 100}), mine = data.filter(t => t.metadata.seller === s.seller), who = `${s.order_id}, ${s.seller}`;
    if (mine.length > 1) wrong.push(`${who}: Stripe sent ${mine.length} transfers. One is expected.`);
    const sent = mine.reduce((n, t) => n + t.amount, 0), back = mine.reduce((n, t) => n + t.amount_reversed, 0);
    if (sent !== s.sent) wrong.push(`${who}: the book says ${s.sent} cents sent, Stripe says ${sent}.`);
    if (back !== s.back) wrong.push(`${who}: the book says ${s.back} cents came back, Stripe says ${back}.`);
    if (s.state === 'waiting' && s.note) wrong.push(`${who}: still waiting. ${s.note}`);
  }
  return wrong;
}
if (process.argv[1]?.endsWith('check-books.mjs')) {
  const key = process.env.STRIPE_SECRET_KEY ?? ''; if (!/^(sk|rk)_test_/.test(key)) throw new Error('Set STRIPE_SECRET_KEY to a sandbox key.');
  const {default: Stripe} = await import('stripe'), {openBook} = await import('./src/book.mjs'), wrong = await compare(new Stripe(key), openBook(process.env.BOOK ?? 'book.db'));
  console.log(wrong.length ? wrong.join('\n') : 'All shares match.'); process.exitCode = wrong.length ? 1 : 0;
}
