// QUANT Terminal — 云端定时扫描 + 邮件推送 (v6.2)
//
// 做法:用无头浏览器打开仓库里的 index.html(就是手机上那个App),等它扫完,
// 从 window.__QS.snapshot() 取结果。判定逻辑只有 index.html 里那一份 ——
// 邮件里的每个数字和App里看到的是同一次计算,不存在"云端版"和"手机版"两套规则。
//
// 环境变量(都放在 GitHub Secrets,不要写进任何文件):
//   SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASS   发信邮箱的SMTP
//   MAIL_TO                                          收件人,多个用逗号分隔
//   MAIL_FROM        (可选) 发件人显示,默认 SMTP_USER
//   CG_DEMO_KEY      (可选) CoinGecko 免费 Demo Key,被限流时更稳
// 调试用:
//   QS_DRY_RUN=1     不发信,把邮件写到 out/email.html
//   QS_FORCE_EMAIL=1 不管有没有提醒都发一封
//   QS_MOCK=路径     用本地JSON代替CoinGecko(离线自测)
//   QS_CHROMIUM=路径 指定浏览器可执行文件
//   QS_NOW=ISO时间   覆盖"当前时间"(测试简报时段用)

import { chromium } from 'playwright';
import nodemailer from 'nodemailer';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { fetchDerivs, withOiChange } from './derivs.mjs';
import { updateLedger } from './ledger.mjs';
import { readPrivate, tag } from './private.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DATA = process.env.QS_DATA_DIR || path.join(ROOT, 'data');   // 自检时指向临时目录,不碰正式数据
const env = process.env;
const DRY = env.QS_DRY_RUN === '1';
const FORCE = env.QS_FORCE_EMAIL === '1';
const now = env.QS_NOW ? new Date(env.QS_NOW) : new Date();

const readJson = async (p, fallback = null) => {
  try { return JSON.parse(await fs.readFile(p, 'utf8')); } catch { return fallback; }
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/* ---------- 1. 跑扫描 ---------- */
async function runScan(cfg, prev, state, isDigest, derivs, pubCfg, priv) {
  const browser = await chromium.launch(env.QS_CHROMIUM ? { executablePath: env.QS_CHROMIUM } : {});
  try {
    const ctx = await browser.newContext({ locale: 'zh-CN', timezoneId: 'Asia/Shanghai' });
    // 把云端设置灌进页面的 localStorage(页面本来就从那里读货币闸和自选)
    const anchor = cfg.monetaryTight ? (cfg.monetaryAnchor || prev?.gate?.anchor || null) : null;
    await ctx.addInitScript(({ tight, anchor, watch, pool, derivs, cloudCfg, prevPx }) => {
      window.__PREV_PX = prevPx;       // v6.1: 上一次云端扫描的价格,页面用它直接算短时涨跌
      window.__DERIVS = derivs;        // v6.0: 衍生品数据和云端配置直接交给页面,报告/盯盘/提醒都用它
      window.__CLOUD_CFG = cloudCfg;
      localStorage.setItem('qs_pool', JSON.stringify(pool));
      localStorage.setItem('qs_monetary_tight', JSON.stringify(tight));
      if (anchor) localStorage.setItem('qs_monetary_anchor', JSON.stringify(anchor));
      else localStorage.removeItem('qs_monetary_anchor');
      localStorage.setItem('qs_watchlist', JSON.stringify(watch));
    }, { tight: !!cfg.monetaryTight, anchor, watch: (cfg.watchlist || []).map((s) => String(s).toLowerCase()), pool: [50, 100, 250].includes(cfg.poolSize) ? cfg.poolSize : 50,
      prevPx: prev?.all?.length ? { time: prev.time, px: Object.fromEntries(prev.all.map((t) => [t.id, t.p])) } : null,
      derivs, cloudCfg: { levels: cfg.levels || [], positions: cfg.positions || [], majors: cfg.majors || null, alerts: cfg.alerts || {} } });

    const page = await ctx.newPage();
    if (env.QS_NOW) await page.clock.setFixedTime(now);   // 测试:让页面里的"现在"也是 QS_NOW
    if (env.QS_MOCK) {
      const body = await fs.readFile(env.QS_MOCK, 'utf8');
      await page.route('**/api.coingecko.com/**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body }));
    } else if (env.CG_DEMO_KEY) {
      await page.route('**/api.coingecko.com/**', (r) =>
        r.continue({ headers: { ...r.request().headers(), 'x-cg-demo-api-key': env.CG_DEMO_KEY } }));
    }

    await page.goto(pathToFileURL(path.join(ROOT, 'index.html')).href + '?cloud=1', { waitUntil: 'domcontentloaded' });

    // 页面加载即自动扫一次;失败(多半是CoinGecko限流)就等一会儿重扫,最多4次
    const waits = [0, 70_000, 120_000, 180_000];
    let status;
    for (let i = 0; i < waits.length; i++) {
      if (i > 0) {
        console.log(`第${i}次扫描失败: ${status?.error}。${waits[i] / 1000}秒后重试…`);
        await sleep(env.QS_MOCK ? 500 : waits[i]);
        await page.evaluate(() => window.performScan());
      }
      await page.waitForFunction(() => { const s = window.__QS?.status(); return s && !s.loading && (s.lastScan || s.error); }, null, { timeout: 90_000 });
      status = await page.evaluate(() => window.__QS.status());
      if (status.lastScan && !status.error) break;
    }
    if (!status?.lastScan || status.error) throw new Error(`扫描失败: ${status?.error || '未知原因'}`);
    // 提醒规则和消息格式都用页面里的那一份(App也用它),云端不另写一套
    // 有私密设置时算两份:完整版只用于邮件,公开版(不含私密内容)写进 data/
    const alertCfgOf = (c) => ({ ...(c.alerts || {}), levels: c.levels || [], positions: c.positions || [], ...(c.majors ? { majors: c.majors } : {}) });
    const calc = (a) => page.evaluate(({ prev, alertCfg }) => { const snap = window.__QS.snapshot(); return { snap, active: window.__QS.computeAlerts(snap, prev, alertCfg) }; }, a);
    const pv = prev ? { regime: prev.regime, gate: prev.gate } : null, full = await calc({ prev: pv, alertCfg: alertCfgOf(cfg) });
    let pub = full;
    if (pubCfg !== cfg) {
      await page.evaluate(({ c, w }) => { state.cloudCfg = c; state.watchlist = w; state.report = generateReport(state.tokens, state.macro, state.lastScan); },
        { c: { levels: pubCfg.levels || [], positions: pubCfg.positions || [], majors: pubCfg.majors || null, alerts: pubCfg.alerts || {} }, w: (pubCfg.watchlist || []).map((x) => String(x).toLowerCase()) });
      pub = await calc({ prev: pv, alertCfg: alertCfgOf(pubCfg) });
    }
    const pubKeys = new Set(pub.active.map((a) => a.key)), prevKeys = state.activeAlertKeys || [], stored = (a) => (pubKeys.has(a.key) ? a.key : tag(priv, a.key));
    const fresh = full.active.filter((a) => !prevKeys.includes(stored(a)));   // 边沿触发:只报新出现的
    const pubFresh = pub.active.filter((a) => !prevKeys.includes(a.key));
    const message = (pubFresh.length || isDigest) ? await page.evaluate(({ snap, f, d }) => window.__QS.buildMessage(snap, f, d, 'cloud'), { snap: pub.snap, f: pubFresh, d: isDigest }) : null;
    return { snap: full.snap, active: full.active, fresh, message, pubSnap: pub.snap, pubFresh, keys: full.active.map(stored) };
  } finally {
    await browser.close();
  }
}

/* ---------- 2. 提醒规则:在 index.html 里(computeAlerts / buildMessage),App与云端共用 ---------- */

/* ---------- 3. 简报时段 ---------- */
// 不用"当前小时==8"来判断:GitHub的定时任务经常延迟十几分钟到一小时。
// 改成"最近一个应发时点是否已发过":晚到也会补发,但不会重复发。
function dueDigestSlot(cfg, state) {
  const hours = (cfg.digestHoursBeijing || []).slice().sort((x, y) => x - y);
  if (!hours.length) return null;
  const bj = new Date(now.getTime() + 8 * 3600_000);              // 把北京时间装进UTC字段里算
  const dayStart = Date.UTC(bj.getUTCFullYear(), bj.getUTCMonth(), bj.getUTCDate());
  const slots = [];
  for (const d of [-1, 0]) for (const h of hours) slots.push(dayStart + d * 86400_000 + h * 3600_000 - 8 * 3600_000);
  const past = slots.filter((t) => t <= now.getTime());
  if (!past.length) return null;
  const slot = Math.max(...past);
  if (now.getTime() - slot > 6 * 3600_000) return null;           // 过期太久就不补了
  const iso = new Date(slot).toISOString();
  return state.lastDigestSlot === iso ? null : iso;
}

/* ---------- 4. 邮件 ---------- */
function fmtPrice(p) {
  if (p == null) return '—';
  if (p >= 1000) return p.toLocaleString('en-US', { maximumFractionDigits: 0 });
  if (p >= 1) return p.toFixed(2);
  if (p >= 0.01) return p.toFixed(4);
  return p.toPrecision(3);
}
const esc = (s) => String(s ?? '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
const pctHtml = (v) => `<span style="color:${v >= 0 ? '#0a7d4b' : '#c0392b'}">${v >= 0 ? '+' : ''}${(v ?? 0).toFixed(1)}%</span>`;
const bjTime = (iso) => new Date(iso).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false });

function buildEmail(snap, alerts, isDigest, lastRunIso, ledger, watch) {
  const gate = snap.gate;
  const movers = alerts.filter((a) => a.mover).map((a) => a.mover);
  const others = alerts.filter((a) => !a.mover);
  const sgn = (v) => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%`;
  const kind = isDigest ? (alerts.length ? '定时简报+提醒' : '定时简报') : (alerts.length ? '提醒' : '测试');
  const mvShort = snap.move?.src === 'scan' ? `近${snap.move.min}分` : '1h';
  const moverSubj = movers.length ? `${mvShort}异动${movers.length}个: ${movers.slice(0, 3).map((m) => `${m.s} ${sgn(m.c1h)}`).join(' ')}${movers.length > 3 ? ' 等' : ''}｜` : '';
  const subject = `${alerts.length ? '⚠️ ' : ''}QUANT ${kind}｜${moverSubj}BTC $${fmtPrice(snap.btc?.p)} (24h ${snap.btc?.c24 >= 0 ? '+' : ''}${snap.btc?.c24?.toFixed(1)}%)｜${snap.regime}｜总闸${gate.closed ? '关' : '开'}｜SRR ${snap.srr.length}`;

  const th = 'padding:6px 8px;border-bottom:2px solid #ddd;text-align:left;font-size:12px;color:#666;white-space:nowrap';
  const td = 'padding:6px 8px;border-bottom:1px solid #eee;font-size:13px;vertical-align:top';
  const table = (head, rows) => `<table cellspacing="0" cellpadding="0" style="border-collapse:collapse;width:100%;margin:6px 0 14px">
    <tr>${head.map((h) => `<th style="${th}">${h}</th>`).join('')}</tr>
    ${rows.map((r) => `<tr>${r.map((c) => `<td style="${td}">${c}</td>`).join('')}</tr>`).join('')}</table>`;
  const h2 = (t) => `<h3 style="margin:18px 0 4px;font-size:14px;color:#111">${t}</h3>`;
  const patRows = (list, n) => list.slice(0, n).map((x) => [
    `<b>${esc(x.s)}</b>`, `$${fmtPrice(x.p)}`, pctHtml(x.c24), pctHtml(x.c7),
    `${esc(x.tag)} ${x.score}/10${x.vetoed ? ` <span style="color:#b26a00">${x.softened ? '降3分·SRR例外' : '已否决·降5分'}</span>` : ''}`,
    `<span style="color:#555;font-size:12px">${esc(x.reason)}</span>`,
  ]);
  const patHead = ['标的', '价格', '24h', '7d', '信号', '依据'];

  let html = `<div style="font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;max-width:680px;margin:0 auto;color:#222;line-height:1.55">`;
  html += `<div style="font-size:12px;color:#888">QUANT Terminal v${esc(snap.version)} · 扫描时间 ${esc(bjTime(snap.time))} (北京) · 扫描池 Top${esc(snap.pool)}</div>`;
  // v5.5: 写明"多久发一次",以及这次离上次实际隔了多久(GitHub的定时触发经常晚到)
  const hours = (cfg.digestHoursBeijing || []).map((h) => `${String(h).padStart(2, '0')}:00`).join('、');
  let gap = '';
  if (lastRunIso) {
    const m = Math.round((new Date(snap.time).getTime() - new Date(lastRunIso).getTime()) / 60000);
    if (m > 0) gap = ` 本次距上次云端扫描 ${m >= 60 ? Math.floor(m / 60) + '小时' : ''}${m % 60}分${m > 90 ? '(比计划晚,GitHub定时触发延迟)' : ''}。`;
  }
  html += `<div style="font-size:12px;color:#888;margin-top:2px">发送规则:每小时扫描一次;每天 ${esc(hours)}(北京)固定发简报,其余时间只在有新提醒时发。${esc(gap)}</div>`;
  html += `<div style="font-size:20px;font-weight:700;margin:4px 0 2px">${esc(snap.regime)} · 总闸${gate.closed ? '关闭' : '打开'}</div>`;
  html += `<div style="font-size:13px;color:#555">价格因子:${gate.priceDowntrend ? '下跌趋势' : '正常'} ｜ 货币因子:${gate.monetaryTight ? '紧缩(手动设定)' : '中性/宽松(手动设定)'}${gate.closed ? ' ｜ 多头信号已降分,最多试探仓' : ''}</div>`;

  if (alerts.length) {
    const lines = others.map((a) => esc(a.text));
    if (movers.length) lines.push(`${mvShort}涨跌超过阈值的标的 ${movers.length} 个(见下表)`);
    html += `<div style="margin:14px 0;padding:10px 12px;background:#fff7e6;border-left:4px solid #f0a020;font-size:13px">
      <b>本次触发的提醒</b><ul style="margin:6px 0 0;padding-left:18px">${lines.map((l) => `<li>${l}</li>`).join('')}</ul></div>`;
  }
  if (movers.length) {
    const link = (m) => `<a href="https://www.coingecko.com/en/coins/${encodeURIComponent(m.id)}" style="color:#111;font-weight:700">${esc(m.s)}</a>`;
    const MAX_ROWS = 20;
    const mcap = (v) => !v ? '—' : v >= 1e9 ? `$${(v / 1e9).toFixed(1)}B` : `$${(v / 1e6).toFixed(0)}M`;
    const warn = (m) => (m.warn || []).length ? ` <span style="color:#c0392b;font-size:11px">⚠${esc(m.warn.join('/'))}</span>` : '';
    html += h2(`短时异动(${movers.length})`);
    html += table(['标的', '价格', mvShort, '24h', '7d', '市值', '标记'], movers.slice(0, MAX_ROWS).map((m) =>
      [link(m) + warn(m), `$${fmtPrice(m.p)}`, pctHtml(m.c1h), pctHtml(m.c24), pctHtml(m.c7), mcap(m.mc), esc((m.tags || []).join(' ') || '—')]));
    if (movers.length > MAX_ROWS) html += `<div style="font-size:12px;color:#777;margin:-8px 0 8px">按幅度只列前 ${MAX_ROWS} 个,另有 ${movers.length - MAX_ROWS} 个未列出。</div>`;
    html += `<div style="font-size:12px;color:#777;margin:-8px 0 12px">${snap.move?.src === 'scan' ? `口径:本次价格对比 ${snap.move.min} 分钟前那次云端扫描的价格,是实际发生的涨跌。` : '口径:没有可用的上一次扫描作参照,本次用的是 CoinGecko 的1小时涨跌字段,更新比价格慢,可能已过期。'}只说明"正在动",不是买卖信号。⚠NANO/MICRO = 市值低于5000万/1.5亿美元,极易插针。</div>`;
  }

  // ---- v6.0: 盯盘(价位/持仓) ----
  const board = snap.board || { levels: [], positions: [], majors: [] };
  if (board.levels.length) {
    html += h2('盯盘价位');
    html += table(['标的', '条件', '现价', '距离', '备注'], board.levels.map((L) => [
      `<b>${esc(L.s)}</b>`, `${L.dir === 'below' ? '跌破' : '站上'} $${fmtPrice(L.price)}`, `$${fmtPrice(L.p)}`,
      L.hit ? '<b style="color:#b26a00">已触发</b>' : pctHtml(L.dist), `<span style="color:#555;font-size:12px">${esc(L.note)}</span>`]));
  }
  if (board.positions.length) {
    html += h2('持仓');
    html += table(['标的', '方向', '入场', '现价', '盈亏', '止损 / 目标', '标记'], board.positions.map((P) => [
      `<b>${esc(P.s)}</b>`, `${P.side === 'long' ? '多' : '空'}${P.lev > 1 ? ' ' + P.lev + 'x' : ''}`, `$${fmtPrice(P.entry)}`, `$${fmtPrice(P.p)}`, pctHtml(P.pnl),
      `${P.stop ? '$' + fmtPrice(P.stop) : '—'} / ${P.target ? '$' + fmtPrice(P.target) : '—'}`, esc(P.tags.join(' ') || '—')]));
  }

  // ---- v6.2: 公告盯梢(英伟达等)的当前状态 ----
  if (watch?.status && Object.keys(watch.status).length) {
    html += h2('公告盯梢');
    const rows = [];
    for (const [tk, st] of Object.entries(watch.status)) {
      for (const e of st.expect || []) {
        const s2 = e.filed ? `<b style="color:${e.onTime ? '#0a7d4b' : '#c0392b'}">已提交${e.onTime ? '(按时)' : '(逾期)'}</b> ${esc(e.filedOn)}`
          : e.missed ? '<b style="color:#c0392b">截止已过,仍未提交</b>' : `未提交,距截止约 ${e.hoursLeft ?? '—'} 小时`;
        rows.push([`<b>${esc(st.name || tk)}</b>`, esc(e.note || e.form), s2]);
      }
      const crit = (st.recent || []).filter((f) => /^8-K/.test(f.form) && f.items.some((i) => ['4.01', '4.02', '3.01'].includes(i)));
      rows.push([`<b>${esc(st.name || tk)}</b>`, '近期重大8-K(审计师变更/财报不可依赖/不合规)', crit.length ? `<b style="color:#c0392b">${crit.map((f) => esc(f.filed + ' 第' + f.items.join(',') + '项')).join('；')}</b>` : '无']);
    }
    const ok = Object.values(watch.sources || {}).every((v) => v.ok);
    html += table(['公司', '事项', '状态'], rows);
    html += `<div style="font-size:12px;color:#777;margin:-8px 0 12px">最近检查 ${esc(bjTime(watch.lastCheck))}(北京),每5分钟一次${ok ? '' : ';<span style="color:#c0392b">部分数据源本次没连上</span>'}。有新情况会单独发"盯梢"邮件。</div>`;
  }

  html += h2('宏观');
  html += table(['', '价格', mvShort, '24h', '7d', '30d', 'RSI'], [snap.btc, snap.eth].filter(Boolean).map((x) =>
    [`<b>${esc(x.s)}</b>`, `$${fmtPrice(x.p)}`, x.c1h == null ? '—' : pctHtml(x.c1h), pctHtml(x.c24), pctHtml(x.c7), pctHtml(x.c30), x.rsi]));

  // ---- v6.0: 主流币衍生品 ----
  if (snap.dvInfo && board.majors.some((m) => m.fr != null || m.oi)) {
    const names = { hl: 'Hyperliquid', okx: 'OKX', bybit: 'Bybit', binance: 'Binance' };
    const usd = (v) => (!v ? '—' : v >= 1e9 ? `$${(v / 1e9).toFixed(2)}B` : `$${(v / 1e6).toFixed(0)}M`);
    const fr = (v) => (v == null ? '—' : `<span style="color:${v >= 0 ? '#0a7d4b' : '#c0392b'}">${v >= 0 ? '+' : ''}${(v * 100).toFixed(4)}%</span>`);
    html += h2('主流币衍生品');
    html += table(['标的', '资金费率/8h', '年化', '持仓量', '持仓24h', '多空比'], board.majors.map((m) => [
      `<b>${esc(m.s)}</b>`, fr(m.fr), m.fr == null ? '—' : `${m.fr >= 0 ? '+' : ''}${(m.fr * 3 * 365 * 100).toFixed(0)}%`, usd(m.oi),
      m.dOi24 == null ? '—' : pctHtml(m.dOi24), m.ls == null ? '—' : m.ls.toFixed(2)]));
    html += `<div style="font-size:12px;color:#777;margin:-8px 0 12px">数据:${esc(snap.dvInfo.sources.map((k) => names[k] || k).join(' + '))}。费率为正=多头付钱给空头;多空比是账户数口径。只陈列,不参与模式判定。</div>`;
  }

  // ---- v6.0: 信号战绩(只在定时简报里放) ----
  if (isDigest && ledger) {
    html += h2('信号战绩(相对BTC)');
    const typeName = { _long: '多头标记', _avoid: '回避标记', _short: '偏空标记' };
    const rows = [];
    for (const h of ledger.horizons || []) for (const k of ['_long', '_avoid', '_short']) {
      const a = ledger.seg?.all?.[h]?.[k]; if (!a) continue;
      const t50 = ledger.seg?.top50?.[h]?.[k], rest = ledger.seg?.rest?.[h]?.[k];
      const cell = (r) => (r ? `${r.win}% <span style="color:#888">(${r.n})</span>` : '—');
      rows.push([`${h}天后`, typeName[k], cell(a), pctHtml(a.ex), cell(t50), cell(rest)]);
    }
    const since = ledger.since ? bjTime(ledger.since).slice(0, 10).replace(/\/$/, '') : '—';
    if (rows.length) {
      html += table(['期限', '类型', '正确率(样本)', '平均超额', '前50', '50名以后'], rows);
      html += `<div style="font-size:12px;color:#777;margin:-8px 0 12px">正确率:多头标记跑赢BTC算对,回避/偏空标记跑输BTC算对,50%等于抛硬币。样本少于20不足以下结论。账本自 ${esc(since)} 起共 ${ledger.entries} 条,${ledger.pending} 条未到期。</div>`;
    } else {
      html += `<div style="font-size:13px;color:#777;margin-bottom:12px">账本自 ${esc(since)} 起已记 ${ledger.entries} 条(其中 ${ledger.init} 条是建档时已有的标记),还没有到期的结果;1天期的最早明天出现。</div>`;
    }
  }

  html += h2(`SRR 4/4 结构性重估(${snap.srr.length})`);
  html += snap.srr.length ? table(patHead, patRows(snap.srr, 10))
    : `<div style="font-size:13px;color:#777;margin-bottom:12px">本次无。SRR是总闸关闭期间唯一的放行通道,为空说明没有标的同时满足四项。</div>`;

  html += h2(`多头候选 Top ${Math.min(6, snap.longs.length)}(共${snap.longs.length})`);
  html += snap.longs.length ? table(patHead, patRows(snap.longs, 6)) : `<div style="font-size:13px;color:#777;margin-bottom:12px">本次无。</div>`;

  const risk = [...snap.avoid, ...snap.shorts].sort((a, b) => b.score - a.score);
  html += h2(`回避 / 偏空 Top ${Math.min(8, risk.length)}(共${risk.length})`);
  html += risk.length ? table(patHead, patRows(risk, 8)) : `<div style="font-size:13px;color:#777;margin-bottom:12px">本次无。</div>`;

  if (snap.watch?.length) {
    html += h2('自选');
    html += table(['标的', '价格', '24h', '7d', 'RSI', '标记'], snap.watch.map((w) =>
      [`<b>${esc(w.s)}</b>`, `$${fmtPrice(w.p)}`, pctHtml(w.c24), pctHtml(w.c7), w.rsi, esc(w.tags.join(' ') || '—')]));
  }

  html += h2('完整扫描报告');
  html += `<pre style="white-space:pre-wrap;word-break:break-word;font-size:12px;background:#f6f6f6;padding:12px;border-radius:4px;font-family:Menlo,Consolas,monospace">${esc(snap.report)}</pre>`;
  html += `<div style="font-size:11px;color:#999;margin-top:14px;border-top:1px solid #eee;padding-top:8px">
    云端定时任务自动生成,判定逻辑与App为同一份代码。价格是 CoinGecko 在扫描时刻的快照,下单前以交易所App为准。
    货币闸和自选在仓库的 cloud/config.json 里设置,与手机App里的开关互不同步。</div></div>`;

  const text = `${subject}\n\n${alerts.map((a) => '⚠ ' + a.text).join('\n')}${alerts.length ? '\n\n' : ''}${snap.report}`;
  return { subject, html, text };
}

async function sendEmail(mail, snap) {
  if (DRY) {
    await fs.mkdir(path.join(ROOT, 'out'), { recursive: true });
    await fs.writeFile(path.join(ROOT, 'out', 'email.html'), `<!-- ${mail.subject} -->\n${mail.html}`);
    await fs.writeFile(path.join(ROOT, 'out', 'email.txt'), mail.text);
    console.log(`[DRY RUN] 未发信。主题:${mail.subject}\n          邮件已写入 out/email.html`);
    return true;
  }
  const missing = ['SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'MAIL_TO'].filter((k) => !env[k]);
  if (missing.length) {
    console.log(`::warning::邮件未配置(缺 ${missing.join(', ')}),本次跳过发信。扫描结果仍会保存。`);
    return false;
  }
  const port = Number(env.SMTP_PORT || 465);
  const transport = nodemailer.createTransport({
    host: env.SMTP_HOST, port, secure: port === 465,
    auth: { user: env.SMTP_USER, pass: env.SMTP_PASS },
  });
  const stamp = snap.time.slice(0, 16).replace(/[:T]/g, '-');
  await transport.sendMail({
    from: env.MAIL_FROM || `"QUANT Terminal" <${env.SMTP_USER}>`,
    to: env.MAIL_TO,
    subject: mail.subject, text: mail.text, html: mail.html,
    attachments: [{ filename: `quant-scan-${stamp}.md`, content: snap.report, contentType: 'text/markdown; charset=utf-8' }],
  });
  console.log(`邮件已发送。主题:${mail.subject}`);
  return true;
}

/* ---------- 主流程 ---------- */
const pubCfg = await readJson(path.join(ROOT, 'cloud', 'config.json'), {}), priv = readPrivate(env);
const cfg = ['watchlist', 'positions', 'levels'].some((k) => priv[k]?.length)
  ? { ...pubCfg, ...Object.fromEntries(['watchlist', 'positions', 'levels'].map((k) => [k, [...(pubCfg[k] || []), ...(priv[k] || [])]])) } : pubCfg;
const prev = await readJson(path.join(DATA, 'latest.json'));
const state = await readJson(path.join(DATA, 'state.json'), {});

const slot = dueDigestSlot(cfg, state);
const watch = await readJson(path.join(DATA, 'watch.json'));   // v6.2: 盯梢状态(由接力等待期间的 watch.mjs 写入)

// ---- v6.0: 衍生品。抓不到不影响扫描,报告里那一段不出现而已 ----
let derivs = null;
if (env.QS_MOCK_DERIVS) derivs = await readJson(env.QS_MOCK_DERIVS);
else if (!env.QS_MOCK) {
  try { derivs = await fetchDerivs({ majors: cfg.majors || ['btc', 'eth', 'sol', 'bnb', 'xrp'] }); }
  catch (e) { console.log(`::warning::衍生品数据抓取失败: ${e.message}`); }
}
if (derivs && Object.keys(derivs.coins || {}).length) {
  const hist = withOiChange(derivs, await readJson(path.join(DATA, 'derivs-hist.json'), []));
  // 写盘的版本去掉分交易所明细,只留持仓量100万美元以上的,控制文件体积
  const slim = {};
  for (const [k, c] of Object.entries(derivs.coins)) if (c.oi >= 1e6) slim[k] = { fr: c.fr, oi: c.oi, px: c.px, ...(c.dOi24 != null ? { dOi24: c.dOi24 } : {}), ...(c.dOi1 != null ? { dOi1: c.dOi1 } : {}), ...(c.ls != null ? { ls: +c.ls.toFixed(2) } : {}) };
  derivs = { time: env.QS_NOW ? now.toISOString() : derivs.time, sources: derivs.sources, lsFrom: derivs.lsFrom, majors: derivs.majors, coins: slim };
  await fs.mkdir(DATA, { recursive: true });
  await fs.writeFile(path.join(DATA, 'derivs.json'), JSON.stringify(derivs));
  await fs.writeFile(path.join(DATA, 'derivs-hist.json'), JSON.stringify(hist));
  const okSrc = Object.entries(derivs.sources).filter(([k, v]) => v.ok && !k.startsWith('ls_')).map(([k]) => k);
  console.log(`衍生品:${Object.keys(slim).length} 个币,来源 ${okSrc.join('+') || '无'},多空比来源 ${derivs.lsFrom || '无'}`);
} else derivs = null;

const { snap, active, fresh, message, pubSnap, pubFresh, keys } = await runScan(cfg, prev, state, !!slot, derivs, pubCfg, priv);
console.log(`扫描完成(Top${snap.pool}):${snap.regime} · BTC $${fmtPrice(snap.btc?.p)} · 覆盖${snap.covered} · SRR ${snap.srr.length} · 多头${snap.longs.length} · 回避/偏空${snap.avoid.length + snap.shorts.length}`);

const shouldSend = FORCE || fresh.length > 0 || !!slot;
console.log(`提醒:${fresh.length}条新触发 / ${active.length}条处于触发状态;简报时段:${slot ? '到点' : '未到'};${shouldSend ? '发邮件' : '不发邮件'}`);

// ---- v6.0: 信号账本。出错不影响邮件和扫描结果 ----
let ledger = null;
try {
  ledger = await updateLedger({
    dir: path.join(DATA, 'ledger'), snap: pubSnap, log: console.log,
    fetchPrices: async (ids) => {   // 掉出扫描池的币单独查价
      if (env.QS_MOCK) return {};
      const out = {};
      for (let i = 0; i < ids.length; i += 100) {
        const res = await fetch(`https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids=${ids.slice(i, i + 100).map(encodeURIComponent).join(',')}`,
          { headers: { Accept: 'application/json', ...(env.CG_DEMO_KEY ? { 'x-cg-demo-api-key': env.CG_DEMO_KEY } : {}) } });
        if (!res.ok) throw new Error(`CoinGecko ${res.status}`);
        for (const [id, v] of Object.entries(await res.json())) if (v?.usd > 0) out[id] = v.usd;
      }
      return out;
    },
  });
} catch (e) { console.log(`::warning::账本更新失败: ${e.message}`); }

let sent = false, sendError = null;
if (shouldSend) {
  // 发信失败(密码错、SMTP被拒等)不能连扫描结果一起丢:先记下错误,结果照常保存,最后再让任务标红
  try { sent = await sendEmail(buildEmail(snap, fresh, !!slot, state.lastRun, ledger, watch), snap); }
  catch (e) { sendError = e; console.log(`::error::邮件发送失败: ${e.message}`); }
}

await fs.mkdir(path.join(DATA, 'reports'), { recursive: true });
await fs.writeFile(path.join(DATA, 'latest.json'), JSON.stringify({ ...pubSnap, alerts: pubFresh.map((a) => a.text), emailed: sent }));
if (message) {   // App的消息列表读这个文件;只留最近100条
  const msgs = await readJson(path.join(DATA, 'messages.json'), []);
  await fs.writeFile(path.join(DATA, 'messages.json'), JSON.stringify([message, ...(Array.isArray(msgs) ? msgs : [])].slice(0, 100), null, 1));
}
await fs.writeFile(path.join(DATA, 'state.json'), JSON.stringify({
  // 邮件没发出去(未配置/失败)就不记账,下次还会补发
  lastDigestSlot: slot && (sent || DRY) ? slot : (state.lastDigestSlot || null),
  activeAlertKeys: keys,
  lastRun: now.toISOString(),
}, null, 1));
if (slot) {   // 简报时段的完整报告留档,文件名和App里"下载.md"一致,方便日后复盘
  const stamp = snap.time.slice(0, 16).replace(/[:T]/g, '-');
  await fs.writeFile(path.join(DATA, 'reports', `quant-scan-${stamp}.md`), pubSnap.report);
}
if (sendError) process.exitCode = 1;
