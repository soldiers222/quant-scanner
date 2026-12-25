// 前视检查用:线上代码只拿过去722根小时线算特征,抽样写到 /tmp,给研究代码比对
import fs from 'node:fs'; import { compute } from '../monitor/swing.mjs';
const m = JSON.parse(fs.readFileSync('data/swing-model.json')), B = {}, need = 200 * 24 + 722;
for (const c of m.coins) { let end = Date.now(), a = []; while (a.length < need) { const k = await (await fetch(`https://data-api.binance.vision/api/v3/klines?symbol=${c}USDT&interval=1h&limit=1000&endTime=${end}`)).json(); if (!k.length) break; a = [...k, ...a]; end = k[0][0] - 1; } B[c] = a.filter((k) => k[6] < Date.now()).slice(-need).map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]); }
const n = Math.min(...m.coins.map((c) => B[c].length)), out = []; for (let e = 722; e <= n - 48; e += 37) { const r = compute(Object.fromEntries(m.coins.map((c) => [c, B[c].slice(e - 722, e)])), m); if (r) for (const [c, x] of Object.entries(r.out)) out.push({ t: r.t, c, X: x.X }); }
fs.writeFileSync('/tmp/js-x.json', JSON.stringify(out)); console.log(out.length);
