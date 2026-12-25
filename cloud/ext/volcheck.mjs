// 核对:线上代码算出的目标波动倍数,和研究的一致吗(data/plat.json 的"倍数对照")
import fs from 'node:fs'; import { volMult } from '../monitor/swing.mjs';
const C = JSON.parse(fs.readFileSync('data/swing-model.json')).coins, R = JSON.parse(fs.readFileSync('data/plat.json'))['倍数对照'], keys = Object.keys(R).map(Number).filter((_, i) => i % 8 === 7), need = 722 + 62 * 24, B = {}, end0 = Math.max(...keys);
for (const c of C) { let end = end0 * 1000 - 1, a = []; while (a.length < need + 40 * 24) { const k = await (await fetch(`https://data-api.binance.vision/api/v3/klines?symbol=${c}USDT&interval=1h&limit=1000&endTime=${end}`)).json(); if (!k.length) break; a = [...k, ...a]; end = k[0][0] - 1; } B[c] = a.map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]); }
const out = {}; for (const d of keys) { const r = volMult(Object.fromEntries(C.map((c) => [c, B[c].filter((k) => k[0] < d).slice(-need)])), C); out[new Date(d * 1000).toISOString().slice(0, 10)] = { 线上: r && +r.k.toFixed(3), 研究: R[d], 年化波动: r && +(r.vol * 100).toFixed(1) }; }
fs.writeFileSync('data/ext-volcheck.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out));
