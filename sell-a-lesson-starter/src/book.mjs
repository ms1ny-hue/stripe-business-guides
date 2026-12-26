// Our own book: who paid for what, and which browser belongs to whom. SQLite, one file, nothing to install.
import {DatabaseSync} from 'node:sqlite'; import {createHash, randomBytes} from 'node:crypto';

export const hash = text => createHash('sha256').update(text).digest('hex');
export const tidy = email => String(email ?? '').trim().toLowerCase();
const DAY = 86_400_000;

export function openBook(file = ':memory:', now = () => Date.now()) {
  const db = new DatabaseSync(file);
  db.exec(`PRAGMA journal_mode = WAL;
    CREATE TABLE IF NOT EXISTS sales (id TEXT PRIMARY KEY, email TEXT NOT NULL, lesson TEXT NOT NULL, amount INTEGER NOT NULL, open INTEGER NOT NULL, why TEXT NOT NULL, changed INTEGER NOT NULL, told INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS by_email ON sales (email);
    CREATE TABLE IF NOT EXISTS keys (hash TEXT PRIMARY KEY, kind TEXT NOT NULL, until INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS grants (hash TEXT NOT NULL REFERENCES keys (hash) ON DELETE CASCADE, kind TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY (hash, kind, value));
    PRAGMA foreign_keys = ON;`);
  const get = (sql, ...a) => db.prepare(sql).get(...a), all = (sql, ...a) => db.prepare(sql).all(...a), run = (sql, ...a) => db.prepare(sql).run(...a);
  return {
    saveSale: s => run(`INSERT INTO sales (id, email, lesson, amount, open, why, changed) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET email = excluded.email, open = excluded.open, why = excluded.why, changed = excluded.changed`, s.id, tidy(s.email), s.lesson, s.amount, s.open ? 1 : 0, s.why, now()),
    sale: id => get('SELECT * FROM sales WHERE id = ?', id),
    /** True for one caller only, so that a buyer gets one email, however often Stripe repeats itself. */
    tellOnce: id => run('UPDATE sales SET told = 1 WHERE id = ? AND told = 0 AND open = 1', id).changes === 1,
    untell: id => run('UPDATE sales SET told = 0 WHERE id = ?', id),
    hasBought: email => Boolean(tidy(email) && get('SELECT 1 FROM sales WHERE email = ? AND open = 1', tidy(email))),
    /** Makes a secret for a cookie or for a link in an email. Only its hash is kept, so a stolen book opens nothing. */
    newKey(kind, days) { const key = randomBytes(24).toString('base64url'); run('DELETE FROM keys WHERE until < ?', now()); run('INSERT INTO keys VALUES (?, ?, ?)', hash(key), kind, now() + days * DAY); return key; },
    goodKey: (kind, key) => Boolean(key && get('SELECT 1 FROM keys WHERE hash = ? AND kind = ? AND until > ?', hash(key), kind, now())),
    /** Used once. The second try finds nothing. */
    useKey(kind, key) { const h = hash(key ?? ''), grants = all('SELECT kind, value FROM grants WHERE hash = ?', h); return run('DELETE FROM keys WHERE hash = ? AND kind = ? AND until > ?', h, kind, now()).changes ? grants : null; },
    // [guide:grant]
    // A browser gets the sale that it paid for, and nothing else. Stripe does not check the email that a buyer types.
    // If a payment opened everything for that email, a stranger could buy your cheapest lesson with your best customer's address.
    grant: (key, kind, value) => run('INSERT OR IGNORE INTO grants VALUES (?, ?, ?)', hash(key), kind, kind === 'email' ? tidy(value) : value),
    // [/guide:grant]
    mayWatch: (key, lesson) => Boolean(key && get(`SELECT 1 FROM grants g JOIN keys k ON k.hash = g.hash AND k.kind = 'browser' AND k.until > ? JOIN sales s ON (g.kind = 'sale' AND s.id = g.value) OR (g.kind = 'email' AND s.email = g.value) WHERE g.hash = ? AND s.lesson = ? AND s.open = 1`, now(), hash(key), lesson)),
    close: () => db.close(),
  };
}
