// Masks a table. You decide per column: 'name' (one tag per person), 'clean' (free text: hide what the rules find), 'remove', 'keep'.
import {mask, newMemory} from './mask.mjs';
export function guessAction(head) {
  const h = head.toLowerCase();
  if (/e-?mail|phone|address|street|city|postal|zip|\bip\b|fingerprint|last ?4|card (id|exp|name)|birth/.test(h)) return 'remove';
  if (/name/.test(h) && !/product|plan|bank|company name on/.test(h)) return 'name';
  if (/\bid\b|_id$|^id|statement descriptor|metadata/.test(h)) return 'remove';
  if (/descri|note|memo|comment|message|reason text|subject/.test(h)) return 'clean';
  return 'keep';
}
/** {head, rows, actions} -> {head, rows, key, look: [{row, why, t}], hidden} */
export function maskTable({head, rows, actions}) {
  const memory = newMemory(), keep = head.filter(h => actions[h] !== 'remove'), nameCols = head.filter(h => actions[h] === 'name'), look = []; let hidden = 0;
  const out = rows.map((r, i) => {
    const names = nameCols.map(h => r[h]).filter(n => n && n.length > 1), o = {};
    for (const h of keep) {
      const v = r[h] ?? '';
      if (actions[h] === 'name') {
        const id = `NAME:${v.toLowerCase().replace(/\s+/g, ' ')}`; if (!v) { o[h] = ''; continue; }
        if (!memory.tags.has(id)) { memory.counts.NAME = (memory.counts.NAME ?? 0) + 1; memory.tags.set(id, `[NAME ${memory.counts.NAME}]`); memory.key.push([memory.tags.get(id), v]); }
        o[h] = memory.tags.get(id); hidden++;
      } else if (actions[h] === 'clean') { const m = mask(v, {names, memory}); o[h] = m.text; hidden += m.parts.filter(p => p.tag).length; for (const l of m.look) look.push({row: i + 1, ...l}); } else o[h] = v;
    }
    return o;
  });
  return {head: keep, rows: out, key: memory.key, look, hidden};
}
