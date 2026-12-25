// Takes personal details out of a text before you paste it anywhere. Runs in a browser or in Node. Sends nothing.
// Best effort: it finds patterns and the names you give it. It cannot know that "the tall man from flat 3" is a person.

/** The check digit that every real card number passes. */
export function luhn(digits) { let s = 0; [...digits].reverse().forEach((c, i) => { let n = Number(c); if (i % 2) { n *= 2; if (n > 9) n -= 9; } s += n; }); return digits.length >= 13 && digits.length <= 19 && !/^0+$/.test(digits) && s % 10 === 0; }
/** The check that every real IBAN (a bank account number used in many countries) passes. */
function iban(t) { const s = t.replace(/\s/g, '').toUpperCase(); if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(s)) return false; let m = 0; for (const c of (s.slice(4) + s.slice(0, 4)).replace(/[A-Z]/g, x => x.charCodeAt(0) - 55)) m = (m * 10 + Number(c)) % 97; return m === 1; }
const safe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const L = '\\p{L}\\p{M}', word = s => new RegExp(`(?<![${L}\\d_])${s}(?![${L}\\d_])`, 'giu');
const STREET = '(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd|Court|Ct|Place|Pl|Way|Terrace|Square|Highway|Hwy)';

// [guide:rules]
// Order matters: the most certain and most dangerous first. `sure: false` means: masked, and shown to you for a look.
const RULES = [
  ['SECRET KEY', /\b(?:sk|rk|whsec)_[A-Za-z0-9_]{8,}/g],
  ['EMAIL', /[\p{L}\p{N}._%+'-]+@[\p{L}\p{N}-]+(?:\.[\p{L}\p{N}-]+)+/gu],
  ['BANK ACCOUNT', /\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{2,4}){3,8}\b/g, iban],
  ['CARD NUMBER', /(?<![\d_A-Za-z])\d(?:[ -]?\d){12,18}(?![\d])/g, t => luhn(t.replace(/\D/g, ''))],
  ['STRIPE ID', /\b(?:ch|py|pi|cus|in|sub|si|cs|re|pyr|pm|card|src|dp|du|tok|acct|seti|evt|txn|po|cn|ii|link)_(?:test_|live_)?[A-Za-z0-9]{8,}\b/g],
  ['ID NUMBER', /\b\d{3}-\d{2}-\d{4}\b/g, () => true, false],
  ['PHONE', /(?<![\d_A-Za-z$.])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)|\d{2,4})[ .-]\d{3,4}(?:[ .-]\d{2,4}){1,2}(?![\d])/g, t => !/^\d{4}-\d{2}-\d{2}$/.test(t) && t.replace(/\D/g, '').length <= 15],
  ['PHONE', /(?<![\d_A-Za-z])\+\d{8,15}(?!\d)/g],
  ['LONG NUMBER', /(?<![\d_A-Za-z])\d(?:[ -]?\d){10,}(?![\d])/g, () => true, false],
  ['CARD END', /(?:\b(?:ending(?: in)?|last (?:4|four)(?: digits)?(?: are)?|card)|[•*x]{2,4})[ :]*\d{4}\b(?!-)/gi],
  ['ADDRESS', new RegExp(`\\b\\d{1,5}[A-Za-z]? (?:[\\p{Lu}][\\p{L}'.-]*\\s){1,4}${STREET}\\b\\.?(?:,? (?:Apt|Unit|Suite|Flat|#) ?[\\w-]+)?(?:,? [\\p{Lu}][\\p{L} ]+,? [A-Z]{2} \\d{5}(?:-\\d{4})?)?`, 'gu'), () => true, false],
];
// [/guide:rules]
// A name after a greeting, a sign-off, a title or a family word. Often right, not always.
const NAME = '[\\p{Lu}][\\p{L}\\p{M}\'’-]+(?: [\\p{Lu}][\\p{L}\\p{M}\'’-]+){0,2}';
const NAME_HINT = new RegExp(`(?<=\\b(?:Hi|Hello|Dear|Mr\\.?|Mrs\\.?|Ms\\.?|Dr\\.?|[Ww]ife|[Hh]usband|[Ss]on|[Dd]aughter|[Bb]oss|[Pp]artner|[Cc]olleague|[Nn]ame is|I am|I'm|[Rr]egards,|[Tt]hanks,|[Tt]hank you,|[Bb]est,|[Ss]incerely,)\\s+)${NAME}`, 'gu');
const NOT_NAMES = new Set('There Team All Sir Madam Customer Everyone Not Still Very Sorry Happy Your Our The This I We You It My And But Please Can Could'.split(' '));
const COMMON = new Set('I The A An It We You Your Our My He She They This That These Those And But Or If When Where What Who Why How Hello Hi Dear Hey Please Thank Thanks Best Regards Sincerely Can Could Would Will Do Did Does Is Are Was Were Has Have Had Not No Yes Also As At In On For From To Of So Then There Here After Before Since Because January February March April May June July August September October November December Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec Monday Tuesday Wednesday Thursday Friday Saturday Sunday Mondays Tuesdays Wednesdays Thursdays Fridays Saturdays Sundays Mon Tue Wed Thu Fri Sat Sun Stripe Visa Mastercard Amex USD Invoice Payment Refund Order Amount Date Customer Name Email Paid Failed Status Description Created UTC ID OK PM AM US Subject Re Fwd Somebody Someone Nobody Nothing Something Everything Everyone Anyone Today Tomorrow Yesterday Card Bank Price Delivery Plan Work Website Checkout Card Money Service Repair Visit'.split(' '));
const TELLING = /\b(?:wife|husband|son|daughter|mother|father|baby|pregnan\w*|hospital|surgery|doctor|ill|illness|sick|cancer|allerg\w*|divorc\w*|funeral|died|disab\w*|lawyer|police|arrest\w*|bankrupt\w*|church|mosque|temple|gate code|door code|alarm code|key is under|holiday|vacation|away until)\b/gi;

/** mask(text, {names, memory}) -> {text, parts, key, look}
 *  memory: pass the same newMemory() to several calls, and one person keeps one tag in all of them.
 *  parts: the whole text in order, [{t: original, tag?: '[EMAIL 1]', kind?, sure?}]
 *  key: [[tag, original]] to put the details back. Never paste the key anywhere.
 *  look: [{why, t}] what is still in the text and may give somebody away. */
export const newMemory = () => ({tags: new Map(), counts: {}, key: []});
export function mask(input, {names = [], memory = newMemory()} = {}) {
  const text = String(input), hits = [];
  const add = (kind, i, t, sure) => { const j = i + t.length; if (t.trim() && !hits.some(h => i < h.j && j > h.i)) hits.push({kind, i, j, t, sure}); };
  const list = [...new Set(names.map(n => n.trim()).filter(n => n.length > 1))].sort((a, b) => b.length - a.length);
  for (const [kind, re, test, sure = true] of RULES) for (const m of text.matchAll(re)) if (!test || test(m[0])) add(kind, m.index, m[0], sure);
  for (const n of list) for (const m of text.matchAll(word(safe(n).replace(/\s+/g, '\\s+')))) add('NAME', m.index, m[0], true);
  // Also each part of a full name, when it starts with a capital: "Lopez" from "Maria Lopez".
  for (const n of list) for (const p of n.split(/\s+/).filter(p => p.length > 2)) for (const m of text.matchAll(word(safe(p)))) if (/^\p{Lu}/u.test(m[0])) add('NAME', m.index, m[0], true);
  for (const m of text.matchAll(NAME_HINT)) if (!NOT_NAMES.has(m[0].split(' ')[0])) add('NAME', m.index, m[0], false);
  hits.sort((a, b) => a.i - b.i);
  const {tags, counts, key} = memory, parts = []; let at = 0;
  // "Lopez" and "Maria Lopez" get the same tag, so that an AI can still tell people apart.
  const who = h => { const s = h.t.toLowerCase().replace(/\s+/g, ' '); if (h.kind !== 'NAME') return `${h.kind}:${s.replace(/[ .-]/g, '')}`; const full = list.filter(n => n.toLowerCase().split(/\s+/).includes(s) || n.toLowerCase() === s); return `NAME:${full.length === 1 ? full[0].toLowerCase() : s}`; };
  for (const h of hits) {
    const id = who(h); if (!tags.has(id)) { counts[h.kind] = (counts[h.kind] ?? 0) + 1; tags.set(id, `[${h.kind} ${counts[h.kind]}]`); key.push([tags.get(id), h.t]); }
    else if (h.kind === 'NAME') { const k = key.find(k => k[0] === tags.get(id)); if (h.t.length > k[1].length) k[1] = h.t; }
    if (h.i > at) parts.push({t: text.slice(at, h.i)}); parts.push({t: h.t, tag: tags.get(id), kind: h.kind, sure: h.sure}); at = h.j;
  }
  if (at < text.length) parts.push({t: text.slice(at)});
  const out = parts.map(p => p.tag ?? p.t).join(''), look = [], seen = new Set(), note = (why, t) => { const k = why + t.toLowerCase(); if (!seen.has(k)) { seen.add(k); look.push({why, t}); } };
  const left = parts.filter(p => !p.tag).map(p => p.t).join(' \u0000 ');
  for (const m of left.matchAll(TELLING)) note('private', m[0]);
  for (const m of left.matchAll(/(?<=[\p{L}\d,;:'’)] )\p{Lu}[\p{L}\p{M}'’-]+(?: \p{Lu}[\p{L}\p{M}'’-]+)*/gu)) if (!m[0].split(' ').every(w => COMMON.has(w))) note('name', m[0]);
  // A word that starts a sentence and does what people do: "Karin was home".
  for (const m of left.matchAll(/(?:^|[.!?\n]\s*)(\p{Lu}\p{Ll}{2,}) (?:was|is|has|had|said|says|called|wrote|paid|wants|came|asked|told|lives|works|knows|needs|thinks|likes|will)\b/gu)) if (!COMMON.has(m[1])) note('name', m[1]);
  const amounts = [...left.matchAll(/[$€£]\s?\d[\d,]*(?:\.\d+)?/g)].length, dates = [...left.matchAll(/\b\d{4}-\d{2}-\d{2}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}\b/g)].length;
  if (amounts && dates) note('pair', 'an exact amount together with a date');
  for (const m of left.matchAll(/(?<![\d$€£.,-])\d{4,10}(?!\d|[.,-]\d)/g)) if (!/^(19|20)\d\d$/.test(m[0])) note('number', m[0]);
  return {text: out, parts, key, look};
}
/** Puts the details back into an answer. */
export const unmask = (text, key) => [...key].sort((a, b) => b[0].length - a[0].length).reduce((t, [tag, real]) => t.replaceAll(tag, real), String(text));
