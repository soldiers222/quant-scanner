// 美股USDC合约(SPY、QQQ)模拟账:每个美股交易日收盘后跑一次。只记账,没有下单代码,也不读交易密钥;和 cloud/monitor 完全分开。
import fs from 'node:fs'; import { SYM, BOOKS, view, decide, pct } from './rules.mjs';
const env = process.env, F = env.ST_BOOK || 'data/stocks-book.json', D = JSON.parse(fs.readFileSync(env.ST_DAILY || '/tmp/stocks-daily.json')), now = env.ST_NOW ? new Date(env.ST_NOW) : new Date(), S = fs.existsSync(F) ? JSON.parse(fs.readFileSync(F)) : {};
const ny = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short' }).formatToParts(now).map((x) => [x.type, x.value])), today = `${ny.year}-${ny.month}-${ny.day}`, closed = +ny.hour * 60 + +ny.minute >= 16 * 60 + 5;
const bj = (d) => new Date(d.getTime() + 288e5).toISOString().slice(5, 16).replace('T', ' '), fx = (x, k = 2) => `${x >= 0 ? '+' : ''}${x.toFixed(k)}%`;
const api = async (m, q) => { let e; for (const h of [env.ST_API || 'https://www.deribit.com', 'https://drb.coinbase.com']) for (let i = 0; i < 3; i++) try { const r = await fetch(`${h}/api/v2/public/${m}?${new URLSearchParams(q)}`, { signal: AbortSignal.timeout(15000) }); const j = await r.json(); if (j.result !== undefined) return j.result; e = new Error(JSON.stringify(j.error)); } catch (x) { e = x; } throw e; };
async function mail(subject, lines) {
  if (env.ST_DRY) { console.log(`[DRY] ${subject}\n  ${lines.join('\n  ')}`); return; } if (['SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'MAIL_TO'].some((k) => !env[k])) { console.log('::warning::邮件未配置'); return; }
  const { default: nm } = await import('nodemailer'), port = Number(env.SMTP_PORT || 465); await nm.createTransport({ host: env.SMTP_HOST, port, secure: port === 465, auth: { user: env.SMTP_USER, pass: env.SMTP_PASS } }).sendMail({ from: env.MAIL_FROM || `"美股合约模拟" <${env.SMTP_USER}>`, to: env.MAIL_TO, subject, text: lines.join('\n') });
}
const first = !S.since; S.since ||= now.toISOString(); S.books ||= {}; for (const b in BOOKS) S.books[b] ||= { pos: {}, closed: [] };
const B = Object.fromEntries(SYM.map((s) => [s, D[s].filter((k) => k[0] < today || (k[0] === today && closed))])), V = Object.fromEntries(SYM.map((s) => [s, view(B[s])])), date = V.SPY.date;
if (V.QQQ.date !== date) { console.log('::warning::两只ETF日线日期不一致,下次再算'); process.exit(0); }
if (S.last === date) { console.log(`${date} 已处理`); process.exit(0); }
const live = date === today, ev = [], Q = {};               // 只有当天收盘后几小时内才开新仓;平仓不受限
for (const s of SYM) { const t = await api('ticker', { instrument_name: `${s}_USDC-PERPETUAL` }), a = t.best_ask_price, b = t.best_bid_price; if (!(a > 0 && b > 0) || a / b - 1 > 0.003 || Math.abs(a / V[s].close - 1) > 0.05) { console.log(`::warning::${s} 合约报价异常 ${b}/${a},收盘 ${V[s].close},下次再试`); process.exit(0); } Q[s] = { a, b }; }
for (const [k, R] of Object.entries(BOOKS)) for (const s of SYM) {
  const T = S.books[k], p = T.pos[s], held = p ? B[s].filter((x) => x[0] > p.d).length : 0, w = decide(V[s], p, held, R.filter); if (!w) continue;
  if (!p) { if (!live) continue; T.pos[s] = { d: date, t: now.getTime(), entry: Q[s].a, close: V[s].close, z: +V[s].z.toFixed(2) }; ev.push(`${R.name}:${s} 做多 ${Q[s].a}(偏离20日均值 ${V[s].z.toFixed(2)} 倍标准差)`); continue; }
  const f = Number(await api('get_funding_rate_value', { instrument_name: `${s}_USDC-PERPETUAL`, start_timestamp: p.t, end_timestamp: now.getTime() }).catch(() => null)), r = { s, ...p, d2: date, t2: now.getTime(), exit: Q[s].b, days: held, fund: +(f * 100).toFixed(3), pct: +pct(p.entry, Q[s].b, f).toFixed(3), why: w }; delete T.pos[s]; T.closed.push(r); ev.push(`${R.name}:${s} 平仓 ${p.entry} → ${r.exit},${fx(r.pct)}(含手续费和资金费率 ${fx(-r.fund, 3)}),${w}`);
}
S.last = date; S.status = { time: now.toISOString(), date, ...Object.fromEntries(SYM.map((s) => [s, { close: V[s].close, z: +V[s].z.toFixed(2), 高于200日均线: +((V[s].close / V[s].ema - 1) * 100).toFixed(1), 合约: Q[s].b }])) };
const sum = Object.entries(BOOKS).map(([k, R]) => { const c = S.books[k].closed, w = c.filter((x) => x.pct > 0).length, h = Object.entries(S.books[k].pos).map(([s, p]) => `${s} ${p.entry}(浮动 ${fx((Q[s].b / p.entry - 1) * 100)})`).join('、'); return `${R.name}:平仓 ${c.length} 笔${c.length ? `,赢 ${w},平均 ${fx(c.reduce((a, x) => a + x.pct, 0) / c.length)}` : ''};持有 ${h || '无'}`; });
fs.writeFileSync(F, JSON.stringify(S, null, 1)); console.log(date, JSON.stringify(S.status), ev);
if (ev.length || first || ny.weekday === 'Fri') await mail(`🇺🇸 【模拟】美股合约:${ev.length ? `${ev.length} 个动作` : first ? '开始记账' : '本周小结'},无需操作`, [`${bj(now)} 北京(美股 ${date} 收盘后)`, ...ev, ...SYM.map((s) => `${s} 收盘 ${V[s].close.toFixed(2)},偏离20日均值 ${V[s].z.toFixed(2)} 倍标准差(低于 -2 才做多),比200日均线${V[s].up ? '高' : '低'} ${Math.abs((V[s].close / V[s].ema - 1) * 100).toFixed(1)}%`), ...sum, '只记账,没有真实下单。']).catch((e) => console.log(`::warning::邮件失败 ${e.message}`));
