// The whole shop with play money: no accounts, no keys. Open http://localhost:4400
import {readFile} from 'node:fs/promises'; import {openBook} from './src/book.mjs'; import {makeSite} from './src/server.mjs'; import {SECRET, playDesk, playMux, playStripe} from './src/standin.mjs';
const site = 'http://localhost:4400', desk = 'http://localhost:4401', lessons = JSON.parse(await readFile(new URL('./lessons.json', import.meta.url), 'utf8'));
const money = playStripe({site, desk}), video = playMux();
const {server} = makeSite({stripe: money.stripe, webhookSecret: SECRET, mux: video.mux, book: openBook(), lessons, site, player: `${desk}/player`, checkoutHost: desk, mail: async (to, subject, text) => console.log(`\nMail to ${to}\n${subject}\n${text}\n`)});
server.listen(4400, '127.0.0.1'); playDesk({...money, check: video.check}).listen(4401, '127.0.0.1', () => console.log(`Your shop:   ${site}\nYour sales:  ${desk}\nBuy a lesson with play money. Mails show up here. Stop with Ctrl+C.`));
