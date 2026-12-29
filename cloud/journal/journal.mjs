// 决策流水账(只记录,不下单,不碰盯盘程序):每个整点、每个币的4小时信号强度(1=门槛),4小时后补上实际结果。
// 用途:①没做的也留记录,事后能查"为什么没做";②看强度和实际结果对不对得上(概率校准);③核对盯盘程序有没有漏单。
import { compute } from '../monitor/swing.mjs';
import { readFile, writeFile } from 'node:fs/promises';
export const HR = 3600, COST = 11, EDGE = [0, 0.25, 0.5, 0.75, 1, 99], KEEP = 24 * 120;
const lab = (k) => (k === 4 ? '超过门槛' : `${EDGE[k]}~${EDGE[k + 1]}`);
export function update(J, m, B, now, live) {            // B: 币 → 已收完的小时K线 [开盘秒,开,高,低,收,量,主动买量]
  if (J.model !== m.trainedTo) J = { model: m.trainedTo, coins: m.coins, start: J.start, done: J.done || J.start - HR, rows: [], sum: EDGE.slice(1).map(() => [0, 0, 0]), miss: [], over: 0 };
  const at = Object.fromEntries(m.coins.map((c) => [c, new Map((B[c] || []).map((k, i) => [k[0], i]))])), px = (c, h) => { const i = at[c].get(h); return i == null ? null : B[c][i][1]; }, lastBar = Math.max(...m.coins.map((c) => B[c]?.at(-1)?.[0] || 0));
  for (let h = J.done + HR; h - HR <= lastBar; h += HR) {                                                   // h=决策整点,用 h-1小时 那根刚收完的K线
    const q = {}; for (const c of m.coins) { const i = at[c].get(h - HR); q[c] = i == null ? [] : B[c].slice(Math.max(0, i - 720), i + 1); }
    const r = compute(q, m); J.done = h; if (!r) { J.gap = (J.gap || 0) + 1; continue; }
    J.rows.push([h, m.coins.map((c) => (r.out[c] ? +(r.out[c].P / m.th).toFixed(2) : null)), null]);
  }
  const trades = [...(live?.closed || []), ...Object.values(live?.pos || {})];
  for (const x of J.rows) {
    if (x[2] || x[0] + 4 * HR > lastBar) continue;                                                        // 4小时后的开盘价还没有
    x[2] = m.coins.map((c) => { const a = px(c, x[0]), b = px(c, x[0] + 4 * HR); return a && b ? Math.round((b / a - 1) * 1e4) : null; });
    m.coins.forEach((c, j) => { const p = x[1][j], y = x[2][j]; if (p == null || y == null) return; const k = Math.min(4, EDGE.findLastIndex((e) => Math.abs(p) >= e)), s = J.sum[k], g = Math.sign(p) * y; s[0]++; s[1] += g > 0 ? 1 : 0; s[2] += g; });
    if (live) m.coins.forEach((c, j) => { if (!(Math.abs(x[1][j] ?? 0) > 1)) return; J.over++; if (!trades.some((z) => z.c === c && z.t >= x[0] - 4 * HR && z.t <= x[0] + 900)) J.miss.push([x[0], c, x[1][j]]); });
  }
  J.rows = J.rows.slice(-KEEP); J.miss = J.miss.slice(-50); const L = J.rows.filter((x) => x[0] > now - 86400), top = L.flatMap((x) => x[1].map((p, j) => [x[0], m.coins[j], p])).filter((x) => x[2] != null).sort((a, b) => Math.abs(b[2]) - Math.abs(a[2]))[0], f = (t) => new Date((t + 28800) * 1000).toISOString().slice(5, 16).replace('T', ' ');
  J.view = { 更新: f(now), 记录小时数: Math.round((J.done - J.start) / HR) + 1, 最近24小时: top ? { 最强: `${top[1]} ${top[2] > 0 ? '做多' : '做空'} 强度${Math.abs(top[2])} (${f(top[0])})`, 超过门槛: L.reduce((n, x) => n + x[1].filter((p) => Math.abs(p ?? 0) > 1).length, 0), 没做的原因: Math.abs(top[2]) <= 1 ? '最强的也没到门槛1' : '见盯盘成交' } : null, '强度对结果(次数、方向对的%、扣费后每次bp)': Object.fromEntries(J.sum.map((s, k) => [lab(k), s[0] ? [s[0], +(s[1] / s[0] * 100).toFixed(1), +(s[2] / s[0] - COST).toFixed(1)] : [0]])), 该做没做: J.miss.map(([h, c, p]) => `${f(h)} ${c} ${p}`) };
  return J;
}
if (process.argv[1]?.endsWith('journal.mjs')) {
  const rd = async (p, d) => { try { return JSON.parse(await readFile(p, 'utf8')); } catch (e) { if (d === undefined || e.code !== 'ENOENT') throw e; return d; } }, m = await rd('data/swing-model.json'), B = {}, now = Date.now();
  for (const c of m.coins) for (let n = 0; ; n++) { try { const r = await fetch(`https://data-api.binance.vision/api/v3/klines?symbol=${c}USDT&interval=1h&limit=1000`); if (!r.ok) throw new Error(`HTTP ${r.status}`); B[c] = (await r.json()).filter((k) => k[6] < now).map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]); break; } catch (e) { if (n === 3) throw e; await new Promise((f) => setTimeout(f, 3000 * (n + 1))); } }
  const live = (await rd('data/monitor.json', {})).sw?.sig || null, J = update(await rd('data/journal.json', { start: Date.UTC(2026, 11, 23, 9) / 1000 }), m, B, now / 1000, live);
  if (J.miss.length) console.log(`::warning::4小时信号该做没做 ${J.miss.length} 次`); console.log(JSON.stringify(J.view)); await writeFile('data/journal.json', JSON.stringify(J));
}
