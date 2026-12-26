// 4小时突破(模拟记账):收盘突破此前60根4h(约10天)的高/低点就顺势进场,每涨1R加一次仓,跟踪止损离场。
// 纯计算,逐根5m推进;实时监控(run.mjs)和回放共用。K线格式 [开盘秒,开,高,低,收,量]。
export const BO = { n: 60, atrN: 14, stopAtr: 2, trailAtr: 3, legs: [3, 3, 2, 2], pv: 0.0001, fee: 0.00045, slip: 0.0002 };
const r1 = (x) => Math.round(x * 10) / 10;
export function to4h(h1) {           // 只返回凑满4根1h的4h K线
  const m = new Map();
  for (const k of h1) { const b = Math.floor(k[0] / 14400) * 14400, x = m.get(b); if (!x) m.set(b, [b, k[1], k[2], k[3], k[4], 1]); else { x[2] = Math.max(x[2], k[2]); x[3] = Math.min(x[3], k[3]); x[4] = k[4]; x[5]++; } }
  return [...m.values()].filter((x) => x[5] === 4).sort((a, b) => a[0] - b[0]);
}
export function atr(h4, n = BO.atrN) {
  let s = 0; for (let i = h4.length - n; i < h4.length; i++) s += Math.max(h4[i][2] - h4[i][3], Math.abs(h4[i][2] - h4[i - 1][4]), Math.abs(h4[i][3] - h4[i - 1][4]));
  return s / n;
}
export function channel(h4, n = BO.n) { const w = h4.slice(-n); return { hi: Math.max(...w.map((k) => k[2])), lo: Math.min(...w.map((k) => k[3])) }; }
const qty = (p) => p.legs.reduce((s, l) => s + l.q, 0), cost = (p) => p.legs.reduce((s, l) => s + l.q * l.p, 0);
export function pnlAt(p, x, c = BO) { return (x * qty(p) - cost(p)) * p.dir * c.pv - (cost(p) + x * qty(p)) * c.pv * c.fee; }
export function view(p, c = BO) {
  const q = qty(p), next = c.legs[p.legs.length];
  return { dir: p.dir, qty: q, avg: r1(cost(p) / q), entry: p.entry, stop: r1(p.stop), R: r1(p.R), riskUsd: +Math.max(0, -pnlAt(p, p.stop - p.dir * p.stop * c.slip, c)).toFixed(3), nextAdd: next ? { price: r1(p.entry + p.dir * p.legs.length * p.R), qty: next } : null };
}
// 推进一根5m。h4 = 截至这根5m收盘时已收完的4h K线。S = { pos, closed:[] },返回事件列表
// gate(方向)=false 时不进场,只记一条"跳过"(影子账用;主账不传)
export function step(S, k, h4, c = BO, gate = null) {
  const ev = [], [t0, o, h, l, cl] = k, end = t0 + 300; let p = S.pos;
  if (p) {
    const d = p.dir, worst = d > 0 ? l : h, best = d > 0 ? h : l;
    if ((worst - p.stop) * d <= 0) {
      let x = (o - p.stop) * d < 0 ? o : p.stop; x -= d * x * c.slip;
      const pnl = pnlAt(p, x, c), tr = { t: p.t, tExit: end, dir: d, entry: p.entry, qty: qty(p), exit: r1(x), pnl: +pnl.toFixed(4), R: +(pnl / (p.R * c.legs[0] * c.pv)).toFixed(2) };
      S.closed.push(tr); S.pos = p = null; ev.push({ what: '离场', ...tr });
    } else {
      if ((best - p.best) * d > 0) p.best = best;
      while (p.legs.length < c.legs.length && (p.best - (p.entry + d * p.legs.length * p.R)) * d >= 0) {
        const i = p.legs.length, px = p.entry + d * i * p.R; p.legs.push({ p: r1(px), q: c.legs[i], t: end });
        const ns = px - d * p.R; if ((ns - p.stop) * d > 0) p.stop = ns; ev.push({ what: '加仓', price: r1(px), add: c.legs[i], ...view(p, c) });
      }
    }
  }
  if (end % 14400 === 0 && h4.length > c.n + c.atrN && h4.at(-1)[0] + 14400 === end) {
    const a = atr(h4);
    if (p) { const ns = p.best - p.dir * c.trailAtr * a; if ((ns - p.stop) * p.dir > 0) p.stop = ns; }
    else { const ch = channel(h4.slice(0, -1)), d = cl > ch.hi ? 1 : cl < ch.lo ? -1 : 0;
      if (d && gate && !gate(d)) ev.push({ what: '跳过', t: end, dir: d, entry: cl });
      else if (d) { S.pos = p = { t: end, dir: d, entry: cl, R: c.stopAtr * a, stop: cl - d * c.stopAtr * a, best: cl, legs: [{ p: cl, q: c.legs[0], t: end }] }; ev.push({ what: '入场', level: r1(d > 0 ? ch.hi : ch.lo), ...view(p, c) }); } }
  }
  return ev;
}
