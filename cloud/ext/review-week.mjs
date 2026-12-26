// 复盘最近8天:用线上同一份代码逐小时重算 4小时信号、顺势目标,对照之后的实际涨跌;另查插针离触发还差多少。只读公开行情,不下单。
import fs from 'node:fs'; import { compute } from '../monitor/swing.mjs';
const M = JSON.parse(fs.readFileSync('data/swing-model.json')), C = M.coins, U = 'https://data-api.binance.vision/api/v3/klines', HR = 3600, now = Math.floor(Date.now() / 3.6e6) * HR, t0 = Date.UTC(2026, 11, 18) / 1000, B = {}, wick = {};
const get = async (q) => { for (let i = 0; i < 4; i++) { try { const r = await fetch(`${U}?${q}`); if (r.ok) return await r.json(); } catch {} await new Promise((s) => setTimeout(s, 1500)); } throw new Error(q); };
const P = (k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]];
await Promise.all(C.map(async (c) => {
  B[c] = (await get(`symbol=${c}USDT&interval=1h&limit=1000`)).map(P); let s = t0 * 1000, a = [];
  while (s < now * 1000) { const k = (await get(`symbol=${c}USDT&interval=1m&limit=1000&startTime=${s}`)).map(P); if (!k.length) break; a.push(...k); s = k.at(-1)[0] * 1000 + 60000; }
  let w = [0, 0]; for (let i = 11; i < a.length; i++) { const lo = Math.min(...a.slice(i - 4, i + 1).map((k) => k[3])), m = a.slice(i - 10, i - 5).reduce((x, k) => x + k[4], 0) / 5, d = (lo / m - 1) * 100; if (d < w[0]) w = [+d.toFixed(2), a[i][0]]; } wick[c] = w;
}));
const rows = []; for (let h = t0; h <= now - HR; h += HR) {
  const b = Object.fromEntries(C.map((c) => [c, B[c].filter((k) => k[0] <= h).slice(-721)])), r = compute(b, M); if (!r || r.t !== h) continue;
  for (const c of C) { const i = B[c].findIndex((k) => k[0] === h), x = r.out[c]; if (!x) continue; const o = B[c][i + 1]?.[1], e = B[c][i + 5]?.[1], e24 = B[c][i + 25]?.[1]; rows.push([h + HR, c, +(x.P / M.th).toFixed(3), +x.tgt.toFixed(3), e && o ? +((e / o - 1) * 100).toFixed(3) : null, e24 && o ? +((e24 / o - 1) * 100).toFixed(3) : null]); }
}
fs.writeFileSync('data/review-week.json', JSON.stringify({ time: new Date().toISOString(), 列: ['决策时刻', '币', '预测/门槛', '顺势目标', '之后4小时%', '之后24小时%'], wick, last: Object.fromEntries(C.map((c) => [c, B[c].at(-1)])), btc: B.BTC.slice(-200), rows })); console.log(rows.length, wick);
