// 美股USDC合约模拟账的规则,与 cloud/ext/stocks.py 一致。日线 [日期,开,高,低,收],只传已收盘的。
export const SYM = ['SPY', 'QQQ'], MAXD = 10, FEE = 0.00035;                          // taker 0.035%
export const BOOKS = { A: { name: '超跌反弹,只在200日均线上方做', filter: true }, B: { name: '超跌反弹,不加均线过滤', filter: false } };
export function view(b) {                               // 最新一根收盘后的读数
  const c = b.map((k) => k[4]), n = c.length, w = c.slice(-20), m = w.reduce((a, x) => a + x, 0) / 20, sd = Math.sqrt(w.reduce((a, x) => a + (x - m) ** 2, 0) / 20); let e = c[0]; for (const x of c) e += 2 / 201 * (x - e);
  return { date: b[n - 1][0], close: c[n - 1], z: (c[n - 1] - m) / sd, ema: e, up: c[n - 1] > e, exit: c[n - 1] > b[n - 2][2] };
}
export function decide(v, pos, held, filter) {          // held: 进场后又收了几根
  if (pos) return v.exit ? '收盘高于前一天最高' : held >= MAXD ? `持满${MAXD}个交易日` : null; return v.z < -2 && (!filter || v.up) ? '进场' : null;
}
export const pct = (entry, exit, fund) => ((exit / entry - 1 - fund) - 2 * FEE) * 100;
