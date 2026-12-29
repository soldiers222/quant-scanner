// 底层(只模拟记账,不下单),各币独立,每币占本金 1/11:
//   顺势:看7/14/28天涨跌方向,涨做多跌做空,按波动率定大小,每天0点(UTC,北京8点)调一次
//   4小时信号:线性和树模型的平均,只做预测最强的2%,持有4小时
// 特征与 cloud/swing/swing.py 的 live() 逐项一致。小时K线来自币安现货,成交价按 Coinbase 当时买一/卖一。
export const SW = { taker: 0.00045, target: 0.4 };
const HR = 3600, NS = [1, 4, 12, 24, 72, 168, 336, 672];
const mean = (a, i, n) => { let s = 0; for (let k = i - n + 1; k <= i; k++) s += a[k]; return s / n; };
const clip = (x) => Math.fround(Math.max(-8, Math.min(8, x)));
const one = (b) => {                                   // b: 小时K线 [开盘秒,开,高,低,收,量,主动买量],至少721根连续
  const i = b.length - 1; if (i < 720 || b[i][0] - b[i - 720][0] !== 720 * HR) return null;
  const lc = b.map((k) => Math.log(k[4])), pk = b.map((k) => Math.log(k[2] / k[3]) ** 2 / (4 * Math.LN2)), r2 = lc.map((x, k) => (k ? (x - lc[k - 1]) ** 2 : 0)), v = b.map((k) => k[5]), tb = b.map((k) => k[6]);
  const sg = Math.sqrt(mean(pk, i, 168)) + 1e-4, R = {}, X = []; for (const n of NS) { R[n] = lc[i] - lc[i - n]; X.push(R[n] / sg / Math.sqrt(n)); }
  for (const n of [24, 168]) { const m = mean(lc, i, n); let q = 0; for (let k = i - n + 1; k <= i; k++) q += (lc[k] - m) ** 2; X.push((lc[i] - m) / Math.sqrt(Math.max(q / n, 1e-10))); }
  for (const n of [4, 24, 168]) { const V = mean(v, i, n); X.push((2 * mean(tb, i, n) - V) / (V + 1e-9)); }
  let hi = 0, lo = Infinity; for (let k = i - 479; k <= i; k++) { hi = Math.max(hi, b[k][2]); lo = Math.min(lo, b[k][3]); }
  X.push(Math.log(mean(v, i, 24) / (mean(v, i, 720) + 1e-9) + 1e-9), Math.log(Math.sqrt(mean(r2, i, 24)) / sg + 1e-9), Math.log(Math.sqrt(mean(r2, i, 720)) / sg + 1e-9), (Math.log(hi) - lc[i]) / sg / 20, (lc[i] - Math.log(lo)) / sg / 20);
  const ann = Math.sqrt(mean(r2, i, 720)) * Math.sqrt(8760); return { R, sg, X, t: b[i][0], tgt: (Math.sign(R[168]) + Math.sign(R[336]) + Math.sign(R[672])) / 3 * Math.min(1, SW.target / ann), size: Math.min(1, SW.target / ann) };
};
export function compute(bars, m) {                     // → { 币: {P, tgt} }
  const F = {}; for (const c of m.coins) F[c] = one(bars[c] || []); if (!F.BTC) return null; const t = F.BTC.t, ok = m.coins.filter((c) => F[c]?.t === t), h = (t % 86400) / 86400 * 2 * Math.PI, out = {}, N = m.coins.length;
  const rank = {}; for (const n of [24, 168]) { const s = m.coins.map((c, j) => [ok.includes(c) ? F[c].R[n] : -9, j]).sort((a, b) => a[0] - b[0] || a[1] - b[1]); rank[n] = Object.fromEntries(s.map(([, j], k) => [m.coins[j], (k / (N - 1) - 0.5) * 2])); }
  for (const c of ok) {
    const f = F[c], X = [...f.X, ...[4, 24, 168].map((n) => F.BTC.R[n] / F.BTC.sg / Math.sqrt(n)), rank[24][c], rank[168][c], Math.sin(h), Math.cos(h)].map(clip);
    let l = m.b[X.length]; for (let k = 0; k < X.length; k++) l += (X[k] - m.mu[k]) / m.sd[k] * m.b[k]; let y = m.base; for (const T of m.trees) { let n = T[0]; while (n.length > 1) n = T[X[n[0]] <= n[1] ? n[2] : n[3]]; y += n[0]; }
    out[c] = { P: (l * m.al + y * m.at) / 2, tgt: f.tgt, size: f.size, X };
  } return { t, out };
}
// 目标波动:用最近60天"按同样规则做顺势"的日收益算波动,把总仓位调到年化15%,最多1倍(不加杠杆)、最少0.25倍。
// bars: 每币至少 722+61*24 根小时线,最后一根收在UTC 0点。与 cloud/ext/vt.py 的 "60天 目标15% 上限1倍" 同口径(不含资金费率)
const SLIP = { BTC: 0.1, ETH: 0.2, SOL: 0.5, XRP: 1, BNB: 1 };
export function volMult(bars, coins, win = 60, target = 0.15) {
  const n = Math.min(...coins.map((c) => bars[c]?.length || 0)), K = coins.length; if (n < 722 + win * 24 + 24) return null; const B = Object.fromEntries(coins.map((c) => [c, bars[c].slice(-n)]));
  const end = n - 1; if ((B[coins[0]][end][0] + HR) % 86400 !== 0 || coins.some((c) => B[c][end][0] !== B[coins[0]][end][0])) return null; const S = []; for (let d = win + 1; d >= 1; d--) { const e = end - d * 24; S.push([e, coins.map((c) => (e >= 721 ? one(B[c].slice(e - 721, e + 1))?.tgt : 0) || 0)]); }
  const r = []; for (let i = 1; i < S.length; i++) { const [e, s] = S[i]; let x = 0; coins.forEach((c, j) => { const a = B[c][e + 1][1], b = e + 25 <= end ? B[c][e + 25][1] : B[c][end][4]; x += (s[j] * (b / a - 1) - Math.abs(s[j] - S[i - 1][1][j]) * (4.5 + (SLIP[c] ?? 2.5)) / 1e4) / K; }); r.push(x); }
  const m = r.reduce((a, x) => a + x, 0) / r.length, vol = Math.sqrt(r.reduce((a, x) => a + (x - m) ** 2, 0) / r.length * 365); return { k: Math.min(1, Math.max(0.25, target / Math.max(vol, 0.02))), vol, n: r.length };
}
// 币间费率:最近7天资金费率最低的几个做多、最高的几个做空(11个币时各3个)。口径与 cloud/ext/carry.py 一致
export function carrySign(f) { const s = Object.entries(f).filter(([, x]) => Number.isFinite(x)).sort((a, b) => a[1] - b[1]), n = s.length; return Object.fromEntries(s.map(([c], k) => { const r = k / Math.max(n - 1, 1) - 0.5; return [c, r > 0.25 ? -1 : r < -0.25 ? 1 : 0]; })); }
// 回撤线(只用于"顺势+目标波动"模拟账):最近180天从高点回落 ≥14% 提醒,≥18% 标记停用、等人工复查。只改标记,不改仓位和记账。
// 两条线来自 cloud/ext/ten.py 的蒙特卡洛:正常情况下180天最大回撤 95%/99% 分位是 14.2%/17.8%
export const DD = { warn: 14, stop: 18, win: 180 };
export function guard(T, day, c = DD) {
  let e = 0, pk = 0; for (const [, x] of T.days.slice(1).slice(-c.win)) { e += x; pk = Math.max(pk, e); } const dd = +(pk - e).toFixed(4), g = (T.g ||= { warn: null, halt: null }); g.dd = dd; let ev = null;
  if (dd >= c.stop && !g.halt) { g.halt = day; g.warn ||= day; ev = 'halt'; } else if (dd >= c.warn && !g.warn) { g.warn = day; ev = 'warn'; } else if (dd < c.warn / 2 && !g.halt) g.warn = null;   // 回到7%以内才重新计,免得在线附近反复提醒;停用标记不会自动取消
  return { dd, ev, warn: g.warn, halt: g.halt };
}
export function stats(p) {                            // p: 每笔净收益%(时间顺序)。期望值、t值、预期损失、半凯利
  const n = p.length; if (!n) return { n: 0 }; const m = p.reduce((a, x) => a + x, 0) / n, v = n > 1 ? p.reduce((a, x) => a + (x - m) ** 2, 0) / (n - 1) : 0, s = [...p].sort((a, b) => a - b), k = Math.max(1, Math.ceil(n * 0.05));
  return { n, win: p.filter((x) => x > 0).length / n, avg: m, t: v ? m / Math.sqrt(v / n) : 0, es: -s.slice(0, k).reduce((a, x) => a + x, 0) / k, kelly: v ? Math.max(0, 0.5 * (m / 100) / (v / 1e4)) : 0 };
}
export class Swing {
  constructor(st, model, c = SW) { this.s = st; this.m = model; this.c = c; this.q = {}; st.tr ||= { pos: {}, days: [], eq: 0 }; st.trf ||= { pos: {}, days: [], eq: 0 }; st.trv ||= { pos: {}, days: [], eq: 0 }; st.trc ||= { pos: {}, days: [], eq: 0 }; st.trk ||= { pos: {}, days: [], eq: 0 }; st.sig ||= { pos: {}, closed: [], sum: { n: 0, w: 0, x: 0, xx: 0 } }; st.done ||= 0; st.trDay ||= 0; }
  quote(coin, t, bid, ask) { if (bid && ask) this.q[coin] = { t, bid, ask }; }
  fresh(c, t) { const q = this.q[c]; return q && t - q.t < 60 ? q : null; }
  due(t) { const h = Math.floor(t / HR) * HR; return this.s.done !== h && t - h >= 2; }          // 这个整点还没算过
  // 用刚收完的小时线决策。fund(c,t0,t1) → 这段时间多头要付的资金费率(查不到算0)
  async decide(t, bars, fund = async () => 0) {
    const h = Math.floor(t / HR) * HR, r = compute(bars, this.m); if (!r || r.t !== h - HR) return null; this.s.done = h; this.s.hours = (this.s.hours || 0) + 1; const ev = [];
    if (t - h <= 600) for (const [c, x] of Object.entries(r.out)) {                                 // 晚于10分钟就不开新的4小时单
      if (Math.abs(x.P) <= this.m.th || this.s.sig.pos[c]) continue; const q = this.fresh(c, t); if (!q) continue; const d = Math.sign(x.P);
      this.s.sig.pos[c] = { c, d, t: Math.round(t), until: h + this.m.H * HR, entry: d > 0 ? q.ask : q.bid, p: +(x.P / this.m.th).toFixed(2) }; ev.push({ what: '进场', ...this.s.sig.pos[c] });
    }
    const day = Math.floor(h / 86400); if (this.s.trDay !== day) { const e = await this.rebalance(t, day, r.out, fund); if (e) ev.push(e); } return ev;
  }
  // 一本顺势账调一次仓:先按旧仓位记这段时间的盈亏,再换到新目标
  track(T, t, day, want, F) {
    const w = 1 / this.m.coins.length, first = !T.days.length; let r = 0, cost = 0; const chg = [];
    for (const c of this.m.coins) {
      const q = this.q[c], p = T.pos[c], s0 = p?.s || 0, x = want(c), s1 = x == null ? s0 : +x.toFixed(4); if (!q) continue; const mid = (q.bid + q.ask) / 2;
      if (p) r += w * s0 * (mid / p.px - 1 - (F[c] || 0)); cost += w * Math.abs(s1 - s0) * (this.c.taker + (q.ask - q.bid) / 2 / mid);
      if (Math.sign(s1) !== Math.sign(s0)) chg.push(`${c} ${s1 > 0 ? '转多' : s1 < 0 ? '转空' : '空仓'}`); if (s1) T.pos[c] = { s: s1, px: mid, t: Math.round(t) }; else delete T.pos[c];
    }
    const pct = +((r - cost) * 100).toFixed(4); T.days.push([day, pct]); if (T.days.length > 800) T.days.shift(); T.eq = +(T.eq + pct).toFixed(4); return { pct, first, chg };
  }
  async rebalance(t, day, out, fund) {
    if (Object.keys(out).some((c) => !this.fresh(c, t))) return null;                                   // 报价不全就等下个整点
    const S = this.s, f = {}, F = {}; for (const [c, p] of [...Object.entries(S.tr.pos), ...Object.entries(S.trf.pos), ...Object.entries(S.trv.pos), ...Object.entries(S.trc.pos), ...Object.entries(S.trk.pos)]) f[c] ??= { t: p.t }; await Promise.all(Object.entries(f).map(async ([c, x]) => { F[c] = await fund(c, x.t, t).catch(() => 0) || 0; }));
    // 影子账:稳定币总量4周增长时只做多,减少时只做空。取不到就用3天内的上次结果,再没有就保持原仓
    try { const x = await this.stable?.(day); if (x) S.sc = { day, chg: +x.chg.toFixed(2), last: +x.last.toFixed(2) }; } catch (e) { console.log(`::warning::[稳定币] ${e.message}`); }
    const ok = S.sc && day - S.sc.day <= 3, up = ok && S.sc.chg > 0, a = this.track(S.tr, t, day, (c) => out[c]?.tgt, F);
    const b = ok || S.trf.days.length ? this.track(S.trf, t, day, (c) => (!ok || !out[c] ? null : (out[c].tgt > 0) === up ? out[c].tgt : 0), F) : null;
    // 影子账2:目标波动。算不出就用3天内的上次倍数,再没有就保持原仓
    try { const x = await this.vol?.(t); if (x) S.vk = { day, k: +x.k.toFixed(3), vol: +(x.vol * 100).toFixed(1) }; } catch (e) { console.log(`::warning::[目标波动] ${e.message}`); }
    const vo = S.vk && day - S.vk.day <= 3, v = vo || S.trv.days.length ? this.track(S.trv, t, day, (c) => (!vo || !out[c] ? null : out[c].tgt * S.vk.k), F) : null;
    // 影子账3:目标波动,再加"散户比平时更偏向我们这一边时减半"。两样数据都要有才开始记
    try { const x = await this.crowd?.(t); if (x) S.cw = { day, z: x.z, asof: x.asof }; } catch (e) { console.log(`::warning::[散户多空比] ${e.message}`); }
    const co = vo && S.cw && day - S.cw.day <= 1, half = (c) => co && (S.cw.z[c] ?? 0) * Math.sign(out[c]?.tgt || 0) > 0.5, w = co || S.trc.days.length ? this.track(S.trc, t, day, (c) => (!co || !out[c] ? null : out[c].tgt * S.vk.k * (half(c) ? 0.5 : 1)), F) : null;
    // 影子账4:目标波动 + 1倍币间费率(两部分合并成一个净仓位)。费率取不到就用昨天的,再没有就保持原仓
    try { const x = await this.carry?.(t); if (x) S.cy = { day, f: x }; } catch (e) { console.log(`::warning::[币间费率] ${e.message}`); }
    const yo = vo && S.cy && day - S.cy.day <= 1, g = yo ? carrySign(S.cy.f) : {}, y = yo || S.trk.days.length ? this.track(S.trk, t, day, (c) => (!yo || !out[c] ? null : out[c].tgt * S.vk.k + (g[c] || 0) * out[c].size), F) : null;
    S.trDay = day; return { what: '调仓', y, cy: yo ? { up: this.m.coins.filter((c) => g[c] > 0), dn: this.m.coins.filter((c) => g[c] < 0) } : null, ...a, b, sc: ok ? S.sc : null, v, vk: vo ? S.vk : null, w, cw: co ? { asof: S.cw.asof, half: this.m.coins.filter(half) } : null };
  }
  async tick(t, fund = async () => 0) {               // 4小时到点平仓
    const S = this.s.sig, ev = []; for (const p of Object.values(S.pos)) {
      if (t < p.until || p.busy) continue; const q = this.fresh(p.c, t); if (!q) continue; p.busy = true; const f = await fund(p.c, p.t, t).catch(() => 0) || 0;
      const x = p.d > 0 ? q.bid : q.ask, pct = +((p.d * (x / p.entry - 1 - f) - 2 * this.c.taker) * 100).toFixed(3); delete S.pos[p.c]; const { busy, ...z } = p, r = { ...z, tExit: Math.round(t), exit: x, pct };
      if (t - p.until > 1800) { S.void = (S.void || 0) + 1; ev.push({ what: '作废', ...r }); continue; }     // 断档超过半小时才平的不计成绩
      S.closed.push(r); if (S.closed.length > 400) S.closed.shift(); const u = S.sum; u.n++; u.w += pct > 0 ? 1 : 0; u.x = +(u.x + pct).toFixed(4); u.xx = +(u.xx + pct * pct).toFixed(6); ev.push({ what: '离场', ...r });
    } return ev;
  }
  rep() { const S = this.s.sig.sum, n = S.n, m = n ? S.x / n : 0, v = n > 1 ? (S.xx - n * m * m) / (n - 1) : 0; return { n, win: n ? S.w / n : 0, avg: m, t: v > 0 ? m / Math.sqrt(v / n) : 0 }; }
  trend(T = this.s.tr) { const d = T.days.slice(1).map((x) => x[1]); let e = 0, pk = 0, dd = 0; for (const x of d) { e += x; pk = Math.max(pk, e); dd = Math.max(dd, pk - e); } const s = stats(d); return { n: d.length, total: e, dd, sharpe: s.t && d.length > 1 ? s.t / Math.sqrt(d.length) * Math.sqrt(365) : 0 }; }
}
