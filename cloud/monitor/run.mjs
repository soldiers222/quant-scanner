// BTC 实时盯盘:持续接收行情,命中规则就发邮件,并(可选)唤起 Claude 任务。只发信号,不下单,不接触账户。
// 用法: node cloud/monitor/run.mjs --minutes 320     | --smoke 只检查连接和数据,不发信号
// 环境变量: SMTP_* / MAIL_TO(与扫描器共用);CLAUDE_FIRE_URL、CLAUDE_FIRE_TOKEN(可选);MON_GIT=1 提交状态;QS_DRY_RUN=1 不发信不唤起
import fs from 'node:fs/promises';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { DEFAULTS, indicators, shocks, rangeBreak, derivEvents, allow } from './engine.mjs';
import { Wick, sum as wkSum } from './wick.mjs';
import { Trader } from './trade.mjs';
import * as rvol from './rvol.mjs';
import { Macro, OILS, pull } from './macro.mjs';
import { Swing, stats, volMult, guard, DD } from './swing.mjs';
import { crowd } from './crowd.mjs';
import * as tags from './tags.mjs';
import { readPrivate, tag } from '../private.mjs';
import { BO, step, to4h, channel, view, atr } from './breakout.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..'), env = process.env;
const DATA = env.QS_DATA_DIR || path.join(ROOT, 'data'), STATE = path.join(DATA, 'monitor.json');
const INST = 'BTC_USDC-PERPETUAL';
const URLS = env.MON_WS_URL ? [env.MON_WS_URL] : ['wss://drb.coinbase.com/ws/api/v2', 'wss://www.deribit.com/ws/api/v2'];
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? Number(process.argv[i + 1]) : d; };
const SMOKE = process.argv.includes('--smoke'), MINUTES = arg('--minutes', 320), DRY = env.QS_DRY_RUN === '1';
const now = () => Date.now() / 1000 + Number(env.MON_CLOCK_OFFSET || 0);   // 偏移只用于离线测试
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const bj = (t) => new Date((t + 8 * 3600) * 1000).toISOString().slice(0, 16).replace('T', ' ');
const readJson = async (p, fb) => { try { return JSON.parse(await fs.readFile(p, 'utf8')); } catch { return fb; } };
const cfg = { ...DEFAULTS, ...((await readJson(path.join(ROOT, 'cloud/config.json'), {})).monitor || {}) };
const priv = readPrivate(); cfg.priceAlerts = [...(cfg.priceAlerts || []), ...(priv.monitor?.priceAlerts || []).filter((x) => x?.inst && Array.isArray(x.levels)).map((x) => ({ ...x, priv: true }))];
const WAKE_CAP = cfg.wakePerDay ?? 20;
const st = await readJson(STATE, {});
st.sent ||= {}; st.signals ||= []; st.events ||= []; st.wakes ||= []; st.bo ||= { pos: null, closed: [], since: null }; st.bo2 ||= { pos: null, closed: [], since: null, skip: [] }; st.bo3 ||= { pos: null, closed: [], since: null, skip: [] }; st.bo4 ||= { pos: null, closed: [], since: null, skip: [] }; st.tags ||= []; let lastH1 = {};
st.mx ||= {}; const mx = new Macro(st.mx, cfg.macro || {}), oInst = (o) => `${o}_USDC-PERPETUAL`, oOf = Object.fromEntries(OILS.map((o) => [oInst(o), o])); let mxAt = 0, mxNews = 0, mxBusy = false;   // 原油+新闻:只提醒和记账,出错不影响别的
const safe = (f) => { try { return f(); } catch (e) { console.log(`::warning::[进场体检] ${e.message}`); return null; } };   // 只记录,出错也不能影响进出场
const bo = { ...BO, ...(cfg.breakout || {}) };
st.wk ||= { pos: {}, closed: [], since: null };
{ const keep = new Set(cfg.priceAlerts.flatMap((w) => w.levels.map((l) => { const k = `${w.name}:${l.dir}:${l.price}`; return w.priv ? tag(priv, k) : k; })));   // 删掉已不用的价位记录
  st.levels = Object.fromEntries(Object.entries(st.levels || {}).filter(([k]) => keep.has(k))); }
const WC = ['BTC','ETH','SOL','XRP','DOGE','BNB','ADA','LINK','AVAX','LTC','SUI'], wInst = (c) => `${c}_USDC-PERPETUAL`, wOf = Object.fromEntries(WC.map((c) => [wInst(c), c]));
const wick = new Wick(st.wk, WC); let wBuf = [], wAt = 0;
const onWick = (evs) => { for (const e of evs) { dirty = true; console.log('[深针]', JSON.stringify(e)); if (e.th === 0.06) { safe(() => (e.what === '进场' ? tags.open(st.tags, '插针', e.coin, 1, e.t, lastH1[e.coin]) : tags.close(st.tags, '插针', e.coin, e.pct))); if (!wBuf.length) wAt = Date.now(); wBuf.push(e); } } };

// A 底层(只模拟,各币独立):顺势 + 4小时信号。小时K线来自币安公开行情接口;连不上只停这一层,不影响插针和提醒
const model = SMOKE || (env.MON_WS_URL && !env.MON_BN_REST) ? null : await readJson(env.MON_SWING_MODEL || path.join(ROOT, 'data/swing-model.json'), null); delete st.sh; st.sw ||= {};
const sw = model ? new Swing(st.sw, model) : null, BNR = env.MON_BN_REST || 'https://data-api.binance.vision'; let swBusy = false, swNext = 0, swWait = 0;
const funding = async (c, a, b) => Number(await rpc('public/get_funding_rate_value', { instrument_name: wInst(c), start_timestamp: Math.round(a * 1000), end_timestamp: Math.round(b * 1000) })) || 0;
if (sw) sw.stable = async (day) => {                 // 稳定币总量(DefiLlama):昨天和28天前比,与研究口径一致
  const r = await fetch(env.MON_SC_URL || 'https://stablecoins.llama.fi/stablecoincharts/all', { signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const m = new Map((await r.json()).map((x) => [Math.floor(x.date / 86400), (x.totalCirculatingUSD?.peggedUSD || 0) / 1e9])), at = (d) => { for (let k = 0; k < 4; k++) if (m.get(d - k)) return m.get(d - k); return null; };
  const a = at(day - 1), b = at(day - 29); if (!a || !b) throw new Error('数据不全'); return { last: a, chg: a - b };
};
if (sw) sw.vol = async (t) => {                      // 每天调仓时多取约3个月小时线,算目标波动的倍数
  const z = Math.floor(t / 86400) * 86400, need = 722 + 62 * 24, B = {}; await Promise.all(WC.map(async (c) => { let a = [], end = z * 1000 - 1; while (a.length < need) { const r = await fetch(`${BNR}/api/v3/klines?symbol=${c}USDT&interval=1h&limit=1000&endTime=${end}`, { signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); const k = await r.json(); if (!k.length) break; a = [...k, ...a]; end = k[0][0] - 1; } B[c] = a.map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]).filter((k) => k[0] < z).slice(-need); }));
  const r = volMult(B, WC); if (!r) throw new Error('小时线不全'); return r;
};
let cwDay = 0, cwTry = 0, cwP = null; const cwGet = (t) => {     // 散户多空比:调仓前半小时先在后台下载好,免得8点耽误平仓
  const d = Math.round(t / 86400); if (cwDay !== d || !cwP) { cwDay = d; const p = crowd(WC, d * 86400, env.MON_BV || undefined); cwP = p; p.catch(() => { if (cwP === p) cwP = null; }); } return cwP;
};
if (sw) sw.crowd = (t) => Promise.race([cwGet(Math.floor(t / 86400) * 86400), new Promise((_, bad) => setTimeout(() => bad(new Error('下载超时')), 45000))]);
if (sw) sw.carry = async (t) => {                    // 最近7天资金费率合计(我们自己交易的合约)
  const b = Math.floor(t / 86400) * 86400, o = {}; await Promise.all(WC.map(async (c) => { for (let i = 0; i < 2; i++) try { const x = await rpc('public/get_funding_rate_value', { instrument_name: wInst(c), start_timestamp: (b - 7 * 86400) * 1000, end_timestamp: b * 1000 }); if (typeof x === 'number' && Number.isFinite(x)) { o[c] = x; return; } } catch { await sleep(1000); } }));
  if (Object.keys(o).length < 9) throw new Error(`只取到 ${Object.keys(o).length} 个币`); return o;
};
const pc = (x, k = 2) => `${x >= 0 ? '+' : ''}${x.toFixed(k)}%`;
async function runSwing() {
  if (!sw || swBusy) return; const t = now(); if (t % 86400 > 84600 && !cwP && Date.now() > cwTry) { cwTry = Date.now() + 300000; cwGet(t).catch((e) => console.log(`::warning::[散户多空比] 预下载 ${e.message}`)); } if (t % 86400 < 84600 && cwDay * 86400 < t - 1800) cwP = null; if (Object.values(st.sw.sig.pos).some((p) => t >= p.until)) { swBusy = true; try { for (const e of await sw.tick(t, funding)) { dirty = true; safe(() => tags.close(st.tags, '4小时', e.c, e.what === '作废' ? null : e.pct)); console.log('[4小时模拟]', JSON.stringify(e)); } } finally { swBusy = false; } }
  if (!sw.due(now())) { swWait = 0; return; } if (Date.now() < swNext) return; swWait ||= Date.now();
  if (!WC.every((c) => sw.fresh(c, now())) && Date.now() - swWait < 60000) return;      // 等11个币的报价到齐,最多等1分钟
  swBusy = true; swNext = Date.now() + 10000;
  try {
    const h = Math.floor(now() / 3600) * 3600, bars = {};
    await Promise.all(WC.map(async (c) => { const r = await fetch(`${BNR}/api/v3/klines?symbol=${c}USDT&interval=1h&limit=726`, { signal: AbortSignal.timeout(9000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); bars[c] = (await r.json()).map((k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]]).filter((k) => k[0] < h).slice(-722); }));
    const old = structuredClone(st.sw.tr.pos), ev = await sw.decide(now(), bars, funding); if (!ev) throw new Error('小时线还没更新'); lastH1 = bars;
    for (const e of ev) if (e.what === '进场') safe(() => tags.open(st.tags, '4小时', e.c, e.d, e.t, bars[e.c]));
    if (st.sw.err || !st.sw.ready) { st.sw.ready = new Date(now() * 1000).toISOString(); dirty = true; } st.sw.err = null; st.sw.last = new Date(h * 1000).toISOString(); for (const e of ev) { dirty = true; console.log('[底层模拟]', JSON.stringify(e)); }
    const a = ev.find((e) => e.what === '调仓'); if (a) safe(() => { for (const c of WC) { const x = old[c], y = st.sw.tr.pos[c]; if (Math.sign(x?.s || 0) === Math.sign(y?.s || 0)) continue; const q = sw.q[c], px = y?.px ?? (q ? (q.bid + q.ask) / 2 : null), z = st.tags.findLast((v) => v.b === '顺势' && v.c === c && v.r === undefined); if (z) tags.close(st.tags, '顺势', c, px && z.e ? z.d * (px / z.e - 1) * 100 : null); if (y) tags.open(st.tags, '顺势', c, Math.sign(y.s), y.t, bars[c]).e = +y.px.toPrecision(7); } }); if (a) { try { if (a.v) a.g = guard(st.sw.trv, st.sw.trDay); } catch (e) { console.log(`::warning::[回撤线] ${e.message}`); } later(() => dailySwing(a)); if (a.g?.ev) later(() => ddMail(a.g)); }
  } catch (e) { console.log(`::warning::[底层] ${e.message}`); if (now() % 3600 > 600 && st.sw.err !== e.message) { st.sw.err = e.message; dirty = true; } }
  finally { swBusy = false; }
}
const shadow = (name, r, T, why) => { const x = sw.trend(T), base = st.sw.tr.days.slice(-(x.n || 1)).reduce((p, y) => p + y[1], 0); return [`—— ${name} ——`, why, ...(r ? [r.first ? '今天开始记账' : `昨天 ${pc(r.pct)},累计 ${x.n} 天 ${pc(x.total)},最大回撤 ${x.dd.toFixed(2)}%(同期原顺势 ${pc(base)})`, `持有:${Object.entries(T.pos).map(([k, p]) => `${k}${p.s > 0 ? '多' : '空'}${Math.abs(p.s * 100).toFixed(0)}%`).join('、') || '空仓'}`] : [])]; };
const boLines = (S, name) => { const q = (B) => { const c = B.closed.filter((x) => x.t >= Date.parse(S.since) / 1000); return `${c.length} 笔平仓,合计 ${c.reduce((p, x) => p + x.pnl, 0).toFixed(2)} USDC`; }; if (!S.since) return []; return [`—— ${name} ——`, `影子账 ${q(S)};同期主账 ${q(st.bo)}`, `影子账${S.pos ? `持有${S.pos.dir > 0 ? '多' : '空'}单,进场 ${S.pos.entry}` : '空仓'},累计跳过 ${S.skipN || 0} 次`]; };
const dday = (d) => bj(d * 86400).slice(5, 10), ddLine = (g) => (g ? [`回撤线:现在从高点回落 ${g.dd.toFixed(2)}%(${DD.warn}% 提醒,${DD.stop}% 停用复查)${g.halt ? `;⛔ ${dday(g.halt)} 已触发停用,复查前不能转实盘` : g.warn ? `;⚠️ ${dday(g.warn)} 已触发提醒` : ''}`] : []);
async function ddMail(g) {                          // 只在第一次碰线时发
  const stop = g.ev === 'halt'; await mail(stop ? `⛔ 【模拟】顺势+目标波动回撤 ${g.dd.toFixed(1)}%,已标记停用` : `⚠️ 【模拟】顺势+目标波动回撤 ${g.dd.toFixed(1)}%,到提醒线`, [`${bj(now())} 北京`, `最近180天从高点回落 ${g.dd.toFixed(2)}%。`, stop ? `历史模拟里只有约 1% 的情况会到 ${DD.stop}%,规则可能已经失效。` : `历史模拟里只有约 5% 的情况会到 ${DD.warn}%。`, stop ? '已标记停用:复查前不能转实盘。模拟账继续记录,方便复查。' : `到 ${DD.stop}% 会标记停用。`, '只记账,没有真实下单,不影响插针实盘。', stop ? '下一步:告诉 Claude 复查这本账。' : '现在不用操作。']);
}
async function dailySwing(a) {                      // 每天北京8点调仓后发一封日报
  const t = now(), c = st.sw.sig.closed.filter((x) => x.tExit >= t - 86400), R = sw.rep(), T = sw.trend(), q = stats(st.sw.sig.closed.map((x) => x.pct)), pos = Object.entries(st.sw.tr.pos).map(([k, p]) => `${k}${p.s > 0 ? '多' : '空'}${Math.abs(p.s * 100).toFixed(0)}%`).join('、'), n = WC.length;
  try { await mail(`📊 【模拟】底层日报,无需操作${a.first ? ':今天开始记账' : `:顺势 ${pc(a.pct)},4小时信号 ${c.length} 笔 ${pc(c.reduce((x, y) => x + y.pct, 0) / n)}`}`, [`${bj(t)} 北京`,
    '—— 顺势(每币占本金1/11)——', ...(a.chg.length ? [`方向变化:${a.chg.join('、')}`] : ['方向没有变化']), `现在持有:${pos || '无'}(百分比是占该币额度的比例)`, `累计 ${T.n} 天 ${pc(T.total)},最大回撤 ${T.dd.toFixed(2)}%(回测:一年约 +18%~+21%,回撤约 23%)`,
    ...shadow('影子账1:顺势+稳定币过滤', a.b, st.sw.trf, a.sc ? `稳定币4周${a.sc.chg >= 0 ? '增加' : '减少'} ${Math.abs(a.sc.chg * 10).toFixed(0)} 亿美元,今天只允许做${a.sc.chg > 0 ? '多' : '空'}` : '稳定币数据取不到,保持原仓'),
    ...shadow('影子账2:顺势+目标波动', a.v, st.sw.trv, a.vk ? `最近60天年化波动 ${a.vk.vol}%,目标 15%,今天用 ${a.vk.k.toFixed(2)} 倍仓位` : '波动算不出来,保持原仓'), ...ddLine(a.g),
    ...shadow('影子账3:目标波动+散户偏多减半', a.w, st.sw.trc, a.cw ? `散户数据截至 ${bj(a.cw.asof).slice(5)},今天减半:${a.cw.half.join('、') || '无'}` : '散户或波动数据取不到,保持原仓'),
    ...shadow('影子账4:目标波动+币间费率', a.y, st.sw.trk, a.cy ? `7天费率最低做多:${a.cy.up.join('、')};最高做空:${a.cy.dn.join('、')}` : '费率或波动数据取不到,保持原仓'),
    ...boLines(st.bo2, '突破影子账1:逆28天趋势不做'), ...boLines(st.bo3, '突破影子账2:1小时RSI不够强不做'), ...boLines(st.bo4, `突破影子账3:成交不到平时${rvol.MIN4H}倍不做`), ...tags.lines(st.tags), ...(safe(() => mx.daily(now())) || []),
    '—— 4小时信号(每笔占本金1/11)——', ...c.map((x) => `${bj(x.t).slice(5)} ${x.c} ${x.d > 0 ? '多' : '空'} ${x.entry} → ${x.exit} ${pc(x.pct)}`), `累计 ${R.n} 笔${R.n ? `,胜率 ${(R.win * 100).toFixed(0)}%,平均每笔 ${pc(R.avg, 3)},t ${R.t.toFixed(2)}` : ''}(回测平均每笔 +0.09%~+0.23%)`, ...(q.n >= 20 ? [`最差5%平均亏 ${q.es.toFixed(2)}%,半凯利 ${q.kelly.toFixed(2)} 倍`] : []),
    `转实盘门槛:4小时信号 ≥200 笔、平均为正、t>2;顺势模拟 ≥180 天、累计为正、回撤不超过 25%(目标波动版不超过 ${DD.stop}%)。现在 ${R.n}/200 笔、${T.n}/180 天`, '只记账,没有真实下单。']); }
  catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); }
}

/* ---------- 行情连接 ---------- */
let dirty = false, ws, seq = 1, lastMsg = 0, price = null, hist = []; const waits = new Map();
function connect(url) {
  return new Promise((ok, bad) => {
    const s = new WebSocket(url), t = setTimeout(() => { s.close(); bad(new Error('连接超时')); }, 15000);
    s.onopen = () => { clearTimeout(t); ws = s; lastMsg = Date.now(); ok(); };
    s.onerror = (e) => { clearTimeout(t); bad(new Error(e.message || '连接失败')); };
    s.onclose = (e) => { if (ws && ws !== s) return; if (ws === s) { ws = null; st.drops = (st.drops || 0) + 1; console.log(`::warning::行情连接被断开 ${e?.code ?? ''} ${String(e?.reason || '').slice(0, 80)}`); } for (const w of waits.values()) w.bad(new Error('连接断开')); waits.clear(); };
    s.onmessage = (m) => {
      lastMsg = Date.now(); let j; try { j = JSON.parse(m.data); } catch { return; }
      if (j.id && waits.has(j.id)) { const w = waits.get(j.id); waits.delete(j.id); j.error ? w.bad(new Error(JSON.stringify(j.error))) : w.ok(j.result); }
      else if (j.method === 'heartbeat' && j.params?.type === 'test_request') rpc('public/test', {}).catch(() => {});
      else if (j.method === 'subscription' && j.params?.data?.last_price) { const d = j.params.data, wc = wOf[d.instrument_name]; live[d.instrument_name] = { p: d.last_price, t: now() }; if (oOf[d.instrument_name]) { safe(() => mx.oil.add(oOf[d.instrument_name], now(), d.last_price)); return; } if (wc && !SMOKE) { sw?.quote(wc, now(), d.best_bid_price, d.best_ask_price); onWick(wick.tick(wc, now(), d.last_price, d.best_bid_price, d.best_ask_price)); } const w = (cfg.priceAlerts || []).find((x) => x.inst === d.instrument_name); if (w) onLevel(w, d.mark_price || d.last_price); else if (!d.instrument_name || d.instrument_name === INST) onPrice(d.last_price); }
    };
  });
}
function rpc(method, params) {
  return new Promise((ok, bad) => {
    if (!ws) return bad(new Error('未连接'));
    const id = seq++, t = setTimeout(() => { waits.delete(id); bad(new Error(`${method} 超时`)); }, 15000);
    waits.set(id, { ok: (r) => { clearTimeout(t); ok(r); }, bad: (e) => { clearTimeout(t); bad(e); } });
    ws.send(JSON.stringify({ jsonrpc: '2.0', id, method, params }));
  });
}
// K线:先用交易所自己的;接口被关或出错就改用币安现货公开行情,按当前合约价/现货价的比例折算,10分钟后再试官方
const BSP = env.MON_BN_REST || 'https://data-api.binance.vision'; const live = {}; let offUntil = 0, barSrc = '官方';
async function bars(inst, res, sec, from, to) {
  if (Date.now() >= offUntil) try { const r = await rpc('public/get_tradingview_chart_data', { instrument_name: inst, resolution: res, start_timestamp: Math.floor(from * 1000), end_timestamp: Math.floor(to * 1000) }); if (!r?.ticks?.length) throw new Error('空K线'); barSrc = '官方'; return r.ticks.map((k, i) => [k / 1000, r.open[i], r.high[i], r.low[i], r.close[i], r.volume[i]]); }
    catch (e) { if (!ws) throw e; console.log(`::warning::官方K线不可用,改用备用行情: ${String(e.message).slice(0, 120)}`); offUntil = Date.now() + 600000; }
  const c = inst.split('_')[0], day = res === '1D', s0 = day ? 3600 : sec, iv = { 60: '1m', 300: '5m', 3600: '1h' }[s0]; let a = from, out = [];
  if (day) a = Math.floor((from - 28800) / 86400) * 86400 + 28800;                                  // 官方日线从 08:00 UTC 起
  while (a < to) { const r = await fetch(`${BSP}/api/v3/klines?symbol=${c}USDT&interval=${iv}&startTime=${Math.floor(a * 1000)}&endTime=${Math.floor(to * 1000)}&limit=1000`, { signal: AbortSignal.timeout(10000) }); if (!r.ok) throw new Error(`备用行情 HTTP ${r.status}`); const k = await r.json(); if (!k.length) break; out.push(...k.map((x) => [x[0] / 1000, +x[1], +x[2], +x[3], +x[4], +x[5]])); a = out.at(-1)[0] + s0; if (k.length < 1000) break; }
  if (!out.length) throw new Error('备用行情没有数据'); for (let i = 0; !(live[inst] && now() - live[inst].t < 60) && i < 50; i++) await sleep(100);   // 用已订阅的实时价,不另外请求(请求多了会被断开)
  const px = live[inst]?.p, f = px / out.at(-1)[4]; if (!(f > 0.97 && f < 1.03)) throw new Error('备用行情价差过大'); barSrc = '备用';
  out = out.map((k) => [k[0], k[1] * f, k[2] * f, k[3] * f, k[4] * f, k[5]]); if (!day) return out;
  const m = new Map(); for (const k of out) { const b = Math.floor((k[0] - 28800) / 86400) * 86400 + 28800, x = m.get(b); if (!x) m.set(b, [b, ...k.slice(1)]); else { x[2] = Math.max(x[2], k[2]); x[3] = Math.min(x[3], k[3]); x[4] = k[4]; x[5] += k[5]; } } return [...m.values()];
}
async function candles(res, sec, n) { const t = now(); return (await bars(INST, res, sec, t - sec * (n + 1), t)).filter((k) => k[0] + sec <= t); }   // 只返回已收完的
async function seedOil() {                          // 直接用交易所自己的K线;原油没有备用源,取不到就等实时价攒够
  const t = now(), g = async (o, res, sec) => { const r = await rpc('public/get_tradingview_chart_data', { instrument_name: oInst(o), resolution: res, start_timestamp: Math.floor((t - sec) * 1000), end_timestamp: Math.floor(t * 1000) }); const w = Number(res) * 60; return (r?.ticks || []).map((x, i) => [x / 1000 + w, r.close[i]]).filter((x) => x[0] <= t && x[1] > 0); };
  for (const o of OILS) { if (!(mx.oil.n[o] >= 288)) mx.oil.seed(o, await g(o, '5', 7 * 86400)); mx.oil.ring(o, await g(o, '1', 16200)); }
  if (!mx.btc.length) for (const [a, p] of hist.slice(-75)) mx.price(a, p);
  st.mx.now = mx.now(now()); dirty = true;            // 补完就存一次,方便核对
}
async function runMacro() {
  const t = now(); if (SMOKE || !price) return; mx.price(t, price);
  if (t - mxAt >= 20 && t - lastPt < 90) { mxAt = t; for (const e of mx.tick(t, price)) { dirty = true; console.log('[原油]', JSON.stringify(e)); if (e.type === 'oil') later(() => oilMail(e)); } }
  if (!mxBusy && t >= mxNews) { mxBusy = true; mxNews = t + 120; try { const { ok, bad } = await pull(env.MON_RSS ? [['', env.MON_RSS]] : undefined); if (ok.length) { st.mx.nAt = new Date(now() * 1000).toISOString(); for (const e of mx.headlines(ok, now(), price)) { dirty = true; console.log('[新闻]', e.kind, e.n, e.base); later(() => newsMail(e)); } } st.mx.nErr = bad.length ? bad.join(';') : null; st.mx.now = mx.now(now()); } finally { mxBusy = false; } }
}
const oilMail = (e) => emit({ type: 'oil', title: `原油${e.d > 0 ? '急涨' : '急跌'}:${e.oil} ${e.win} ${e.pct > 0 ? '+' : ''}${e.pct}%` }, false, [`布油 ${e.px.布油},WTI ${e.px.WTI};幅度是平时的 ${e.x} 倍`, ...mx.lines(now()), '历史上原油急动时 BTC 常同时反向动,但之后的方向没有规律。', '这是风险提示,不是开仓信号。']);
const newsMail = (e) => emit({ type: 'news', title: `地缘新闻突增:${e.kind}(30分钟 ${e.n} 家媒体)` }, false, [`平时30分钟约 ${e.base} 家`, ...e.ex.map((x) => `${bj(x.t).slice(11)} ${x.src}:${x.title}`), ...mx.lines(now()).filter((x) => !x.startsWith('近30分钟')), '标题由程序按关键词归类,没有核实真假。', '这是风险提示,不是开仓信号。']);
let urlIdx = 0, downSince = null;
async function ensure() {
  if (ws && Date.now() - lastMsg < 60000) return true;
  if (ws) { try { ws.close(); } catch {} ws = null; }
  downSince ||= Date.now();
  const url = URLS[urlIdx++ % URLS.length];
  try {
    await connect(url);
    await rpc('public/set_heartbeat', { interval: 30 });
    await rpc('public/subscribe', { channels: [...new Set([INST, ...WC.map(wInst), ...OILS.map(oInst), ...(cfg.priceAlerts || []).map((x) => x.inst)])].map((x) => `ticker.${x}.100ms`) });
    try { const m = await candles('1', 60, 245); hist = m.map((k) => [k[0] + 60, k[4]]); }      // 用1分钟线补齐断线期间的价格;补不到也照样盯盘
    catch (e) { console.log(`::warning::补历史价格失败: ${e.message}`); } price ??= hist.at(-1)?.[1] ?? null;
    st.wk.since ||= new Date(now() * 1000).toISOString();
    for (const c of WC) {      // 补最近的1分钟K线;有模拟持仓的把断线期间补算完
      const ps = Object.values(st.wk.pos).filter((x) => x.coin === c), need = ps.length ? Math.min(1500, Math.ceil((now() - Math.min(...ps.map((x) => x.t))) / 60) + 5) : 20;
      try { const k = (await bars(wInst(c), '1', 60, now() - 60 * need, now())).filter((x) => x[0] + 60 <= now()).map((x) => x.slice(0, 5)); ps.length ? onWick(wick.catchup(c, k)) : wick.seed(c, k); }
      catch (e) { console.log(`::warning::${c} 1分钟K线: ${e.message}`); }
    }
    seedOil().catch((e) => console.log(`::warning::[原油] 补历史: ${e.message}`));
    st.connErr = null; st.conn = `${new URL(url).host} ${new Date(now() * 1000).toISOString()}`; console.log(`已连接 ${url},断开 ${Math.round((Date.now() - downSince) / 1000)} 秒`); downSince = null; urlIdx--; return true;
  } catch (e) {
    console.log(`::warning::连接失败 ${url}: ${e.message}`); st.connErr = `${new URL(url).host} ${String(e.message).slice(0, 160)}`; try { ws?.close(); } catch {} ws = null;
    if (Date.now() - downSince > 600000) await emit({ type: 'health', key: 'health:feed', title: '盯盘行情中断超过10分钟,正在重连' }, false);
    await sleep(3000); return false;
  }
}

/* ---------- 提醒 ---------- */
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
async function mail(subject, lines) {
  if (DRY) { console.log(`[DRY] 邮件: ${subject}\n  ${lines.join('\n  ')}`); return; }
  if (['SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'MAIL_TO'].some((k) => !env[k])) { console.log('::warning::邮件未配置'); return; }
  const { default: nm } = await import('nodemailer'); const port = Number(env.SMTP_PORT || 465);
  await nm.createTransport({ host: env.SMTP_HOST, port, secure: port === 465, auth: { user: env.SMTP_USER, pass: env.SMTP_PASS } })
    .sendMail({ from: env.MAIL_FROM || `"BTC 盯盘" <${env.SMTP_USER}>`, to: env.MAIL_TO, subject, text: lines.join('\n'), html: `<div style="font-family:sans-serif;line-height:1.7">${lines.map((l) => `<div>${esc(l)}</div>`).join('')}</div>` });
}
async function wake(payload) {
  if (cfg.paper && payload.type !== 'test') return '已暂停,只记录';   // 暂停期间不唤起 Claude
  st.wakes = st.wakes.filter((t) => t > now() - 86400);
  if (st.wakes.length >= WAKE_CAP) { console.log('唤起次数已到每日上限'); return '已到每日上限'; }
  if (DRY) { st.wakes.push(now()); console.log('[DRY] 唤起:', JSON.stringify(payload)); return '测试'; }
  if (!env.CLAUDE_FIRE_URL || !env.CLAUDE_FIRE_TOKEN) return '未配置';
  if (!/^https:\/\/api\.anthropic\.com\//.test(env.CLAUDE_FIRE_URL)) return '地址不对,未发送';
  st.wakes.push(now());
  try {   // 不自动重试:接口没有去重,重试可能开出两个会话
    const r = await fetch(env.CLAUDE_FIRE_URL, { method: 'POST', signal: AbortSignal.timeout(20000), headers: { Authorization: `Bearer ${env.CLAUDE_FIRE_TOKEN}`, 'anthropic-beta': 'experimental-cc-routine-2026-04-01', 'anthropic-version': '2023-06-01', 'Content-Type': 'application/json' }, body: JSON.stringify({ text: JSON.stringify(payload) }) });
    return r.ok ? '已唤起' : `失败 HTTP ${r.status}`;
  } catch (e) { return `失败 ${e.name}`; }
}
const volLine = async (sec, name) => { try { return sec ? rvol.line(await rvol.recent(BNR, now(), sec), name) : []; } catch (e) { console.log(`::warning::[成交倍数] ${e.message}`); return []; } };
async function emit(ev, doWake, extra = []) {
  const t = now(); if (ev.key && !allow(st.sent, ev, t, cfg)) return false;
  if (SMOKE) return false;
  const how = doWake ? await wake({ source: 'btc-monitor', time: new Date(t * 1000).toISOString(), price, ...ev }) : '仅邮件';
  st.events = [{ t: Math.round(t), title: ev.pub || ev.title, price, how }, ...st.events].slice(0, 200); dirty = true;
  console.log(`[${bj(t)}] ${ev.pub || ev.title} | ${price} | ${how}`);
  if (typeof extra === 'function') extra = await extra();       // 去重之后才取数,免得每5秒重复请求
  if (ev.type === 'shock' || ev.type === 'break') extra = [...extra, ...(safe(() => mx.lines(now())) || [])];
  try { await mail(`${({ paper: '🧪', health: '⚠️', oil: '🛢', news: '📰' })[ev.type] || '🔔'} ${ev.title}`, [`${bj(t)} 北京,现价 ${price}`, ...extra, `Claude:${how}`, ev.type === 'paper' ? '模拟记账,没有真实下单。' : '本邮件由 GitHub 自动发出,仅为提醒,未下单。']); }
  catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); }
  return true;
}
// 其他品种的价位提醒:标记价跌破/站上某价位时发一次;回到另一侧超过1%后才重新布防
function onLevel(w, p) {
  for (const l of w.levels) {
    const k0 = `${w.name}:${l.dir}:${l.price}`, k = w.priv ? tag(priv, k0) : k0, hit = l.dir === 'below' ? p <= l.price : p >= l.price, back = l.dir === 'below' ? p > l.price * 1.01 : p < l.price * 0.99;
    if (!(k in st.levels)) st.levels[k] = hit;          // 启动时已越过的不补发
    else if (hit && !st.levels[k]) { st.levels[k] = true; queue.push({ type: 'level', key: `lv:${k}:${Math.round(now())}`, title: `${w.name} ${l.dir === 'below' ? '跌破' : '站上'} ${l.price}(标记价 ${p})`, note: l.note, ...(w.priv ? { pub: '价位提醒(内容只发邮件)' } : {}) }); dirty = true; }
    else if (back && st.levels[k]) { st.levels[k] = false; dirty = true; }
  }
}
const queue = []; let lastPt = 0;
function onPrice(p) {
  price = p; const t = now();
  if (t - lastPt < 5) return; lastPt = t;
  hist.push([t, p]); while (hist.length && hist[0][0] < t - 15000) hist.shift();
  if (!SMOKE) for (const e of shocks(hist, t, p, cfg)) if (!queue.some((q) => q.key === e.key)) queue.push(e);
}

/* ---------- 扫描器状态(每小时更新一次的 regime/持仓量/费率) ---------- */
let ctx = {};
async function loadCtx() {
  try {
    let l, d;
    if (env.MON_GIT === '1') {
      execFileSync('git', ['fetch', '-q', '--depth', '1', 'origin', 'main'], { cwd: ROOT, stdio: 'pipe', timeout: 60000 });
      const show = (f) => JSON.parse(execFileSync('git', ['show', `FETCH_HEAD:data/${f}`], { cwd: ROOT, maxBuffer: 3e7 }));
      l = show('latest.json'); d = show('derivs.json');
    } else { l = await readJson(path.join(DATA, 'latest.json')); d = await readJson(path.join(DATA, 'derivs.json')); }
    const b = d?.coins?.BTC || {}, at = Date.parse(l.time) / 1000, stale = now() - at > 3 * 3600;
    ctx = { at, stale, regime: stale ? null : l.regime, gateClosed: l.gate?.closed, fr: b.fr ?? 0, dOi1: b.dOi1 ?? 0 };
    if (stale) await emit({ type: 'health', key: 'health:scan', title: '扫描器超过3小时没更新,暂停入场信号' }, false);
    else if (st.ctxAt !== at) { for (const e of derivEvents(ctx, st.ctx, cfg)) await emit(e, false); st.ctxAt = at; st.ctx = ctx; }
  } catch (e) { console.log(`::warning::读取扫描器状态失败: ${e.message}`); if (!ctx.at || now() - ctx.at > 3 * 3600) ctx = {}; }
}
/* ---------- 每根5m收完 ---------- */
async function chg28(end, px, d1) {                  // BTC 28天涨跌%:币安现货28天前那根小时线的收盘;取不到就用日线
  try { const o = (end - 673 * 3600) * 1000, r = await fetch(`${BNR}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1&startTime=${o}`, { signal: AbortSignal.timeout(5000) }); if (r.ok) { const k = (await r.json())[0]; if (k && k[0] === o) return (px / +k[4] - 1) * 100; } } catch {}
  const k = d1.filter((x) => x[0] + 86400 <= end - 672 * 3600 + 43200).at(-1); return k && end - 672 * 3600 - k[0] < 3 * 86400 ? (px / k[4] - 1) * 100 : null;
}
async function onClose() {
  const gap = st.lastBar ? Math.min(2000, Math.ceil((now() - st.lastBar) / 300) + 15) : 30;   // 断线期间的K线逐根补算
  const [m5, h1, d1] = await Promise.all([candles('5', 300, Math.max(30, gap)), candles('60', 3600, 400), candles('1D', 86400, 30)]);
  if (m5.length < 13 || h1.length < 320 || d1.length < 10) throw new Error(`K线不足 ${m5.length}/${h1.length}/${d1.length}`);
  const last = m5.at(-1), age = now() - last[0] - 300, ind = indicators(h1.slice(-60), d1, cfg), h4 = to4h(h1);
  if (SMOKE) return { m5, h1, d1, r: { ind } };
  if (last[0] <= (st.lastBar || 0)) return null;
  const fresh = m5.filter((k) => k[0] > (st.lastBar || last[0] - 1));
  for (const k of fresh) if ((k[0] + 300) % 14400 === 0 && !h4.some((x) => x[0] + 14400 === k[0] + 300)) throw new Error('4小时K线还没到齐,稍后重试');
  st.bo.since ||= new Date((last[0] + 300) * 1000).toISOString(); for (const B of [st.bo2, st.bo3, st.bo4]) B.since ||= new Date((last[0] + 300) * 1000).toISOString();
  const c28 = {}; for (const k of fresh) { const end = k[0] + 300; if (end % 14400 === 0 && !st.bo2.pos) c28[end] = await chg28(end, k[4], d1); }
  const rv4 = {}; for (const k of fresh) { const end = k[0] + 300; if (end % 14400 === 0 && (!st.bo.pos || !st.bo4.pos)) rv4[end] = await rvol.bar4h(BNR, end); }
  for (const k of fresh) {
    const end = k[0] + 300, H4 = h4.filter((x) => x[0] + 14400 <= end), H1 = end % 14400 === 0 ? h1.filter((x) => x[0] + 3600 <= end) : null, r1 = H1 ? tags.rsi(H1) : null;
    // 影子账只在主账进场的那一刻决定跟不跟(和历史检验同口径),跳过后不会在后面的K线补进
    const evs = step(st.bo, k, H4, bo), book = (B, name, gate, info) => safe(() => { if (!B.pos && !evs.some((e) => e.what === '入场')) return; for (const e of step(B, k, H4, bo, gate)) { dirty = true; if (e.what === '跳过') { B.skipN = (B.skipN || 0) + 1; B.skip.push({ ...e, ...info() }); if (B.skip.length > 200) B.skip.shift(); } console.log(`[${name}]`, JSON.stringify(e)); } });
    book(st.bo2, '突破影子账1', (d) => c28[end] == null || c28[end] * d > 0, () => ({ c28: +c28[end].toFixed(2) })); book(st.bo3, '突破影子账2', (d) => r1 == null || (r1 - 50) * d >= 20, () => ({ rsi1h: +r1.toFixed(1) })); book(st.bo4, '突破影子账3', () => rv4[end] == null || rv4[end] >= rvol.MIN4H, () => ({ rv: +rv4[end].toFixed(2) })); st.lastBar = k[0];
    const tag = {}; for (const e of evs) { if (e.what === '入场') tag.x = safe(() => tags.open(st.tags, '突破', 'BTC', e.dir, end, H1)); if (e.what === '离场') safe(() => tags.close(st.tags, '突破', 'BTC', e.R)); }
    for (const e of evs) await emit({ type: 'paper', title: `【模拟】BTC ${e.dir > 0 ? '多' : '空'}单${e.what} ${e.what === '加仓' ? e.price : e.what === '离场' ? e.exit : e.entry}` }, false, [...paperLines(e, k[0] + 300), ...(e.what === '入场' && c28[k[0] + 300] != null && c28[k[0] + 300] * e.dir <= 0 ? [`注意:逆着28天趋势(28天 ${pc(c28[k[0] + 300], 1)}),影子账1跳过这一笔`] : []), ...(e.what === '入场' && r1 != null && (r1 - 50) * e.dir < 20 ? [`注意:1小时RSI ${r1.toFixed(0)} 不够强,影子账2跳过这一笔`] : []), ...(e.what === '入场' && rv4[k[0] + 300] != null ? [`突破那根4小时成交是平时同一时段的 ${rv4[k[0] + 300].toFixed(1)} 倍${rv4[k[0] + 300] < rvol.MIN4H ? ',偏少,影子账3跳过这一笔' : ''}`] : []), ...(e.what === '入场' && tags.text(tag.x) ? [tags.text(tag.x)] : [])]);
  }
  if (age < 200) { const b = rangeBreak(m5, ind, cfg); if (b) await emit(b, false, () => volLine(300, '5分钟')); }
  const ch = channel(h4, bo.n), done = st.bo.closed;
  st.status = { time: new Date(now() * 1000).toISOString(), bars: barSrc, price: last[4], regime: ctx.regime ?? null, breakUp: ch.hi, breakDown: ch.lo, atr4h: +atr(h4).toFixed(1), position: st.bo.pos ? view(st.bo.pos, bo) : null, wick: { since: st.wk.since, open: Object.keys(st.wk.pos), d6: wkSum(st.wk, 0.06), d5: wkSum(st.wk, 0.05), feed: WC.filter((c) => wick.q[c] && now() - wick.q[c].t < 120).length }, paper: { since: st.bo.since, trades: done.length, wins: done.filter((x) => x.pnl > 0).length, total: +done.reduce((a, x) => a + x.pnl, 0).toFixed(3) } };
  console.log(`[${bj(now())}] ${last[4]} 突破位 ${ch.hi} / ${ch.lo} ${st.bo.pos ? '模拟持仓 ' + JSON.stringify(view(st.bo.pos, bo)) : '空仓'}`);
}
function paperLines(e, t) {
  const c = st.bo.closed, sum = `模拟累计:${c.length} 笔,赢 ${c.filter((x) => x.pnl > 0).length},合计 ${c.reduce((a, x) => a + x.pnl, 0).toFixed(2)} USDC(已扣手续费)`, at = `发生时间 ${bj(t)} 北京`;
  if (e.what === '离场') return [at, `入场 ${e.entry},离场 ${e.exit},共 ${e.qty} 张`, `本笔 ${e.pnl > 0 ? '+' : ''}${e.pnl.toFixed(2)} USDC`, sum];
  return [at, e.what === '入场' ? `4小时收盘突破 10 天价位 ${e.level}` : `加 ${e.add} 张 @${e.price}`, `现有 ${e.qty} 张,均价 ${e.avg},止损 ${e.stop}`, `若现在打止损约亏 ${e.riskUsd} USDC`, e.nextAdd ? `下次加仓 ${e.nextAdd.qty} 张 @${e.nextAdd.price}` : '已加满', sum];
}
async function save(push) {
  if (SMOKE) return;
  await fs.mkdir(DATA, { recursive: true }); await fs.writeFile(STATE, JSON.stringify(st, null, 1));
  if (!push || env.MON_GIT !== '1') return;
  const g = (...a) => execFileSync('git', a, { cwd: ROOT, stdio: 'pipe', timeout: 90000 });
  for (let n = 0; n < 3; n++) try {
    g('add', 'data/monitor.json'); try { g('diff', '--cached', '--quiet'); } catch { g('commit', '-q', '-m', `monitor: ${new Date().toISOString().slice(0, 16)}Z`); }
    g('pull', '-q', '--rebase', '--autostash', 'origin', 'main'); g('push', '-q', 'origin', 'HEAD:main'); dirty = false; return;
  } catch (e) { console.log(`推送失败(${n + 1}): ${String(e.stderr || e.message).slice(0, 200)}`); try { g('rebase', '--abort'); } catch {} await sleep(4000 * (n + 1)); }
}

/* ---------- 主循环 ---------- */
if (SMOKE) {
  for (const u of URLS) try {
    lastMsg = 0; await connect(u); await rpc('public/subscribe', { channels: [`ticker.${INST}.100ms`] }); await loadCtx();
    const { m5, h1, d1, r } = await onClose(); await sleep(3000);
    console.log(`连接正常 ${u} | 现价 ${price} | 5m ${m5.length} 1h ${h1.length} 日线 ${d1.length} | 最新5m ${bj(m5.at(-1)[0])} 收 ${m5.at(-1)[4]} | 日线起点 ${new Date(d1.at(-1)[0] * 1000).toISOString()} | ${ctx.regime} MA20 ${r.ind.ma.toFixed(1)} ATR ${r.ind.atr.toFixed(1)} 区间 ${r.ind.lo}-${r.ind.hi}`); ws.close(); ws = null;
  } catch (e) { console.log(`连接失败 ${u}: ${e.message}`); try { ws?.close(); } catch {} ws = null; }
  process.exit(0);
}
// 首次填好两个密钥后,自动做一次接通测试(不含交易内容),成功后不再重复
const testId = (await fs.readFile(path.join(ROOT, 'cloud/monitor/test-id.txt'), 'utf8').catch(() => '1')).trim();   // 改这个文件的编号就再测一次
if (env.CLAUDE_FIRE_URL && env.CLAUDE_FIRE_TOKEN && st.testId !== testId) {
  const how = await wake({ source: 'btc-monitor', type: 'test', title: '接通测试,不要做任何交易', time: new Date(now() * 1000).toISOString() });
  if (how === '已唤起' || DRY) { st.testId = testId; st.wiredAt = new Date(now() * 1000).toISOString(); }
  st.wireResult = how; console.log(`接通测试: ${how}`); dirty = true;
  try { await mail(`${how === '已唤起' ? '✅ 自动下单已接通' : '⚠️ 自动下单未接通'}`, [`接通测试结果:${how}`, how === '已唤起' ? '之后有入场信号会唤起 Claude 核对并下单。' : '请检查 CLAUDE_FIRE_URL 和 CLAUDE_FIRE_TOKEN 是否填对。']); }
  catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); }
}
// 私密设置变了就发一封确认邮件(公开文件里只存记号)
if (!SMOKE && env.PRIVATE_CONFIG) {
  const mark = priv.bad ? 'bad' : tag(priv, 'cfg');
  if (st.privMark !== mark) try {
    await mail(priv.bad ? '⚠️ 私密设置没有生效' : '✅ 私密设置已生效', priv.bad ? ['PRIVATE_CONFIG 不是有效的 JSON,请重新整段粘贴。'] : [
      ...cfg.priceAlerts.filter((w) => w.priv).flatMap((w) => w.levels.map((l) => `${w.name} ${l.dir === 'below' ? '跌破' : '站上'} ${l.price}:${l.note || ''}`)), `自选 ${priv.watchlist?.length || 0} 个,持仓 ${priv.positions?.length || 0} 个`]); st.privMark = mark; dirty = true;
  } catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); }
}
// 实盘下单通道:没有密钥就不启用
let trader = null; const LC = { ...cfg.wickLive, live: env.WICK_LIVE === 'on', test: env.WICK_TEST || '' }; if (+env.WICK_USD > 0) LC.notional = +env.WICK_USD;   // 开关和金额只由仓库主人在 GitHub 变量里设
if (env.COINBASE_KEY) try {
  const send = async (s, l) => { try { await mail(s, [`${bj(now())} 北京`, ...l]); } catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); } };
  trader = new Trader({ secret: env.COINBASE_KEY, coins: WC, cfg: LC, notify: send, ...(env.MON_TRADE_URL ? { base: env.MON_TRADE_URL } : {}) });
  const n = await trader.init(); console.log(`[实盘] 通道就绪,${n} 个币,自动下单:${LC.live ? '开' : '关'}`); st.trade = { ready: true, live: !!LC.live, checked: st.trade?.checked, tested: st.trade?.tested, testOk: st.trade?.testOk };
  if (!st.trade.checked) { await send('✅【实盘】下单通道已接通(只读检查)', [...await trader.check(), `自动下单目前:${LC.live ? '开' : '关'}`]); st.trade.checked = true; }
  if (LC.test && st.trade.tested !== LC.test) {
    const q = await fetch(`https://drb.coinbase.com/api/v2/public/ticker?instrument_name=SOL_USDC-PERPETUAL`).then((r) => r.json()).then((j) => j.result.best_ask_price).catch(() => null) ?? (env.MON_TRADE_URL ? 58 : null);
    const r = q ? await trader.test(q) : ['取不到 SOL 报价,没有试单']; st.trade.tested = LC.test; st.trade.testOk = !!trader.testOk; await send(`${trader.testOk ? '✅' : '⚠️'}【实盘】最小试单${trader.testOk ? '成功' : '未通过'}`, r); console.log(`[实盘] 试单${trader.testOk ? '成功' : '未通过'}`);
  }
  if (LC.live && !st.trade.testOk) { LC.live = false; st.trade.live = false; console.log('[实盘] 试单没有通过,不启用自动下单'); }
  dirty = true;
} catch (e) { const why = String(e.message).slice(0, 200); console.log(`::error::[实盘] 通道不可用: ${why}`); if (st.trade?.error !== why) { try { await mail('⚠️【实盘】下单通道没有接通', [why, '盯盘和模拟不受影响。']); } catch {} } st.trade = { ready: false, error: why }; trader = null; dirty = true; }
const end = Date.now() + MINUTES * 60000; let bg = Promise.resolve(); const later = (f) => { bg = bg.then(f).catch((e) => console.log(`::warning::后台任务: ${e.message}`)); };   // 发邮件排队在后台做,不拖慢下单
let nextBar = 0, nextCtx = 0, nextPush = Date.now() + 120000, holdPush = 0, closing = false, calcOk = false, stop = false, fails = 0;
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { stop = true; });
while (!stop && Date.now() < end) {
  if (!(await ensure())) { if (Date.now() >= nextPush) { nextPush = Date.now() + 300000; await save(true); } continue; }
  if (Date.now() >= nextCtx) { await loadCtx(); nextCtx = Date.now() + 600000; }
  if (!SMOKE) { for (const c of WC) onWick(wick.roll(c, now())); const w = wick.decide(now()); if (w.cands.length && trader) trader.enter(w.cands).then((r) => console.log(`[实盘] ${r}`)); onWick(w.ev);
    runSwing().catch((e) => console.log(`::warning::[底层] ${e.message}`)); runMacro().catch((e) => console.log(`::warning::[原油新闻] ${e.message}`)); }
  if (trader) trader.watch();
  if (wBuf.length && Date.now() - wAt > 20000) {      // 20秒内的合成一封,避免大跌时刷屏
    const b = wBuf.splice(0), s6 = wkSum(st.wk, 0.06), ins = b.filter((x) => x.what === '进场'), outs = b.filter((x) => x.what !== '进场');
    const args = [{ type: 'paper', title: `【模拟】深针 ${[ins.length ? `进场 ${ins.map((x) => x.coin).join('、')}` : '', outs.length ? `离场 ${outs.map((x) => `${x.coin}${x.pct > 0 ? '+' : ''}${x.pct}%`).join('、')}` : ''].filter(Boolean).join(';')}` }, false,
      [...ins.map((x) => `${x.coin} 5分钟跌 ${x.drop}%,买入 ${x.entry},止盈 ${x.tp},止损 ${x.sl},最多4小时`), ...outs.map((x) => `${x.coin} ${x.how}:${x.entry} → ${x.exit},${x.pct > 0 ? '+' : ''}${x.pct}%(已扣手续费)`), `模拟累计:${s6.n} 笔,赢 ${s6.win},平均每笔 ${s6.avg ?? '-'}%`]]; later(() => emit(...args));
  }
  while (queue.length) { const e = queue.shift(); later(() => (e.type === 'level' ? emit(e, false, e.note ? [e.note] : []) : emit(e, e.win !== '4小时', async () => [`最近${e.win}变化 ${e.pct}%`, ...(await volLine({ '5分钟': 300, '1小时': 3600, '4小时': 14400 }[e.win], e.win))]))); }
  if (now() >= nextBar && !closing) {                 // 放在后台算,出错或变慢都不耽误插针下单
    closing = true; nextBar = Infinity;
    onClose().then(() => { nextBar = (Math.floor(now() / 300) + 1) * 300 + 3; if (fails >= 30) { const n = fails; later(() => emit({ type: 'health', title: '盯盘计算已恢复,无需操作' }, false, [`中断约 ${Math.round(n / 6)} 分钟`])); } fails = 0; if (st.calcErr || !calcOk) dirty = true; calcOk = true; st.calcErr = null; })
      .catch((e) => {
        console.log(`::warning::计算出错: ${e.message}`); nextBar = now() + 10; fails++; const w = String(e.message).slice(0, 160); if (w !== st.calcErr && fails > 2) dirty = true; st.calcErr = w;
        if (fails === 12) { console.log('换一条行情线路重连'); urlIdx++; try { ws?.close(); } catch {} ws = null; }
        if (fails === 30) later(() => emit({ type: 'health', key: 'health:calc', title: '盯盘计算连续出错' }, false, [`原因:${st.calcErr}`, '影响:BTC 突破模拟和区间提醒暂停。', '不影响:插针自动下单、已挂的止盈止损、价位提醒。', '会自动重试,恢复后再发一封。']));
      }).finally(() => { closing = false; });
  }
  const sec = now() % 60;                             // 提交要停几秒,避开每分钟开头的决策时间
  if ((dirty || Date.now() >= nextPush) && sec > 12 && sec < 40 && Date.now() >= holdPush) { holdPush = Date.now() + 45000; await save(true); dirty = false; nextPush = Date.now() + 3600000; }
  await sleep(150);
}
await Promise.race([bg, sleep(20000)]); await save(true); console.log('本轮结束'); process.exit(0);
