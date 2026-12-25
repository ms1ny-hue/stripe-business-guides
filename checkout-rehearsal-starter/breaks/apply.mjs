// Puts one mistake from catalog.json into the copy of the shop inside the build. "none" changes nothing.
import {readFileSync, writeFileSync} from 'node:fs';
export function change(text, b) { const n = text.split(b.find).length - 1; if (n !== 1) throw new Error(`"${b.id}" should match once, not ${n} times`); return text.replace(b.find, () => b.replace); }
if (process.argv[1]?.endsWith('apply.mjs')) {
  const id = process.argv[2] ?? 'none';
  if (id !== 'none') { const b = JSON.parse(readFileSync(new URL('catalog.json', import.meta.url))).find(x => x.id === id); if (!b) throw new Error(`No break called ${id}`); writeFileSync(b.file, change(readFileSync(b.file, 'utf8'), b)); console.log(`changed ${b.file}: ${id}`); }
}
