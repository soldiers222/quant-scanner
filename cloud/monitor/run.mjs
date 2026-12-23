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
import { Short, stats } from './short.mjs';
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
st.sent ||= {}; st.signals ||= []; st.events ||= []; st.wakes ||= []; st.bo ||= { pos: null, closed: [], since: null };
const bo = { ...BO, ...(cfg.breakout || {}) };
st.wk ||= { pos: {}, closed: [], since: null };
{ const keep = new Set(cfg.priceAlerts.flatMap((w) => w.levels.map((l) => { const k = `${w.name}:${l.dir}:${l.price}`; return w.priv ? tag(priv, k) : k; })));   // 删掉已不用的价位记录
  st.levels = Object.fromEntries(Object.entries(st.levels || {}).filter(([k]) => keep.has(k))); }
const WC = ['BTC','ETH','SOL','XRP','DOGE','BNB','ADA','LINK','AVAX','LTC','SUI'], wInst = (c) => `${c}_USDC-PERPETUAL`, wOf = Object.fromEntries(WC.map((c) => [wInst(c), c]));
const wick = new Wick(st.wk, WC); let wBuf = [], wAt = 0;
const onWick = (evs) => { for (const e of evs) { dirty = true; console.log('[深针]', JSON.stringify(e)); if (e.th === 0.06) { if (!wBuf.length) wAt = Date.now(); wBuf.push(e); } } };

// A 短线底层(只模拟)。K线来自币安公开行情接口;连不上只停这一层,不影响插针和提醒
const model = SMOKE || (env.MON_WS_URL && !env.MON_BN_WS) ? null : await readJson(env.MON_SHORT_MODEL || path.join(ROOT, 'data/short-model.json'), null); st.sh ||= {};
const sh = model ? new Short(st.sh, WC, model) : null, BN = { ws: env.MON_BN_WS || 'wss://data-stream.binance.vision', rest: env.MON_BN_REST || 'https://data-api.binance.vision' };
let shNew = false, bws = null, bMsg = 0, bNext = 0, bBusy = false; const bOf = Object.fromEntries(WC.map((c) => [`${c}USDT`, c]));
const kl = (k) => [k[0] / 1000, +k[1], +k[2], +k[3], +k[4], +k[5], +k[9]];
async function seedShort(c) {
  const get = async (e, n) => { const r = await fetch(`${BN.rest}/api/v3/klines?symbol=${c}USDT&interval=1m&limit=${n}${e ? `&endTime=${e}` : ''}`, { signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); };
  const b = await get(0, 1000), a = await get(b[0][0] - 1, 460), late = sh.b[c]; const k = [...a, ...b].filter((x) => x[6] / 1000 < now()).map(kl); sh.b[c] = []; for (const x of [...k, ...late.filter((y) => y[0] > k.at(-1)[0])]) sh.bar(c, x);
}
async function ensureShort() {
  if (!sh || bBusy || (bws && Date.now() - bMsg < 60000) || Date.now() < bNext) return; bBusy = true; bNext = Date.now() + 15000;
  try {
    try { bws?.close(); } catch {} const s = new WebSocket(`${BN.ws}/stream?streams=${WC.map((c) => `${c.toLowerCase()}usdt@kline_1m`).join('/')}`);
    await new Promise((ok, bad) => { const t = setTimeout(() => bad(new Error('连接超时')), 15000); s.onopen = () => { clearTimeout(t); ok(); }; s.onerror = () => { clearTimeout(t); bad(new Error('连接失败')); }; });
    s.onclose = () => { if (bws === s) bws = null; };
    s.onmessage = (m) => { bMsg = Date.now(); let k; try { k = JSON.parse(m.data).data?.k; } catch { return; } const c = k && bOf[k.s]; if (c && k.x && !sh.bar(c, [k.t / 1000, +k.o, +k.h, +k.l, +k.c, +k.v, +k.V])) seedShort(c).catch(() => {}); };
    bws = s; bMsg = Date.now(); for (const c of WC) await seedShort(c); console.log('[短线] 行情就绪'); st.sh.err = null; st.sh.ready = new Date(now() * 1000).toISOString(); shNew = true;
  } catch (e) { console.log(`::warning::[短线] ${e.message}`); if (st.sh.err !== e.message) dirty = true; st.sh.err = e.message; try { bws?.close(); } catch {} bws = null; }
  finally { bBusy = false; }
}
const onShort = (evs) => { for (const e of evs) { dirty = true; console.log('[短线模拟]', JSON.stringify(e)); } };
const wickHeld = () => !!trader?.open || Object.keys(st.wk.pos).some((k) => k.endsWith(':0.06'));
const day0 = (t) => Math.floor((t - 8 * 3600) / 86400) * 86400 + 8 * 3600;                             // 北京时间16:00起算,与实盘同口径
const dayUsed = (t) => (sh.main.since(day0(t)).reduce((a, x) => a + x.pct, 0) + st.wk.closed.filter((x) => x.th === 0.06 && x.tExit >= day0(t)).reduce((a, x) => a + x.pct, 0)) / 100 * (cfg.wickLive?.notional ?? 5);
async function dailyShort() {                      // 每天北京时间8点后发一封日报;没有新成交就不发(周一除外)
  const t = now(), d = Math.floor(t / 86400); if (!sh || st.sh.dig === d) return; if (st.sh.dig == null) { st.sh.dig = d; dirty = true; return; }
  st.sh.dig = d; dirty = true; const f = (x, k = 2) => `${x >= 0 ? '+' : ''}${x.toFixed(k)}%`, a = sh.main.since(t - 86400), o = sh.obs.since(t - 86400), A = sh.main.report(), O = sh.obs.report(); if (!a.length && !o.length && new Date(t * 1000).getUTCDay() !== 1) return;
  const l = (n, R) => `${n}:${R.n} 笔${R.n ? `,胜率 ${(R.win * 100).toFixed(0)}%,平均每笔 ${f(R.avg, 3)},合计 ${f(R.total)},t ${R.t.toFixed(2)}` : ''}`, q = stats(sh.main.s.closed.map((x) => x.pct)), roll = sh.main.s.closed.slice(-50);
  try { await mail(`📊 【模拟】短线日报,无需操作:昨天 ${a.length} 笔 ${a.length ? f(a.reduce((x, y) => x + y.pct, 0)) : ''}`, [`${bj(t)} 北京`, ...a.map((x) => `${bj(x.t).slice(5)} ${x.coin} ${x.d > 0 ? '多' : '空'} ${x.entry} → ${x.exit} ${f(x.pct)} ${x.how}`), l('主账累计(全系统只持一仓)', A), l('观察账累计(各币独立)', O),
    ...(q.n >= 10 ? [`预期损失(最差5%平均):${q.es.toFixed(2)}%,半凯利:本金的 ${q.kelly.toFixed(2)} 倍`] : []), ...(roll.length >= 50 ? [`最近50笔合计 ${f(roll.reduce((x, y) => x + y.pct, 0))}`] : []), `转实盘门槛:≥200笔且平均为正、t>2。现在 ${A.n}/200,${A.n >= 200 && A.avg > 0 && A.t > 2 ? '已达到,可以讨论' : '未达到'}`, '只记账,没有真实下单。']); }
  catch (e) { console.log(`::error::邮件发送失败: ${e.message}`); }
}

/* ---------- 行情连接 ---------- */
let dirty = false, ws, seq = 1, lastMsg = 0, price = null, hist = []; const waits = new Map();
function connect(url) {
  return new Promise((ok, bad) => {
    const s = new WebSocket(url), t = setTimeout(() => { s.close(); bad(new Error('连接超时')); }, 15000);
    s.onopen = () => { clearTimeout(t); ws = s; lastMsg = Date.now(); ok(); };
    s.onerror = (e) => { clearTimeout(t); bad(new Error(e.message || '连接失败')); };
    s.onclose = () => { if (ws === s) ws = null; for (const w of waits.values()) w.bad(new Error('连接断开')); waits.clear(); };
    s.onmessage = (m) => {
      lastMsg = Date.now(); let j; try { j = JSON.parse(m.data); } catch { return; }
      if (j.id && waits.has(j.id)) { const w = waits.get(j.id); waits.delete(j.id); j.error ? w.bad(new Error(JSON.stringify(j.error))) : w.ok(j.result); }
      else if (j.method === 'heartbeat' && j.params?.type === 'test_request') rpc('public/test', {}).catch(() => {});
      else if (j.method === 'subscription' && j.params?.data?.last_price) { const d = j.params.data, wc = wOf[d.instrument_name]; if (wc && !SMOKE) { sh?.quote(wc, now(), d.best_bid_price, d.best_ask_price); onWick(wick.tick(wc, now(), d.last_price, d.best_bid_price, d.best_ask_price)); } const w = (cfg.priceAlerts || []).find((x) => x.inst === d.instrument_name); if (w) onLevel(w, d.mark_price || d.last_price); else if (!d.instrument_name || d.instrument_name === INST) onPrice(d.last_price); }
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
async function candles(res, sec, n) {   // 只返回已收完的
  const t = now(), r = await rpc('public/get_tradingview_chart_data', { instrument_name: INST, resolution: res, start_timestamp: Math.floor((t - sec * (n + 1)) * 1000), end_timestamp: Math.floor(t * 1000) });
  return r.ticks.map((k, i) => [k / 1000, r.open[i], r.high[i], r.low[i], r.close[i], r.volume[i]]).filter((k) => k[0] + sec <= t);
}
let urlIdx = 0, downSince = null;
async function ensure() {
  if (ws && Date.now() - lastMsg < 60000) return true;
  if (ws) { try { ws.close(); } catch {} ws = null; }
  downSince ||= Date.now();
  const url = URLS[urlIdx++ % URLS.length];
  try {
    await connect(url);
    await rpc('public/set_heartbeat', { interval: 30 });
    await rpc('public/subscribe', { channels: [...new Set([INST, ...WC.map(wInst), ...(cfg.priceAlerts || []).map((x) => x.inst)])].map((x) => `ticker.${x}.100ms`) });
    const m = await candles('1', 60, 245);      // 用1分钟线补齐断线期间的价格,急涨急跌判断不留空档
    hist = m.map((k) => [k[0] + 60, k[4]]); price ??= hist.at(-1)?.[1] ?? null;
    st.wk.since ||= new Date(now() * 1000).toISOString();
    for (const c of WC) {      // 补最近的1分钟K线;有模拟持仓的把断线期间补算完
      const ps = Object.values(st.wk.pos).filter((x) => x.coin === c), need = ps.length ? Math.min(1500, Math.ceil((now() - Math.min(...ps.map((x) => x.t))) / 60) + 5) : 20;
      try { const r = (await rpc('public/get_tradingview_chart_data', { instrument_name: wInst(c), resolution: '1', start_timestamp: Math.floor((now() - 60 * need) * 1000), end_timestamp: Math.floor(now() * 1000) }));
        const k = r.ticks.map((t, i) => [t / 1000, r.open[i], r.high[i], r.low[i], r.close[i]]).filter((x) => x[0] + 60 <= now()); ps.length ? onWick(wick.catchup(c, k)) : wick.seed(c, k); }
      catch (e) { console.log(`::warning::${c} 1分钟K线: ${e.message}`); }
    }
    console.log(`已连接 ${url},断开 ${Math.round((Date.now() - downSince) / 1000)} 秒`); downSince = null; urlIdx--; return true;
  } catch (e) {
    console.log(`::warning::连接失败 ${url}: ${e.message}`); try { ws?.close(); } catch {} ws = null;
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
async function emit(ev, doWake, extra = []) {
  const t = now(); if (ev.key && !allow(st.sent, ev, t, cfg)) return false;
  if (SMOKE) return false;
  const how = doWake ? await wake({ source: 'btc-monitor', time: new Date(t * 1000).toISOString(), price, ...ev }) : '仅邮件';
  st.events = [{ t: Math.round(t), title: ev.pub || ev.title, price, how }, ...st.events].slice(0, 200); dirty = true;
  console.log(`[${bj(t)}] ${ev.pub || ev.title} | ${price} | ${how}`);
  try { await mail(`${ev.type === 'paper' ? '🧪' : ev.type === 'health' ? '⚠️' : '🔔'} ${ev.title}`, [`${bj(t)} 北京,现价 ${price}`, ...extra, `Claude:${how}`, ev.type === 'paper' ? '模拟记账,没有真实下单。' : '本邮件由 GitHub 自动发出,仅为提醒,未下单。']); }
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
async function onClose() {
  const gap = st.lastBar ? Math.min(2000, Math.ceil((now() - st.lastBar) / 300) + 15) : 30;   // 断线期间的K线逐根补算
  const [m5, h1, d1] = await Promise.all([candles('5', 300, Math.max(30, gap)), candles('60', 3600, 400), candles('1D', 86400, 30)]);
  if (m5.length < 13 || h1.length < 320 || d1.length < 10) throw new Error(`K线不足 ${m5.length}/${h1.length}/${d1.length}`);
  const last = m5.at(-1), age = now() - last[0] - 300, ind = indicators(h1.slice(-60), d1, cfg), h4 = to4h(h1);
  if (SMOKE) return { m5, h1, d1, r: { ind } };
  if (last[0] <= (st.lastBar || 0)) return null;
  const fresh = m5.filter((k) => k[0] > (st.lastBar || last[0] - 1));
  for (const k of fresh) if ((k[0] + 300) % 14400 === 0 && !h4.some((x) => x[0] + 14400 === k[0] + 300)) throw new Error('4小时K线还没到齐,稍后重试');
  st.bo.since ||= new Date((last[0] + 300) * 1000).toISOString();
  for (const k of fresh) {
    const evs = step(st.bo, k, h4.filter((x) => x[0] + 14400 <= k[0] + 300), bo); st.lastBar = k[0];
    for (const e of evs) await emit({ type: 'paper', title: `【模拟】BTC ${e.dir > 0 ? '多' : '空'}单${e.what} ${e.what === '加仓' ? e.price : e.what === '离场' ? e.exit : e.entry}` }, false, paperLines(e, k[0] + 300));
  }
  if (age < 200) { const b = rangeBreak(m5, ind, cfg); if (b) await emit(b, false); }
  const ch = channel(h4, bo.n), done = st.bo.closed;
  st.status = { time: new Date(now() * 1000).toISOString(), price: last[4], regime: ctx.regime ?? null, breakUp: ch.hi, breakDown: ch.lo, atr4h: +atr(h4).toFixed(1), position: st.bo.pos ? view(st.bo.pos, bo) : null, wick: { since: st.wk.since, open: Object.keys(st.wk.pos), d6: wkSum(st.wk, 0.06), d5: wkSum(st.wk, 0.05), feed: WC.filter((c) => wick.q[c] && now() - wick.q[c].t < 120).length }, paper: { since: st.bo.since, trades: done.length, wins: done.filter((x) => x.pnl > 0).length, total: +done.reduce((a, x) => a + x.pnl, 0).toFixed(3) } };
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
let nextBar = 0, nextCtx = 0, nextPush = Date.now() + 120000, holdPush = 0, digBusy = false, stop = false, fails = 0;
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { stop = true; });
while (!stop && Date.now() < end) {
  if (!(await ensure())) continue;
  if (Date.now() >= nextCtx) { await loadCtx(); nextCtx = Date.now() + 600000; }
  if (!SMOKE) { for (const c of WC) onWick(wick.roll(c, now())); const w = wick.decide(now()); if (w.cands.length && trader) trader.enter(w.cands).then((r) => console.log(`[实盘] ${r}`)); onWick(w.ev);
    if (sh) { const hot = w.cands.length > 0 || wickHeld(); if (hot) onShort(sh.yield(now())); ensureShort(); onShort(sh.decide(now(), hot || dayUsed(now()) <= -(cfg.wickLive?.dayLoss ?? 2))); const x = sh.tick(now()); onShort(x.main); if (x.obs) dirty = true; if (shNew && sh.doneAt * 1000 > Date.parse(st.sh.ready)) { shNew = false; st.sh.lastMin = new Date(sh.doneAt * 1000).toISOString(); dirty = true; } if (now() % 60 > 12 && st.sh.dig !== Math.floor(now() / 86400) && !digBusy) { digBusy = true; later(() => dailyShort().finally(() => { digBusy = false; })); } } }
  if (trader) trader.watch();
  if (wBuf.length && Date.now() - wAt > 20000) {      // 20秒内的合成一封,避免大跌时刷屏
    const b = wBuf.splice(0), s6 = wkSum(st.wk, 0.06), ins = b.filter((x) => x.what === '进场'), outs = b.filter((x) => x.what !== '进场');
    const args = [{ type: 'paper', title: `【模拟】深针 ${[ins.length ? `进场 ${ins.map((x) => x.coin).join('、')}` : '', outs.length ? `离场 ${outs.map((x) => `${x.coin}${x.pct > 0 ? '+' : ''}${x.pct}%`).join('、')}` : ''].filter(Boolean).join(';')}` }, false,
      [...ins.map((x) => `${x.coin} 5分钟跌 ${x.drop}%,买入 ${x.entry},止盈 ${x.tp},止损 ${x.sl},最多4小时`), ...outs.map((x) => `${x.coin} ${x.how}:${x.entry} → ${x.exit},${x.pct > 0 ? '+' : ''}${x.pct}%(已扣手续费)`), `模拟累计:${s6.n} 笔,赢 ${s6.win},平均每笔 ${s6.avg ?? '-'}%`]]; later(() => emit(...args));
  }
  while (queue.length) { const e = queue.shift(); later(() => (e.type === 'level' ? emit(e, false, e.note ? [e.note] : []) : emit(e, e.win !== '4小时', [`最近${e.win}变化 ${e.pct}%`]))); }
  if (now() >= nextBar) {
    try { await onClose(); fails = 0; nextBar = (Math.floor(now() / 300) + 1) * 300 + 3; }
    catch (e) { console.log(`::warning::计算出错: ${e.message}`); nextBar = now() + 10; if (++fails === 30) await emit({ type: 'health', key: 'health:calc', title: '盯盘计算连续出错,请检查' }, false); }
  }
  const sec = now() % 60;                             // 提交要停几秒,避开每分钟开头的决策时间
  if ((dirty || Date.now() >= nextPush) && sec > 12 && sec < 40 && Date.now() >= holdPush) { holdPush = Date.now() + 45000; await save(true); dirty = false; nextPush = Date.now() + 3600000; }
  await sleep(150);
}
await Promise.race([bg, sleep(20000)]); await save(true); console.log('本轮结束'); process.exit(0);
