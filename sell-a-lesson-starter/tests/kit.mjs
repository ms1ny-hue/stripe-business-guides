// One shop on a free port, with stand-ins, and a browser that keeps its cookie.
import {openBook} from '../src/book.mjs'; import {makeSite} from '../src/server.mjs'; import {SECRET, playMux, playStripe} from '../src/standin.mjs';
export const LESSONS = [{id: 'sauce', title: 'Sauce', teacher: 'R', about: 'a', price: 1900, minutes: 4, taste: 20, playbackId: 'ID1'}, {id: 'chords', title: 'Chords', teacher: 'T', about: 'b', price: 2900, minutes: 100, taste: 20, playbackId: 'ID2'}];
export async function shop({mail, change} = {}) {
  const mails = [], book = openBook(), video = playMux(), port = await new Promise(d => { const s = makePort(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => d(p)); }); }), site = `http://127.0.0.1:${port}`, money = playStripe({site}); change?.(money.stripe);
  const made = makeSite({stripe: money.stripe, webhookSecret: SECRET, mux: video.mux, book, lessons: LESSONS, site, mail: mail ?? (async (to, subject, text) => { mails.push({to, subject, text}); })});
  await new Promise(d => made.server.listen(port, '127.0.0.1', () => d(0)));
  const browser = () => { let me = ''; const go = async (path, data, headers = {}) => { const r = await fetch(path.startsWith('http') ? path : site + path, {redirect: 'manual', method: data ? 'POST' : 'GET', body: data && new URLSearchParams(data), headers: {...(me && {cookie: me}), ...(data && {origin: site}), ...headers}}); const c = r.headers.get('set-cookie'); if (c) me = c.split(';')[0]; return {status: r.status, to: r.headers.get('location'), text: await r.text(), cookie: c, headers: r.headers}; }; return {go, get me() { return me; }}; };
  const buy = async (b, lesson = 'sauce') => { const r = await b.go('/buy', {lesson}); return new URL(r.to).searchParams.get('sale'); };
  const pass = text => new URL(text.match(/iframe src="([^"]+)"/)[1].replaceAll('&amp;', '&')).searchParams.get('playback-token');
  return {...money, ...made, book, mails, video, site, browser, buy, pass, close: () => { made.server.closeAllConnections(); made.server.close(); book.close(); }};
}
import {createServer as makePort} from 'node:net';
