import {rehearse} from './steps.mjs';
const {SHOP: shop, BANK: bank, ADMIN_TOKEN: admin, PRICE} = process.env, start = performance.now();
const out = await rehearse({shop, bank, admin, price: Number(PRICE)}, s => console.log(`${s.ok ? 'ok    ' : 'FAILED'}  ${s.title}${s.why ? `. ${s.why}` : ''}`));
const bad = out.filter(s => !s.ok).length; console.log(bad ? `\n${bad} of ${out.length} went wrong. This version stays here.` : `\nAll ${out.length} went well, in ${((performance.now() - start) / 1000).toFixed(1)} seconds.`);
if (process.env.SHOW_RESULT) console.log(`RESULT ${JSON.stringify(out)}`); process.exit(bad ? 1 : 0);
