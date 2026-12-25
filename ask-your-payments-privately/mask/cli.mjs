// node mask/cli.mjs file.txt --names "Maria Lopez,Tom Becker"   Prints the masked text, then what to look at yourself.
import {readFileSync} from 'node:fs';
import {mask} from './mask.mjs';
const [file, flag, names = ''] = process.argv.slice(2);
if (!file) { console.error('node mask/cli.mjs file.txt --names "Full Name,Other Name"'); process.exit(1); }
const r = mask(readFileSync(file, 'utf8'), {names: flag === '--names' ? names.split(',') : []});
console.log(r.text);
console.error(`\nMasked: ${r.parts.filter(p => p.tag).length}. Look at these yourself:`);
for (const p of r.parts.filter(p => p.sure === false)) console.error(`  not sure: ${p.t}`);
for (const l of r.look) console.error(`  still there (${l.why}): ${l.t}`);
