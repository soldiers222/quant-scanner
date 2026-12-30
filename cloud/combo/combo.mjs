// 四策略波动率平价组合模拟账:每天从已有的模拟记录汇总,不取行情、不下单、不碰盯盘程序和密钥。
// 四个策略:顺势+目标波动(影子账2)、4小时信号、币间费率(影子账4减影子账2)、美股ETF超跌反弹(B账,不加均线过滤)。
// 每7天(UTC周四0点)按各策略最近120天波动定一次权重:每个策略目标年化波动 2.5%,权重最多1倍。口径同 cloud/ext/plan3.py。
import { readFile, writeFile } from 'node:fs/promises';
export const NM = ['顺势+目标波动', '4小时信号', '币间费率', '美股ETF反弹'], START = 20818, COST = 4e-4, TGT = 0.025, WIN = 120, FREEZE = 14; const D = 86400;
export function rowsFrom(sw, etf, p1) {                          // 每行 [日, 四个策略当天收益];日=UTC,从0点到次日0点
  const v = new Map(sw.trv.days), k = new Map(sw.trk.days), R = [], sig = {}, e = {}, miss = [];
  for (const x of sw.sig.closed) { const d = Math.floor(x.tExit / D); sig[d] = (sig[d] || 0) + x.pct / 1100; }
  for (const x of etf) { const d = Date.parse(x.d2 + 'T00:00:00Z') / 864e5; e[d] = (e[d] || 0) + x.pct / 200; }     // 两只ETF各占一半,平仓那天入账
  for (let p = START; p <= p1; p++) { const a = v.get(p + 1), b = k.get(p + 1); if (a == null || b == null) miss.push(p); R.push([p, (a ?? 0) / 100, sig[p] || 0, a == null || b == null ? 0 : (b - a) / 100, e[p] || 0]); }
  return { R, miss };
}
const sd = (x) => { const m = x.reduce((a, b) => a + b, 0) / x.length; return Math.sqrt(x.reduce((a, b) => a + (b - m) ** 2, 0) / x.length); };
export function book(seed, R, use) {                             // use: 参与的策略序号;每个策略分到的波动=总目标10%÷4,和研究一致
  const H = seed.map((x) => x.slice(1)); let w = null; const out = [], n = use.length, t = TGT * 4 / n / (n === 1 ? 2 : 1);    // 单策略对照用 5%,和四策略组合的预期波动相当
  for (const r of R) {
    let cost = 0; if (!w || r[0] % 7 === 0) { const h = H.slice(-WIN), u = use.map((j) => Math.min(1, t / Math.max(0.02, sd(h.map((x) => x[j])) * Math.sqrt(365)))); cost = u.reduce((a, x, i) => a + Math.abs(x - (w ? w[i] : 0)), 0) * COST; w = u; }
    out.push([r[0], use.reduce((a, j, i) => a + w[i] * r[j + 1], 0) - cost]); H.push(r.slice(1));
  }
  return { out, w };
}
export function stat(o) { const x = o.map((z) => z[1] * 100); let e = 0, pk = 0, dd = 0; for (const v of x) { e += v; pk = Math.max(pk, e); dd = Math.max(dd, pk - e); } const s = x.length > 1 ? sd(x) : 0; return { 天数: x.length, '累计%': +e.toFixed(3), '最大回撤%': +dd.toFixed(3), 夏普: x.length >= 30 && s ? +(e / x.length / s * Math.sqrt(365)).toFixed(2) : null }; }
export function update(S, sw, etf, now) {
  const p1 = Math.max(...sw.trv.days.map((x) => x[0]), 0) - 1, { R, miss } = rowsFrom(sw, etf, p1), old = new Map((S.rows || []).map((x) => [x[0], x]));
  S.rows = R.map((r) => (old.has(r[0]) && r[0] < p1 - FREEZE ? old.get(r[0]) : r)); S.miss = miss.filter((p) => p >= p1 - FREEZE);          // 两周前的行固定下来,防止来源记录被截断后改写历史
  const B = { 四策略平价: [0, 1, 2, 3], '三策略平价(不含ETF)': [0, 1, 2], '只做顺势+目标波动': [0] }, f = (d) => new Date(d * 864e5).toISOString().slice(0, 10); S.view = { 更新: new Date(now + 288e5).toISOString().slice(0, 16).replace('T', ' '), 开始: f(START), 记到: S.rows.length ? f(S.rows.at(-1)[0]) : '还没有完整的一天' };
  for (const [k, u] of Object.entries(B)) { const b = book(S.seed, S.rows, u), w = b.w || book(S.seed, [[START, 0, 0, 0, 0]], u).w; S.view[k] = { ...stat(b.out), 权重: Object.fromEntries(u.map((j, i) => [NM[j], +w[i].toFixed(2)])) }; }
  S.view['各策略累计%'] = Object.fromEntries(NM.map((n, j) => [n, +(S.rows.reduce((a, r) => a + r[j + 1], 0) * 100).toFixed(3)])); if (S.miss.length) S.view.缺数据的日子 = S.miss.map(f); return S;
}
export const line = (V) => { const g = (x) => `${x >= 0 ? '+' : ''}${x.toFixed(2)}%`, a = V['四策略平价'], b = V['只做顺势+目标波动']; return `组合模拟账(四策略平价,记到 ${V.记到}):${a.天数} 天,累计 ${g(a['累计%'])},最大回撤 ${a['最大回撤%'].toFixed(2)}%${a.夏普 == null ? '' : `,夏普 ${a.夏普}`};同等风险只做顺势 ${g(b['累计%'])}`; };
if (process.argv[1]?.endsWith('combo.mjs')) {
  const rd = async (p) => JSON.parse(await readFile(p, 'utf8')), S = await rd('data/combo.json').catch((e) => { if (e.code !== 'ENOENT') throw e; return {}; });
  if (!S.seed) { const s = await rd('data/comboseed.json'); if (s.顺序.join() !== NM.join() || s.日收益.length < WIN) throw new Error('起始波动数据不对'); S.seed = s.日收益.filter((x) => x[0] < START).slice(-WIN); }
  const m = await rd('data/monitor.json'), k = await rd('data/stocks-book.json'); update(S, m.sw, k.books.B.closed, Date.now()); if (S.miss.length) console.log(`::warning::组合账缺 ${S.miss.length} 天顺势记录,按0记`); console.log(JSON.stringify(S.view, null, 1)); console.log(line(S.view)); await writeFile('data/combo.json', JSON.stringify(S));
}
