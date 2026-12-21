// 回放:用历史5m行情逐根走一遍引擎,看会发哪些信号、按规则结果如何。
// 用法: node cloud/monitor/replay.mjs <目录(m5.json h1.json d1.json regime.json)> [--all]
import fs from 'node:fs';
import { DEFAULTS as cfg, evaluate, shocks, rangeBreak, derivEvents, allow, track } from './engine.mjs';
const dir = process.argv[2], rd = (f) => JSON.parse(fs.readFileSync(`${dir}/${f}`));
const m5 = rd('m5.json'), H = rd('h1.json'), D = rd('d1.json'), G = rd('regime.json');
const bj = (t) => new Date((t + 8 * 3600) * 1000).toISOString().slice(5, 16).replace('T', ' ');
const sent = {}, sigs = [], evs = [], skips = {}; let hist = [], prev = null, gi = -1, open = null;
for (let i = 5; i < m5.length; i++) {
  const k = m5[i], now = k[0] + 300;
  const h1 = H.filter((c) => c[0] + 3600 <= now).slice(-60), d1 = D.filter((c) => c[0] + 86400 <= now).slice(-30);
  while (gi + 1 < G.length && G[gi + 1][0][0] <= now) gi++;
  const g = G[gi], ctx = { regime: g?.[0][1], gateClosed: g?.[0][2], fr: g?.[1]?.[0] ?? 0, dOi1: g?.[1]?.[1] ?? 0 };
  hist.push([now, k[4]]); hist = hist.filter(([t]) => t > now - 15000);
  const win = m5.slice(Math.max(0, i - 11), i + 1), r = evaluate(win, h1, d1, ctx, cfg);
  if (!r.ind) continue;
  if (open) { track(open, k, r.ind.atr, cfg); if (open.done) { open.end = now; open = null; } }
  for (const s of r.skips) skips[s] = (skips[s] || 0) + 1;
  const list = [...shocks(hist, now, k[4], cfg)]; const b = rangeBreak(win, r.ind, cfg); if (b) list.push(b);
  if (!prev || g !== prev.g) { list.push(...derivEvents(ctx, prev, cfg)); prev = { ...ctx, g }; }
  for (const e of list) if (allow(sent, e, now, cfg)) evs.push({ t: now, price: k[4], ...e });
  for (const s of r.setups) if (allow(sent, { type: 'entry', key: `entry:${s.kind}:${s.dir}` }, now, cfg)) { const sig = { t: now, regime: ctx.regime, ...s, taken: !open }; sigs.push(sig); if (!open) open = sig; }
}
const pnl = (s) => s.exit == null ? null : ((s.exit - s.entry) * s.dir * cfg.pointValue - cfg.feePerContract) * s.size;
const days = (m5.at(-1)[0] - m5[0][0]) / 86400;
console.log(`回放 ${days.toFixed(1)} 天,入场信号 ${sigs.length} 个,事件提醒 ${evs.length} 个(${(evs.length / days).toFixed(1)}/天)`);
let tot = 0; for (const s of sigs) { const p = s.taken ? pnl(s) : null; if (p != null) tot += p; console.log(bj(s.t), s.regime, s.kind, s.dir > 0 ? '多' : '空', `入${s.entry} 损${s.stop} 盈${s.tp1}(${s.tpName}) ${s.rr}R ×${s.size}`, s.taken ? `→ ${s.done || '未结束'} ${p?.toFixed(3) ?? ''}` : '→ 已有仓位,不做'); }
console.log('合计(已扣费用) USDC', tot.toFixed(3)); console.log('没做的原因', skips);
if (process.argv.includes('--all')) for (const e of evs) console.log(bj(e.t), Math.round(e.price), e.title);
