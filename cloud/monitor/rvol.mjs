// 成交量相对倍数(币安现货 BTC 成交额 ÷ 前14天同一时段的中位数)。只读公开行情;取不到返回 null,不影响其他功能。
// 用途:①突破影子账3 的过滤,口径同 cloud/ext/rvol2.py;②急涨急跌、突破邮件里多一行。它不含方向信息。
export const DAYS = 14, MIN4H = 1.25;
export const median = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN; };
const get = async (base, q, ms) => { const r = await fetch(`${base}/api/v3/klines?symbol=BTCUSDT&${q}`, { signal: AbortSignal.timeout(ms) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); };
// end 收盘的那根4小时K线
export async function bar4h(base, end, ms = 5000) {
  try {
    const m = new Map((await get(base, `interval=1h&limit=${DAYS * 24 + 4}&endTime=${end * 1000 - 1}`, ms)).map((k) => [k[0] / 1000, +k[7]]));
    const sum = (e) => { let s = 0; for (let i = 1; i <= 4; i++) { const v = m.get(e - i * 3600); if (v == null) return null; s += v; } return s; };
    const x = sum(end), h = []; for (let d = 1; d <= DAYS; d++) { const v = sum(end - d * 86400); if (v != null) h.push(v); }
    return x == null || h.length < 10 || !(median(h) > 0) ? null : x / median(h);
  } catch (e) { console.log(`::warning::[成交倍数] ${e.message}`); return null; }
}
// 截至 now 的最近 sec 秒(1小时内用1分钟线,更长用5分钟线)
export async function recent(base, now, sec, ms = 5000) {
  const st = sec <= 3600 ? 60 : 300, n = Math.round(sec / st), e = Math.ceil(now / st) * st, iv = st === 60 ? '1m' : '5m';
  const one = async (d) => { const a = e - d * 86400 - n * st, k = (await get(base, `interval=${iv}&limit=${n}&startTime=${a * 1000}&endTime=${(a + n * st) * 1000 - 1}`, ms)); return k.length < n - 1 ? null : [k.reduce((s, x) => s + +x[7], 0), k.reduce((s, x) => s + +x[10], 0)]; };
  const r = await Promise.allSettled(Array.from({ length: DAYS + 1 }, (_, d) => one(d))), v = r.map((x) => (x.status === 'fulfilled' ? x.value : null)), h = v.slice(1).filter(Boolean).map((x) => x[0]);
  return !v[0] || h.length < 10 || !(median(h) > 0) ? null : { x: v[0][0] / median(h), buy: v[0][0] ? v[0][1] / v[0][0] * 100 : null };
}
const f = (x) => (x >= 10 ? x.toFixed(0) : x.toFixed(1));
export const line = (r, name) => (r ? [`成交量:最近${name}是平时同一时段的 ${f(r.x)} 倍${r.buy == null ? '' : `,主动买占 ${r.buy.toFixed(0)}%`}(币安现货;只说明活跃程度,不代表方向)`] : []);
