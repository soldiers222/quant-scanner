// BTC 盯盘引擎:只做计算,不联网、不下单。监控程序(run.mjs)和回放(replay.mjs)用的是同一份代码。
// K线格式:[开盘时间(秒), 开, 高, 低, 收, 量],只传已收完的。
export const DEFAULTS = {
  pointValue: 0.0001,        // 1点 × 1张 = 0.0001 USDC
  feePerContract: 0.0045,    // 每张进出场费用估算
  stopLimitGap: 150,         // 止损触发价和限价之间的距离
  big: { risk: 0.35, cap: 3 }, small: { risk: 0.15, cap: 2 },
  minRR: 2, tpGap: 40,       // D:空间≥2R;止盈放在目标位前40点
  maxExt: 1.2,               // A:离1h均线超过1.2×ATR不做
  bigBar: 1.5, bigBarWait: 2,// A:1h大K线后,同方向再等2根
  slopeMax: 0.2,             // E:均线每小时变化>0.2×ATR时不逆着做
  rangeHours: 12, edge: 0.3, // E:区间=最近12根1h;离边沿0.3×ATR以内才算到位
  breakevenR: 1.5, timeStopH: 4, timeStopBand: 0.3,
  shock: { m5: 1.0, h1: 2.0, h4: 3.0 },  // 急涨急跌(%)
  breakAtr: 0.25,            // 5m收盘越过区间边沿0.25×ATR算突破
  oi1: 3, funding: 0.0003,
  coolMin: { entry: 60, shock: 60, break: 180, deriv: 180 },
};
const r1 = (x) => Math.round(x * 10) / 10;
const avg = (a) => a.reduce((s, x) => s + x, 0) / a.length;
export const isRange = (g) => g === '震荡' || g === '弱势震荡';

export function indicators(h1, d1, cfg = DEFAULTS) {
  if (h1.length < 22 || d1.length < 10) return null;
  const c = h1.map((k) => k[4]);
  const ma = avg(c.slice(-20)), maPrev = avg(c.slice(-21, -1));
  const tr = []; for (let i = h1.length - 20; i < h1.length; i++) tr.push(Math.max(h1[i][2] - h1[i][3], Math.abs(h1[i][2] - h1[i - 1][4]), Math.abs(h1[i][3] - h1[i - 1][4])));
  const atr = avg(tr), last = c.at(-1), slope = ma - maPrev;
  const win = (n) => { const w = h1.slice(-n); return [Math.min(...w.map((k) => k[3])), Math.max(...w.map((k) => k[2]))]; };
  const [lo, hi] = win(cfg.rangeHours), [lo6, hi6] = win(6), [lo24, hi24] = win(24);
  const dma = avg(d1.slice(-10).map((k) => k[4]));
  // A:最近2根已收1h里有大K线 → 那个方向还在冷却(大K线本身收完后要再等2根)
  const cool = { long: false, short: false };
  for (const k of h1.slice(-cfg.bigBarWait)) if (k[2] - k[3] > cfg.bigBar * atr) cool[k[4] >= k[1] ? 'long' : 'short'] = true;
  return { ma, maPrev, slope, atr, last, lo, hi, mid: (lo + hi) / 2, lo6, hi6, lo24, hi24, dma,
    daily: d1.at(-1)[4] > dma ? 1 : -1,
    h1dir: last > ma && slope >= 0 ? 1 : last < ma && slope <= 0 ? -1 : 0, cool };
}
// R5/S5:最新5m收盘突破前一根高/低,且它前面3根里至少2根是反色
// B:最近12根1h里,最后一次收盘突破"此前12小时高/低点"的那个价位(回踩它时可顺势入场)
export function brokenLevel(h1, dir, n = 12) {
  for (let i = h1.length - 1; i >= Math.max(n, h1.length - 12); i--) {
    const w = h1.slice(i - n, i), lvl = dir > 0 ? Math.max(...w.map((k) => k[2])) : Math.min(...w.map((k) => k[3]));
    if ((h1[i][4] - lvl) * dir > 0) return lvl;
  }
  return null;
}
export function trigger5(m5) {
  if (m5.length < 4) return 0;
  const k = m5.at(-1), p = m5.at(-2), prev = m5.slice(-4, -1);
  if (k[4] > p[2] && prev.filter((x) => x[4] < x[1]).length >= 2) return 1;
  if (k[4] < p[3] && prev.filter((x) => x[4] > x[1]).length >= 2) return -1;
  return 0;
}
// 给定方向、入场、止损、候选目标 → 算张数和盈亏比;不满足 C/D 返回 null 和原因
function plan(kind, tier, dir, entry, stop, targets, cfg) {
  const R = Math.abs(entry - stop), stopLimit = stop - dir * cfg.stopLimitGap;
  const perC = Math.abs(entry - stopLimit) * cfg.pointValue + cfg.feePerContract;
  const size = Math.min(cfg[tier].cap, Math.floor(cfg[tier].risk / perC));
  if (size < 1) return { skip: 'C 张数不足1' };
  for (const [name, lvl] of targets) {
    const tp = lvl - dir * cfg.tpGap, rr = (tp - entry) * dir / R;
    if (rr >= cfg.minRR) return { kind, tier, dir, entry: r1(entry), stop: r1(stop), stopLimit: r1(stopLimit), tp1: r1(tp), tpName: name, R: r1(R), rr: +rr.toFixed(2), size, riskUsd: +(perC * size).toFixed(3), breakeven: r1(entry + dir * cfg.breakevenR * R) };
  }
  return { skip: 'D 空间不足2R' };
}
// 每根5m收完调用一次。ctx: { regime, dOi1, fr }
export function evaluate(m5, h1, d1, ctx, cfg = DEFAULTS) {
  const x = indicators(h1, d1, cfg); if (!x || !ctx.regime) return { ind: x, setups: [], skips: [] };
  const setups = [], skips = [], entry = m5.at(-1)[4], t = trigger5(m5), { atr } = x;
  const add = (p, why) => (p.skip ? skips.push(`${why}: ${p.skip}`) : setups.push({ ...p, why }));
  if (!t) return { ind: x, setups, skips };
  const ext = Math.abs(entry - x.ma) / atr, side = t > 0 ? 'long' : 'short';
  // ⑤ 极端偏离反向小单(只需满足 C)
  const far = Math.max(ext, t > 0 ? (x.hi6 - entry) / atr : (entry - x.lo6) / atr);
  const lvl = t > 0 ? [x.lo, x.lo24] : [x.hi, x.hi24];
  if (far >= 3 && (x.ma - entry) * t > 0 && (ctx.dOi1 <= -2 || ctx.fr <= 0) && lvl.some((l) => Math.abs(entry - l) <= 50)) {
    const stop = t > 0 ? Math.min(entry - atr, x.lo - 0.1 * atr) : Math.max(entry + atr, x.hi + 0.1 * atr);
    const R = Math.abs(entry - stop), p = plan('极端反向', 'small', t, entry, stop, [['1h均线', x.ma], ['2R', entry + t * (2 * R + cfg.tpGap)]], cfg);
    add(p.skip ? p : { ...p, maxHoldH: 1 }, '⑤极端偏离反向小单');
  }
  if (x.cool[side]) { skips.push('A 大K线后冷却'); return { ind: x, setups, skips }; }
  const steep = Math.abs(x.slope) > cfg.slopeMax * atr && Math.sign(x.slope) !== t;
  // 区间模式
  if (isRange(ctx.regime)) {
    const near = t > 0 ? entry >= x.lo && entry <= x.lo + cfg.edge * atr : entry <= x.hi && entry >= x.hi - cfg.edge * atr;
    if (near) {
      if (steep) skips.push('E 逆着1h均线斜率');
      else if (ext > cfg.maxExt) skips.push(`A 离1h均线${ext.toFixed(1)}×ATR`);
      else {
        const stop = t > 0 ? Math.min(x.lo - 0.5 * atr, entry - atr) : Math.max(x.hi + 0.5 * atr, entry + atr);
        add(plan(t > 0 ? '区间下沿做多' : '区间上沿做空', 'big', t, entry, stop, [['区间中轴', x.mid], ['区间对侧', t > 0 ? x.hi : x.lo]], cfg), '区间模式');
      }
    }
  }
  // 顺势回调:回到1h均线附近(±0.3×ATR),或回踩被突破的价位(±0.5×ATR)
  const bl = x.h1dir === t ? brokenLevel(h1, t) : null, atMa = Math.abs(entry - x.ma) <= cfg.edge * atr, atLvl = bl != null && Math.abs(entry - bl) <= 0.5 * atr;
  if (!setups.length && x.h1dir === t && (atMa || atLvl) && ext <= cfg.maxExt) {
    const swing = t > 0 ? x.lo6 : x.hi6, stop = t > 0 ? Math.min(entry - atr, swing - 0.1 * atr) : Math.max(entry + atr, swing + 0.1 * atr);
    const big = !isRange(ctx.regime) && x.daily === t;
    add(plan('顺势回调', big ? 'big' : 'small', t, entry, stop, t > 0 ? [['12h高点', x.hi], ['24h高点', x.hi24]] : [['12h低点', x.lo], ['24h低点', x.lo24]], cfg), atMa ? '1h均线回调' : `回踩突破位 ${r1(bl)}`);
  }
  return { ind: x, setups, skips };
}
// 急涨急跌:每次价格更新都查。hist 是最近4小时的 [秒, 价] (大约每10秒一个点)
export function shocks(hist, now, price, cfg = DEFAULTS) {
  const out = [];
  for (const [name, sec, th] of [['5分钟', 300, cfg.shock.m5], ['1小时', 3600, cfg.shock.h1], ['4小时', 14400, cfg.shock.h4]]) {
    let ref = null; for (const [t, p] of hist) { if (t <= now - sec) ref = p; else break; }
    if (ref == null) continue;
    const pct = (price / ref - 1) * 100;
    if (Math.abs(pct) >= th) out.push({ type: 'shock', key: `shock:${sec}:${pct > 0 ? 'up' : 'dn'}`, title: `BTC ${name}${pct > 0 ? '急涨' : '急跌'} ${pct.toFixed(2)}%`, pct: +pct.toFixed(2), price, win: name });
  }
  return out;
}
export function rangeBreak(m5, x, cfg = DEFAULTS) {
  const c = m5.at(-1)[4], p = m5.at(-2)[4], up = x.hi + cfg.breakAtr * x.atr, dn = x.lo - cfg.breakAtr * x.atr;
  if (c > up && p <= up) return { type: 'break', key: 'break:up', title: `BTC 向上突破12小时区间 ${r1(x.hi)}`, price: c };
  if (c < dn && p >= dn) return { type: 'break', key: 'break:dn', title: `BTC 向下跌破12小时区间 ${r1(x.lo)}`, price: c };
  return null;
}
export function derivEvents(ctx, prev, cfg = DEFAULTS) {
  const out = [];
  if (Math.abs(ctx.dOi1) >= cfg.oi1) out.push({ type: 'deriv', key: `oi:${ctx.dOi1 > 0 ? 'up' : 'dn'}`, title: `BTC 持仓量1小时变化 ${ctx.dOi1 > 0 ? '+' : ''}${ctx.dOi1}%` });
  if (Math.abs(ctx.fr) >= cfg.funding) out.push({ type: 'deriv', key: `fr:${ctx.fr > 0 ? 'up' : 'dn'}`, title: `BTC 资金费率 ${(ctx.fr * 100).toFixed(4)}%/8h` });
  if (prev?.regime && prev.regime !== ctx.regime && !(isRange(prev.regime) && isRange(ctx.regime))) out.push({ type: 'deriv', key: `regime:${ctx.regime}`, title: `市场状态 ${prev.regime} → ${ctx.regime}` });
  if (prev?.gateClosed === true && ctx.gateClosed === false) out.push({ type: 'deriv', key: 'gate:open', title: '总闸打开' });
  return out;
}
// 冷却去重:返回 true 表示这次可以发
export function allow(sent, ev, now, cfg = DEFAULTS) {
  const cool = (cfg.coolMin[ev.type] ?? 60) * 60;
  if (sent[ev.key] && now - sent[ev.key] < cool) return false;
  sent[ev.key] = now; return true;
}
// 按信号价格虚拟跟踪(不读账户):到1.5R、止盈、止损、时间止损时提醒
export function track(sig, k, atr, cfg = DEFAULTS) {
  const [t0, , hi, lo, c] = k, end = t0 + 300, best = sig.dir > 0 ? hi : lo, worst = sig.dir > 0 ? lo : hi, ev = [];
  if (sig.done || end <= sig.t) return ev;
  const stopNow = sig.be ? sig.entry : sig.stop;
  if ((worst - stopNow) * sig.dir <= 0) { sig.done = sig.be ? '保本离场' : '止损'; sig.exit = stopNow; ev.push(sig.done); return ev; }   // 同一根里先算止损(保守)
  if ((best - sig.tp1) * sig.dir >= 0) { sig.done = '止盈'; sig.exit = sig.tp1; ev.push('止盈'); return ev; }
  if (!sig.be && (best - sig.breakeven) * sig.dir >= 0) { sig.be = true; ev.push('到1.5R,可移保本'); }
  const h = (end - sig.t) / 3600;
  if (sig.maxHoldH ? h >= sig.maxHoldH : h >= cfg.timeStopH && Math.abs(c - sig.entry) <= cfg.timeStopBand * atr) { sig.done = '时间止损'; sig.exit = c; ev.push('时间止损'); }
  return ev;
}
