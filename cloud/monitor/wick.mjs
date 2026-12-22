// 深针反弹(模拟记账):5分钟内急跌超过 th,从最低点收回20%后,下一分钟买入。规则与 cloud/wick 研究的"宽损"方案一致。
// 纯计算。1分钟K线 [开盘秒,开,高,低,收];价格逐笔喂入,进出场按当时真实买一/卖一记账。
export const WK = { books: [0.06, 0.05], back: [0.2, 0.6], tp: 0.8, sl: 0.5, holdMin: 240, maker: 0.00018, taker: 0.00045, slip: 0.0005 };
const sig = (x) => +x.toPrecision(6);
export function signal(bars, th, c = WK) {        // bars 至少10根,最后一根是刚收完的
  if (bars.length < 10) return null; const b = bars.slice(-10);
  for (let i = 1; i < 10; i++) if (b[i][0] - b[i-1][0] !== 60) return null;
  const pre = (b[0][4] + b[1][4] + b[2][4] + b[3][4] + b[4][4]) / 5, ext = Math.min(...b.slice(5).map((k) => k[3])), D = pre - ext, drop = D / pre, back = (b[9][4] - ext) / D;
  if (!(D > 0) || drop < th || back < c.back[0] || back >= c.back[1]) return null;
  return { pre, ext, D, drop, back };
}
export class Wick {
  constructor(st, coins, c = WK) { this.s = st; st.pos ||= {}; st.closed ||= []; this.c = c; this.b = {}; this.q = {}; this.p = []; for (const x of coins) this.b[x] = []; }
  seed(coin, bars) { this.b[coin] = bars.slice(-15).map((k) => k.slice(0, 5)); }
  tick(coin, t, last, bid, ask) {                 // 返回事件
    const m = Math.floor(t / 60) * 60, ev = this.roll(coin, t); this.q[coin] = { t, last, bid, ask };
    const a = this.b[coin], k = a.at(-1);
    if (k && k[0] === m) { k[2] = Math.max(k[2], last); k[3] = Math.min(k[3], last); k[4] = last; } else a.push([m, last, last, last, last]);
    if (a.length > 20) a.splice(0, a.length - 15);
    return [...ev, ...this.exits(coin, t, last, last, bid || last)];
  }
  roll(coin, t) {                                 // 分钟走完:补空分钟,检查信号
    const a = this.b[coin], k = a.at(-1), m = Math.floor(t / 60) * 60; if (!k || k[0] >= m || k.done) return [];
    if (m - k[0] > 900) { this.b[coin] = []; return []; }
    const ev = [];
    if (m - k[0] === 60) for (const th of this.c.books) { const g = signal(a, th, this.c); if (g) this.p.push({ coin, th, g, m }); }
    for (let x = k[0] + 60; x < m; x += 60) a.push([x, k[4], k[4], k[4], k[4]]);
    k.done = true; return ev;
  }
  // 每分钟走完约0.4秒后调用:把同一分钟触发的币放在一起,跌得最深的优先。每本账同时只持一个(互斥)
  decide(t) {
    const m = Math.floor(t / 60) * 60; if (!this.p.length || t - m < 0.4) return { ev: [], cands: [] };
    const all = this.p.splice(0).filter((x) => x.m === m).sort((a, b) => b.g.drop - a.g.drop), ev = [], cands = [];
    for (const th of this.c.books) for (const x of all.filter((y) => y.th === th)) {
      const q = this.q[x.coin], fresh = q?.ask && t - q.t < 30, e = fresh ? q.ask : this.b[x.coin].at(-1)[4] * (1 + this.c.slip), tp = x.g.ext + this.c.tp * x.g.D, sl = x.g.ext - this.c.sl * x.g.D;
      if (th === this.c.books[0] && fresh && tp > e && e > sl) cands.push({ coin: x.coin, ask: q.ask, tp, sl, drop: x.g.drop });
      const held = Object.keys(this.s.pos).some((k) => k.endsWith(':' + th)), last = Math.max(0, ...Object.entries(this.s.last || {}).filter(([k]) => k.endsWith(':' + th)).map(([, v]) => v));
      if (!held && m - 60 > Math.floor(last / 60) * 60) ev.push(...this.open(`${x.coin}:${th}`, x.coin, th, x.g, t, e, q));
    }
    return { ev, cands };
  }
  open(key, coin, th, g, t, e, q) {
    const tp = g.ext + this.c.tp * g.D, sl = g.ext - this.c.sl * g.D; if (tp <= e || e <= sl) return [];
    const p = this.s.pos[key] = { coin, th, t: Math.round(t), entry: sig(e), tp: sig(tp), sl: sig(sl), drop: +(g.drop * 100).toFixed(2), spread: q?.ask && q?.bid ? +((q.ask / q.bid - 1) * 1e4).toFixed(1) : null };
    return [{ what: '进场', ...p }];
  }
  exits(coin, t, hi, lo, bid, open = null) {
    const ev = []; for (const th of this.c.books) {
      const key = `${coin}:${th}`, p = this.s.pos[key]; if (!p || t <= p.t) continue; let x = null, w, fee = 2 * this.c.taker;
      if (lo <= p.sl) { x = Math.min(bid, p.sl); if (open != null) x = Math.min(open, p.sl) * (1 - this.c.slip); w = '止损'; }
      else if (hi >= p.tp) { x = p.tp; fee = this.c.maker + this.c.taker; w = '止盈'; }
      else if (t - p.t >= this.c.holdMin * 60) { x = bid; w = '到时'; }
      if (x == null) continue;
      const r = { ...p, tExit: Math.round(t), exit: sig(x), how: w, pct: +(((x / p.entry - 1) - fee) * 100).toFixed(3) };
      delete this.s.pos[key]; (this.s.last ||= {})[key] = t; this.s.closed.push(r); if (this.s.closed.length > 500) this.s.closed.shift(); ev.push({ what: w, ...r });
    } return ev;
  }
  catchup(coin, bars) {                            // 断线后用1分钟K线补算持仓
    const ev = []; for (const k of bars) ev.push(...this.exits(coin, k[0] + 60, k[2], k[3], k[4], k[1])); this.seed(coin, bars); return ev;
  }
}
export const sum = (st, th) => { const c = st.closed.filter((x) => x.th === th), n = c.length; return { n, win: c.filter((x) => x.pct > 0).length, total: +c.reduce((a, x) => a + x.pct, 0).toFixed(2), avg: n ? +(c.reduce((a, x) => a + x.pct, 0) / n).toFixed(2) : null }; };
