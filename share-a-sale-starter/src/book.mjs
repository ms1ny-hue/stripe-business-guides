// Your own book, in SQLite: who is owed what, what was sent, and what came back.
import {DatabaseSync} from 'node:sqlite';

export function openBook(file = ':memory:') {
  const db = new DatabaseSync(file);
  db.exec(`PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 5000;
    CREATE TABLE IF NOT EXISTS sellers (id TEXT PRIMARY KEY, account TEXT, owes INTEGER NOT NULL DEFAULT 0 CHECK (owes >= 0));
    CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, amount INTEGER NOT NULL, payment TEXT UNIQUE, charge TEXT,
      paid INTEGER NOT NULL DEFAULT 0, delivered INTEGER NOT NULL DEFAULT 0, disputed INTEGER NOT NULL DEFAULT 0, refunded INTEGER NOT NULL DEFAULT 0, lost INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS shares (order_id TEXT NOT NULL REFERENCES orders, seller TEXT NOT NULL REFERENCES sellers, cents INTEGER NOT NULL,
      state TEXT NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'sending', 'sent')), sending INTEGER NOT NULL DEFAULT 0,
      -- sent: went to Stripe. kept: an old debt that we took off. skipped: refunded before we sent it. back: Stripe returned it. owed: it could not come back yet.
      sent INTEGER NOT NULL DEFAULT 0, kept INTEGER NOT NULL DEFAULT 0, skipped INTEGER NOT NULL DEFAULT 0, back INTEGER NOT NULL DEFAULT 0, owed INTEGER NOT NULL DEFAULT 0,
      transfer TEXT, note TEXT, tries INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (order_id, seller));
    CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, type TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0);`);
  const run = (sql, ...v) => db.prepare(sql).run(...v), get = (sql, ...v) => db.prepare(sql).get(...v), all = (sql, ...v) => db.prepare(sql).all(...v);
  const together = work => { db.exec('BEGIN IMMEDIATE'); try { const r = work(); db.exec('COMMIT'); return r; } catch (e) { db.exec('ROLLBACK'); throw e; } };
  return {run, get, all, together, close: () => db.close(),
    addSeller: (id, account) => run('INSERT INTO sellers (id, account) VALUES (?, ?)', id, account),
    addOrder: (id, amount, shares) => together(() => { run('INSERT INTO orders (id, amount) VALUES (?, ?)', id, amount); for (const s of shares) run('INSERT INTO shares (order_id, seller, cents) VALUES (?, ?, ?)', id, s.seller, s.cents); })};
}
