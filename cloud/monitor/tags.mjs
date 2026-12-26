// 进场体检:每笔模拟进场记下当时的蜡烛图反转形态方向、RSI、MACD柱。只记录,不影响任何进出场。
// 形态和指标的定义与 cloud/ext/candle.py 完全一致。K线 [开盘秒,开,高,低,收,...],只传已收完的1小时线。
import { to4h } from './breakout.mjs';
const S = Math.sign, ema = (x, a) => { let e = null; return x.map((v) => (e = e == null ? v : e + a * (v - e))); };
export function rsi(b, n = 14) { let u = null, w = null; for (let i = 1; i < b.length; i++) { const d = b[i][4] - b[i - 1][4], p = Math.max(d, 0), q = Math.max(-d, 0); u = u == null ? p : u + (p - u) / n; w = w == null ? q : w + (q - w) / n; } return u == null ? null : 100 * u / Math.max(u + w, 1e-12); }
export function macdHist(b) { const c = b.map((k) => k[4]), f = ema(c, 2 / 13), s = ema(c, 2 / 27), m = f.map((v, i) => v - s[i]), g = ema(m, 0.2), at = ema(b.map((k) => k[2] - k[3]), 1 / 14); return (m.at(-1) - g.at(-1)) / Math.max(at.at(-1), 1e-12); }
export function reversal(b, i) {                      // 第 i 根收盘时的反转形态:+1 看涨,-1 看跌,0 没有
  if (i < 20) return 0; const X = (k) => { const [, o, h, l, c] = b[i - k]; return { o, h, l, c, B: Math.abs(c - o), d: S(c - o), hi: Math.max(o, c), lo: Math.min(o, c), rg: Math.max(h - l, 1e-12) }; }, a = X(0), p = X(1), q = X(2), C = (k) => b[i - k][4];
  let ab = 0, at = 0; for (let k = 0; k < 14; k++) { const x = X(k); ab += x.B / 14; at += x.rg / 14; } const T1 = S(C(1) - C(6)), T2 = S(C(2) - C(7)), up = a.h - a.hi, dw = a.lo - a.l; let s = 0;
  if (a.d === -p.d && a.hi >= p.hi && a.lo <= p.lo && a.B > p.B * 1.05 && a.B > 0.5 * ab && T1 === -a.d) s += a.d;                     // 吞没
  if (a.B > 0.03 * a.rg && a.rg > 0.7 * at) { if (dw >= 2 * a.B && up <= 0.15 * a.rg && T1 < 0) s += 1; if (up >= 2 * a.B && dw <= 0.15 * a.rg && T1 > 0) s -= 1; }   // 锤子、流星
  if (a.d === -p.d && a.hi <= p.hi && a.lo >= p.lo && a.B < 0.5 * p.B && p.B > ab && T1 === p.d) s -= p.d;                             // 孕线
  if (a.d === -p.d && p.B > ab && (a.c - (p.o + p.c) / 2) * a.d > 0 && (a.c - p.o) * a.d < 0 && T1 === p.d) s += a.d;                  // 刺透、乌云
  if (q.d === -a.d && q.B > ab && p.B < 0.4 * q.B && a.B > 0.6 * ab && (a.c - (q.o + q.c) / 2) * a.d > 0 && T2 === q.d) s += a.d;      // 启明星、黄昏星
  if (a.d === 1 && p.d === -1 && Math.abs(a.l - p.l) < 0.05 * at && T1 < 0) s += 1; if (a.d === -1 && p.d === 1 && Math.abs(a.h - p.h) < 0.05 * at && T1 > 0) s -= 1;   // 镊子
  return S(s);
}
const last3 = (b) => S(reversal(b, b.length - 1) + reversal(b, b.length - 2) + reversal(b, b.length - 3)) || 0;
export function checkup(h1) {                         // k1/k4: 近3根反转形态净方向;r: RSI;m: MACD柱(除以平均波幅)
  const h4 = to4h(h1); if (h1.length < 100 || h4.length < 40) return null; return { k1: last3(h1), k4: last3(h4), r1: +rsi(h1).toFixed(1), r4: +rsi(h4).toFixed(1), m1: +macdHist(h1).toFixed(2), m4: +macdHist(h4).toFixed(2) };
}
export const against = (x) => x.k1 * x.d < 0 || x.k4 * x.d < 0;                       // 1小时或4小时有反向形态
export function open(L, b, c, d, t, h1) { const z = h1 ? checkup(h1) : null, x = { t: Math.round(t), b, c, d, ...(z || {}) }; L.push(x); if (L.length > 1500) L.shift(); return x; }
export function close(L, b, c, r) { const x = L.findLast((y) => y.b === b && y.c === c && y.r === undefined); if (x) x.r = r == null ? null : +r.toFixed(3); return x; }   // r=null: 作废
export function lines(L) {
  const out = []; for (const [b, u] of [['4小时', '%'], ['顺势', '%'], ['突破', 'R'], ['插针', '%']]) { const x = L.filter((y) => y.b === b && y.r != null && y.r1 != null); if (!x.length) continue; const f = (z) => (z.length ? `${z.length} 笔 平均 ${(z.reduce((a, y) => a + y.r, 0) / z.length).toFixed(2)}${u}` : '0 笔'); out.push(`${b}:有反向形态 ${f(x.filter(against))};没有 ${f(x.filter((y) => !against(y)))}`); }
  const n = L.length; return n ? ['—— 进场体检(蜡烛图、RSI、MACD,只记录)——', `已记 ${n} 笔进场,已出结果 ${L.filter((y) => y.r != null).length} 笔`, ...out] : [];
}
const w = (k, d) => (k * d > 0 ? '同向' : k * d < 0 ? '反向' : '没有'); export const text = (x) => (x?.r1 == null ? null : `进场体检:反转形态 1小时${w(x.k1, x.d)}、4小时${w(x.k4, x.d)};RSI ${x.r1}/${x.r4};MACD柱 ${x.m1}/${x.m4}(1小时/4小时)`);
