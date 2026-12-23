// A 短线底层(只模拟记账,不下单):5分钟持有,预测收益高于手续费+滑点才做。
// 特征与 cloud/short/short.py 的 feats() 逐项一致;K线来自币安现货(含主动买量),进出场按 Coinbase 当时真实买一/卖一记账。
// 调度:全系统同时只持一个仓;插针(B)触发时,短线先平仓让位;插针持仓期间短线停开。
export const SK = { taker: 0.00045 };
const NS = [1, 3, 5, 15, 60, 240];
const mean = (a, i, n) => { let s = 0; for (let k = i - n + 1; k <= i; k++) s += a[k]; return s / n; };
const clip = (x) => Math.fround(Math.max(-8, Math.min(8, x)));
export function feats(b, btc) {                       // b: [开盘秒,开,高,低,收,量,主动买量];至少1441根连续;btc 同一分钟的 {1,5,15} 涨跌
  const i = b.length - 1; if (i < 1440 || b[i][0] - b[i - 1440][0] !== 1440 * 60) return null;
  const lc = b.map((k) => Math.log(k[4])), pk = b.map((k) => Math.log(k[2] / k[3]) ** 2 / (4 * Math.LN2)), v = b.map((k) => k[5]), tb = b.map((k) => k[6]);
  const s60 = Math.sqrt(mean(pk, i, 60)) + 1e-5, s1d = Math.sqrt(mean(pk, i, 1440)) + 1e-5, R = {}; for (const n of NS) R[n] = lc[i] - lc[i - n];
  const X = NS.map((n) => R[n] / s60 / Math.sqrt(n));
  for (const n of [60, 240]) { const m = mean(lc, i, n); let q = 0; for (let k = i - n + 1; k <= i; k++) q += (lc[k] - m) ** 2; X.push((lc[i] - m) / Math.sqrt(Math.max(q / n, 1e-12))); }
  for (const n of [1, 5, 15, 60]) { const V = mean(v, i, n); X.push((2 * mean(tb, i, n) - V) / (V + 1e-9)); }
  X.push(Math.log((mean(v, i, 5) + 1e-9) / (mean(v, i, 1440) + 1e-9)), Math.log(Math.sqrt(mean(pk, i, 15) + 1e-12) / s1d), Math.log(s60 / s1d));
  const B = btc || R; for (const n of [1, 5, 15]) X.push(B[n] / s60 / Math.sqrt(n)); X.push((R[15] - B[15]) / s60 / 4);
  const h = (b[i][0] % 86400) / 86400 * 2 * Math.PI; X.push(Math.sin(h), Math.cos(h));
  return { X: X.map(clip), s: s60, R };
}
export function predict(m, X) { let y = m.base; for (const t of m.trees) { let n = t[0]; while (n.length > 1) n = t[X[n[0]] <= n[1] ? n[2] : n[3]]; y += n[0]; } return y; }
export function stats(p) {                            // p: 每笔净收益%(时间顺序)。期望值、t值、预期损失、半凯利
  const n = p.length; if (!n) return { n: 0 }; const m = p.reduce((a, x) => a + x, 0) / n, v = n > 1 ? p.reduce((a, x) => a + (x - m) ** 2, 0) / (n - 1) : 0, s = [...p].sort((a, b) => a - b), k = Math.max(1, Math.ceil(n * 0.05));
  return { n, win: p.filter((x) => x > 0).length / n, avg: m, t: v ? m / Math.sqrt(v / n) : 0, es: -s.slice(0, k).reduce((a, x) => a + x, 0) / k, kelly: v ? Math.max(0, 0.5 * (m / 100) / (v / 1e4)) : 0 };
}
// 一本模拟账。excl=true:全系统只持一仓,并让位给插针(主账);false:各币独立(观察账)
class Book {
  constructor(st, excl, c) { this.s = st; this.excl = excl; this.c = c; st.pos ||= {}; st.closed ||= []; st.sum ||= { n: 0, w: 0, x: 0, xx: 0 }; }
  held(x) { return this.excl ? Object.keys(this.s.pos).length > 0 : !!this.s.pos[x]; }
  enter(list, t, m, H, q) {
    const ev = []; for (const { x, bp } of list) {
      const o = q[x], d = Math.sign(bp); if (this.held(x) || !o || t - o.t > 10) continue;
      this.s.pos[x] = { coin: x, d, t: Math.round(t), until: m + H * 60, entry: d > 0 ? o.ask : o.bid, bp: +bp.toFixed(1), late: +(t - m).toFixed(1) }; ev.push({ what: '进场', ...this.s.pos[x] });
    } return ev;
  }
  tick(t, q) { return Object.values(this.s.pos).flatMap((p) => (t >= p.until ? this.close(p, t, '到时', q) : [])); }
  yield(t, q) { return Object.values(this.s.pos).flatMap((p) => this.close(p, t, '让位给插针', q)); }
  close(p, t, how, q) {
    const o = q[p.coin]; if (!o || t - o.t > 30) { if (t - p.until > 900) { delete this.s.pos[p.coin]; this.s.void = (this.s.void || 0) + 1; } return []; }   // 没有新报价就等;超15分钟作废
    const x = p.d > 0 ? o.bid : o.ask, pct = +((p.d * (x / p.entry - 1) - 2 * this.c.taker) * 100).toFixed(3), r = { ...p, tExit: Math.round(t), exit: x, how, pct }; delete this.s.pos[p.coin];
    if (t - p.until > 60) { this.s.void = (this.s.void || 0) + 1; return [{ what: '作废', ...r }]; }                    // 换轮断档导致平晚了,不计入成绩
    this.s.closed.push(r); if (this.s.closed.length > 300) this.s.closed.shift(); const S = this.s.sum; S.n++; S.w += pct > 0 ? 1 : 0; S.x = +(S.x + pct).toFixed(4); S.xx = +(S.xx + pct * pct).toFixed(6);
    return [{ what: '离场', ...r }];
  }
  since(t0) { return this.s.closed.filter((x) => x.tExit >= t0); }
  report() { const S = this.s.sum, n = S.n; if (!n) return { n: 0 }; const m = S.x / n, v = n > 1 ? (S.xx - n * m * m) / (n - 1) : 0; return { n, win: S.w / n, avg: m, total: S.x, t: v > 0 ? m / Math.sqrt(v / n) : 0 }; }
}
export class Short {
  constructor(st, coins, model, c = SK) { this.s = st; this.coins = coins; this.m = model; this.b = Object.fromEntries(coins.map((x) => [x, []])); this.q = {}; this.main = new Book(st.main ||= {}, true, c); this.obs = new Book(st.obs ||= {}, false, c); }
  quote(coin, t, bid, ask) { if (bid && ask) this.q[coin] = { t, bid, ask }; }
  bar(coin, k) { const a = this.b[coin], l = a.at(-1); if (l && k[0] <= l[0]) return true; if (l && k[0] - l[0] !== 60) { a.length = 0; return false; } a.push(k); if (a.length > 1500) a.splice(0, a.length - 1445); return true; }   // 返回 false = 缺K线,要重新补
  // 新的一分钟开始后调用:用刚收完的K线算信号。blocked:插针有仓位、插针刚触发、当日亏损到上限
  decide(t, blocked) {
    const m = Math.floor(t / 60) * 60; if (this.doneAt === m || t - m < 0.6) return [];
    const have = (c) => this.b[c].at(-1)?.[0] === m - 60; if (t - m < 3 && !this.coins.every(have)) return [];   // 最多等3秒凑齐
    this.doneAt = m; if (t - m > 10 || !have('BTC')) { this.miss = (this.miss || 0) + 1; return []; }
    const fb = feats(this.b.BTC, null); if (!fb) return []; const c = [];
    for (const x of this.coins) { if (!have(x)) continue; const f = x === 'BTC' ? fb : feats(this.b[x], fb.R); if (!f) continue; const bp = predict(this.m, f.X) * f.s * Math.sqrt(this.m.H) * 1e4; if (Math.abs(bp) > this.m.th) c.push({ x, bp }); }
    this.s.mins = (this.s.mins || 0) + 1; if (!c.length) return []; this.s.sigs = (this.s.sigs || 0) + 1; c.sort((a, b) => Math.abs(b.bp) - Math.abs(a.bp));
    this.obs.enter(c, t, m, this.m.H, this.q); return blocked ? [] : this.main.enter(c, t, m, this.m.H, this.q);
  }
  tick(t) { const n = this.obs.tick(t, this.q).length; return { main: this.main.tick(t, this.q), obs: n }; }
  yield(t) { return this.main.yield(t, this.q); }
}
