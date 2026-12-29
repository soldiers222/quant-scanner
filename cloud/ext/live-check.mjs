// 用正式盯盘的同一段代码和同一个模型,重算最近每个整点的4小时信号强度,确认"一直没信号"是行情原因还是程序问题。只读。
import { compute } from '../monitor/swing.mjs';
import { readFile, writeFile } from 'node:fs/promises';
const m = JSON.parse(await readFile('data/swing-model.json', 'utf8')), t0 = Date.UTC(2026, 11, 23, 8) / 1000, B = {};
for (const c of m.coins) { const r = await fetch(`https://data-api.binance.vision/api/v3/klines?symbol=${c}USDT&interval=1h&limit=1000`); B[c] = (await r.json()).filter((k) => k[6] < Date.now()).map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]); }
const n = B.BTC.length, O = []; for (let i = 730; i < n; i++) { const t = B.BTC[i][0], q = {}; for (const c of m.coins) { const k = B[c].findIndex((x) => x[0] === t); q[c] = B[c].slice(Math.max(0, k - 720), k + 1); } const r = compute(q, m); if (!r) continue; const a = Object.entries(r.out).map(([c, x]) => [c, +(x.P / m.th).toFixed(2)]).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])); O.push([t + 3600, ...a[0]]); }
const L = O.filter((x) => x[0] >= t0), hit = O.filter((x) => Math.abs(x[2]) > 1), f = (t) => new Date((t + 28800) * 1000).toISOString().slice(5, 16), top = [...L].sort((a, b) => Math.abs(b[2]) - Math.abs(a[2])).slice(0, 6).map((x) => [f(x[0]), x[1], x[2]]);
const R = { 检查小时数: L.length, 模拟开始后超过门槛次数: L.filter((x) => Math.abs(x[2]) > 1).length, 模拟开始后最强: top, 之前同样算法超过门槛: hit.filter((x) => x[0] < t0).map((x) => [f(x[0]), x[1], x[2]]).slice(-10), 之前小时数: O.length - L.length }; console.log(JSON.stringify(R)); await writeFile('data/live-check.json', JSON.stringify(R, null, 1));
