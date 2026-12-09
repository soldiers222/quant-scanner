// QUANT Terminal — 公司公告盯梢(v6.2)
//
// 盯两类东西,一有动静立刻发邮件,并写进 App 的消息列表:
//   1) SEC 官方申报(EDGAR,权威):季报是否交了、是否逾期;8-K 里的审计师变更(4.01)、
//      财报不可依赖(4.02)、交易所不合规通知(3.01)、高管变动(5.02);延期通知(NT 10-Q/10-K)。
//   2) 新闻搜索(Google News,线索):标题同时命中关键词才算,标为"未经官方文件确认"。
//      审计师辞任按规定要在4个工作日内发8-K,新闻往往更早,所以两路都要。
//
// 用法:
//   node cloud/watch.mjs --once                 查一次
//   node cloud/watch.mjs --until <unix秒> --every 5   每5分钟查一次,直到指定时间(接力等待期间用)
// 环境变量:SMTP_* / MAIL_TO(同扫描)、SEC_USER_AGENT(可选,SEC要求声明来源)、
//   WATCH_GIT=1(有新提醒时立刻提交推送,App能马上看到)、QS_DRY_RUN=1(不发信)、QS_DATA_DIR、
//   QS_WATCH_MOCK_EDGAR / QS_WATCH_MOCK_NEWS(离线测试用的样例文件)、QS_NOW(测试用"现在")
import nodemailer from 'nodemailer';
import fs from 'node:fs/promises';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const env = process.env;
const DATA = env.QS_DATA_DIR || path.join(ROOT, 'data');
const STATE_FILE = path.join(DATA, 'watch.json');
const MSG_FILE = path.join(DATA, 'watch-messages.json');
const UA = env.SEC_USER_AGENT || 'quant-scanner/6.2 (+https://github.com/soldiers222/quant-scanner)';
const nowMs = () => (env.QS_NOW ? new Date(env.QS_NOW).getTime() : Date.now());

const readJson = async (p, fb) => { try { return JSON.parse(await fs.readFile(p, 'utf8')); } catch { return fb; } };
async function getText(url, headers = {}) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 20_000);
  try {
    const r = await fetch(url, { headers: { 'User-Agent': UA, ...headers }, signal: ctl.signal });
    if (!r.ok) { const e = new Error(`HTTP ${r.status}`); e.status = r.status; throw e; }
    return await r.text();
  } finally { clearTimeout(t); }
}

/* ---------- EDGAR ---------- */
// 8-K 事项编号 → 含义与级别(crit=立刻报警, imp=重要)
const ITEMS = {
  '4.01': ['审计师变更(辞任/解聘/更换)', 'crit'],
  '4.02': ['此前发布的财报不可再依赖(可能重述)', 'crit'],
  '3.01': ['收到交易所不合规/退市相关通知', 'crit'],
  '5.02': ['董事或高管变动', 'imp'],
  '2.06': ['重大资产减值', 'imp'],
};
async function fetchEdgar(co) {
  const raw = env.QS_WATCH_MOCK_EDGAR ? await fs.readFile(env.QS_WATCH_MOCK_EDGAR, 'utf8')
    : await getText(`https://data.sec.gov/submissions/CIK${co.cik.padStart(10, '0')}.json`, { Accept: 'application/json' });
  const j = JSON.parse(raw), r = j.filings?.recent;
  if (!r?.accessionNumber) throw new Error('返回结构不符');
  const cikNum = String(Number(co.cik));
  return r.accessionNumber.map((acc, i) => ({
    acc, form: r.form[i], filed: r.filingDate[i], accepted: r.acceptanceDateTime?.[i] || '', period: r.reportDate?.[i] || '',
    items: String(r.items?.[i] || '').split(',').map((x) => x.trim()).filter(Boolean),
    url: `https://www.sec.gov/Archives/edgar/data/${cikNum}/${acc.replace(/-/g, '')}/${r.primaryDocument?.[i] || ''}`,
  })).slice(0, 60);
}
function edgarAlerts(co, filings, st, firstRun) {
  const out = [], seen = new Set(st.seen || []);
  const recentMs = 7 * 86400_000;
  for (const f of filings) {
    if (seen.has(f.acc)) continue;
    // 第一次运行只建立基线:7天以前的旧申报不报,但7天内的重大事项照报,免得刚好错过
    const old = nowMs() - new Date(f.filed + 'T00:00:00Z').getTime() > recentMs;
    if (firstRun && old) continue;
    const link = f.url;
    if (/^8-K/.test(f.form)) {
      for (const it of f.items) {
        const m = ITEMS[it]; if (!m) continue;
        if (firstRun && m[1] !== 'crit') continue;
        out.push({ key: `${co.ticker}:${f.acc}:${it}`, level: m[1], title: `${co.name}:${m[0]}(8-K 第${it}项)`, lines: [`申报日 ${f.filed},8-K 事项 ${f.items.join(', ')}`], link });
      }
    } else if (/^NT 10-[QK]/.test(f.form)) {
      out.push({ key: `${co.ticker}:${f.acc}`, level: 'imp', title: `${co.name}:提交了延期通知 ${f.form}`, lines: [`申报日 ${f.filed},所涉期间 ${f.period || '—'}`], link });
    } else if (/^10-[QK]\/A/.test(f.form)) {
      out.push({ key: `${co.ticker}:${f.acc}`, level: 'imp', title: `${co.name}:提交了修正版 ${f.form}`, lines: [`申报日 ${f.filed},所涉期间 ${f.period || '—'}`], link });
    }
  }
  // 预期中的季报/年报:交了没有、按时没有
  const exp = [];
  for (const e of co.expect || []) {
    const hit = filings.find((f) => f.form === e.form && f.period === e.period);
    const dueMs = new Date(e.deadline).getTime(), dueDate = new Date(dueMs - 5 * 3600_000).toISOString().slice(0, 10); // 截止日(美东)
    const s = { form: e.form, period: e.period, note: e.note || '', deadline: e.deadline, filed: !!hit };
    if (hit) {
      s.filedOn = hit.filed; s.onTime = hit.filed <= dueDate; s.link = hit.url;
      out.push({ key: `${co.ticker}:expect:${e.form}:${e.period}:filed`, level: s.onTime ? 'imp' : 'crit',
        title: `${co.name}:${e.note || e.form}已提交${s.onTime ? '(按时)' : '(已过截止日,属逾期提交)'}`,
        lines: [`申报日 ${hit.filed},表格 ${hit.form},期间 ${hit.period}`, '要看的:调查是否有结论、有无营收调整、有无出口管制相关的或有负债'], link: hit.url });
    } else if (nowMs() > dueMs + 15 * 60_000) {
      s.missed = true;
      out.push({ key: `${co.ticker}:expect:${e.form}:${e.period}:missed`, level: 'crit',
        title: `${co.name}:${e.note || e.form}截止时间已过,SEC系统里仍未见提交`,
        lines: [`截止 ${new Date(dueMs).toISOString().replace('T', ' ').slice(0, 16)} UTC(北京时间 ${new Date(dueMs + 8 * 3600_000).toISOString().replace('T', ' ').slice(0, 16)})`,
          '按惯例:交易所会发不合规通知(公司须以8-K第3.01项披露),60天内交整改计划,最长180天内补交;退市还很远,冲击主要在信号'] });
    } else {
      s.hoursLeft = +((dueMs - nowMs()) / 3600_000).toFixed(1);
    }
    exp.push(s);
  }
  return { alerts: out, expect: exp };
}

/* ---------- 新闻(Google News RSS) ---------- */
const decode = (s) => String(s || '').replace(/<!\[CDATA\[|\]\]>/g, '').replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').trim();
async function fetchNews(q) {
  const zh = /[一-鿿]/.test(q.q);
  const url = `https://news.google.com/rss/search?q=${encodeURIComponent(q.q + ' when:2d')}&` + (zh ? 'hl=zh-CN&gl=CN&ceid=CN:zh-Hans' : 'hl=en-US&gl=US&ceid=US:en');
  const xml = env.QS_WATCH_MOCK_NEWS ? await fs.readFile(env.QS_WATCH_MOCK_NEWS, 'utf8') : await getText(url, { Accept: 'application/rss+xml' });
  return [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].map((m) => {
    const g = (tag) => decode((m[1].match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`)) || [])[1]);
    return { title: g('title'), link: g('link'), pub: g('pubDate'), source: g('source') };
  });
}
// 推测性标题(如果…会怎样、会不会)不算;"据报/考虑/传闻"这类保留,但标成传闻、降一级
const SPECULATIVE = /\b(if|could|would|might|whether|what happens|what if|should)\b|\?|？|如果|若|会不会|是否/i;
const RUMOR = /reportedly|weigh|consider|mull|explor|plans? to|may |rumou?r|sources say|据报|据悉|考虑|传闻|恐|拟|或将|可能/i;
function newsMatch(rule, it, maxAgeH) {
  const t = it.title;
  if (!(rule.all || []).every((p) => new RegExp(p, 'i').test(t))) return false;
  if (SPECULATIVE.test(t)) return false;
  const age = nowMs() - new Date(it.pub).getTime();
  return !(age > maxAgeH * 3600_000);
}

/* ---------- 一次检查 ---------- */
export async function checkOnce(cfg, st, { news = true } = {}) {
  const w = cfg.watch || {};
  // 分开判断:SEC 以前一直没连上(已见列表为空)时,第一次连上也按"首次"处理,只报7天内的重大事项,不把旧申报全推一遍
  const firstRun = !(st.seen && st.seen.length);
  const newsFirst = !(st.newsSeen && st.newsSeen.length);
  const alerts = [], status = {}, sources = {};
  const seenAll = new Set(st.seen || []);
  for (const co of w.edgar || []) {
    try {
      const filings = await fetchEdgar(co);
      const r = edgarAlerts(co, filings, st, firstRun);
      alerts.push(...r.alerts);
      filings.forEach((f) => seenAll.add(f.acc));
      status[co.ticker] = { name: co.name, expect: r.expect,
        recent: filings.slice(0, 6).map((f) => ({ form: f.form, filed: f.filed, items: f.items, link: f.url })) };
      sources[`edgar:${co.ticker}`] = { ok: true, n: filings.length };
    } catch (e) {
      sources[`edgar:${co.ticker}`] = { ok: false, err: String(e.message || e).slice(0, 100) };
      status[co.ticker] = st.status?.[co.ticker] || { name: co.name };   // 这次没取到就沿用上次的状态
    }
  }
  const newsSeen = new Set(st.newsSeen || []), newsHits = [];
  // 新闻源对频繁请求会回 429:新闻每15分钟查一次(SEC仍每5分钟),几路之间错开3秒,被限流就等10秒再试一次
  if (!news) {
    for (const [k, v] of Object.entries(st.sources || {})) if (k.startsWith('news:')) sources[k] = v;
    newsHits.push(...(st.news || []));
  }
  for (const rule of news ? (w.news || []) : []) {
    try {
      await new Promise((r) => setTimeout(r, env.QS_WATCH_MOCK_NEWS ? 0 : 3000));
      let items;
      try { items = await fetchNews(rule); }
      catch (e) { if (e.status !== 429) throw e; await new Promise((r) => setTimeout(r, 10_000)); items = await fetchNews(rule); }
      sources[`news:${rule.label}`] = { ok: true, n: items.length };
      // 第一次运行只报24小时内的,免得把前几天的旧闻一股脑推过来
      for (const it of items.filter((x) => newsMatch(rule, x, newsFirst ? 24 : 48))) {
        const id = it.title.toLowerCase().replace(/\s+-\s+[^-]+$/, '').slice(0, 120);   // 同一标题不同转载算一条
        newsHits.push({ label: rule.label, ...it });
        if (newsSeen.has(id)) continue;
        newsSeen.add(id);
        const rumor = RUMOR.test(it.title);
        alerts.push({ key: `news:${id}`, level: rumor ? 'imp' : (rule.level || 'imp'), title: `${rumor ? '传闻' : '新闻线索'}:${rule.label}`,
          lines: [it.title, `${it.source || ''} · ${it.pub}`, rumor ? '(标题本身是"据报/考虑"之类的说法,不是既成事实;以SEC申报为准)' : '(新闻,未经官方文件确认;以SEC申报为准)'], link: it.link });
      }
    } catch (e) { sources[`news:${rule.label}`] = { ok: false, err: String(e.message || e).slice(0, 100) }; }
  }
  const alerted = new Set(st.alerted || []);
  const fresh = alerts.filter((a) => !alerted.has(a.key));
  fresh.forEach((a) => alerted.add(a.key));
  const next = {
    lastCheck: new Date(nowMs()).toISOString(), sources, status,
    news: newsHits.slice(0, 10),
    seen: [...seenAll].slice(-400), newsSeen: [...newsSeen].slice(-400), alerted: [...alerted].slice(-400),
  };
  return { fresh, next };
}

/* ---------- 报告:邮件 + App消息 + 推送 ---------- */
const esc = (s) => String(s ?? '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
async function report(fresh) {
  const crit = fresh.filter((a) => a.level === 'crit');
  const time = new Date(nowMs()).toISOString();
  const head = (crit[0] || fresh[0]).title;
  const subject = `${crit.length ? '🚨' : '🔔'} 盯梢:${head}${fresh.length > 1 ? ` 等${fresh.length}条` : ''}`;
  const html = `<div style="font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;max-width:640px;color:#222;line-height:1.6">
    <div style="font-size:12px;color:#888">QUANT 盯梢 · ${esc(new Date(nowMs() + 8 * 3600_000).toISOString().replace('T', ' ').slice(0, 16))} 北京</div>
    ${fresh.map((a) => `<div style="margin:12px 0;padding:10px 12px;border-left:4px solid ${a.level === 'crit' ? '#c0392b' : '#f0a020'};background:${a.level === 'crit' ? '#fdecea' : '#fff7e6'}">
      <div style="font-weight:700">${esc(a.title)}</div>${a.lines.map((l) => `<div style="font-size:13px;color:#444">${esc(l)}</div>`).join('')}
      ${a.link ? `<div style="font-size:13px;margin-top:4px"><a href="${esc(a.link)}">查看原文</a></div>` : ''}</div>`).join('')}
    <div style="font-size:11px;color:#999">SEC 申报为官方信息;新闻线索未经确认。本邮件由 GitHub 上的定时任务自动发出。</div></div>`;
  const text = fresh.map((a) => `${a.title}\n${a.lines.join('\n')}\n${a.link || ''}`).join('\n\n');

  // App 消息列表(和扫描消息同一格式)
  const msg = { id: `watch:${time}`, time, src: 'watch', kind: 'alert', title: subject.replace(/^.. 盯梢:/, '盯梢:'), lines: fresh.length > 1 ? fresh.flatMap((a) => [a.title, ...a.lines.slice(0, 1)]) : fresh[0].lines.slice(0, 3), keys: fresh.map((a) => a.key) };
  const msgs = await readJson(MSG_FILE, []);
  await fs.writeFile(MSG_FILE, JSON.stringify([msg, ...(Array.isArray(msgs) ? msgs : [])].slice(0, 100), null, 1));

  if (env.QS_DRY_RUN === '1') {
    await fs.mkdir(path.join(ROOT, 'out'), { recursive: true });
    await fs.writeFile(path.join(ROOT, 'out', 'watch-email.html'), `<!-- ${subject} -->\n${html}`);
    console.log(`[DRY RUN] 盯梢提醒未发信:${subject}`);
    return;
  }
  const miss = ['SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'MAIL_TO'].filter((k) => !env[k]);
  if (miss.length) { console.log(`::warning::邮件未配置(缺 ${miss.join(', ')})`); return; }
  const port = Number(env.SMTP_PORT || 465);
  const t = nodemailer.createTransport({ host: env.SMTP_HOST, port, secure: port === 465, auth: { user: env.SMTP_USER, pass: env.SMTP_PASS } });
  await t.sendMail({ from: env.MAIL_FROM || `"QUANT 盯梢" <${env.SMTP_USER}>`, to: env.MAIL_TO, subject, html, text });
  console.log(`盯梢邮件已发送:${subject}`);
}
function gitPush(msg) {
  if (env.WATCH_GIT !== '1') return;
  for (let i = 0; i < 3; i++) {
    try {
      execSync(`git add data/watch.json data/watch-messages.json && (git diff --cached --quiet || git commit -q -m "${msg}") && git pull -q --rebase --autostash && git push -q`, { cwd: ROOT, stdio: 'pipe' });
      return;
    } catch (e) { console.log(`推送失败(第${i + 1}次): ${String(e.stderr || e.message).slice(0, 200)}`); try { execSync('git rebase --abort', { cwd: ROOT, stdio: 'pipe' }); } catch {} }
  }
}

async function runOnce(cfg, opts) {
  const st = await readJson(STATE_FILE, {});
  const { fresh, next } = await checkOnce(cfg, st, opts);
  await fs.mkdir(DATA, { recursive: true });
  await fs.writeFile(STATE_FILE, JSON.stringify(next, null, 1));
  const src = Object.entries(next.sources).map(([k, v]) => `${k}:${v.ok ? 'ok' : v.err}`).join(' ');
  console.log(`[${next.lastCheck}] 盯梢检查:${fresh.length} 条新提醒 | ${src}`);
  if (fresh.length) {
    try { await report(fresh); } catch (e) { console.log(`::error::盯梢邮件发送失败: ${e.message}`); }
    gitPush(`watch: ${fresh.length} alert(s) ${next.lastCheck.slice(0, 16)}`);
  }
  return { fresh, next };
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };
  const cfg = await readJson(path.join(ROOT, 'cloud', 'config.json'), {});
  if (!cfg.watch) { console.log('config.json 里没有 watch 设置,跳过'); process.exit(0); }
  const until = Number(arg('--until') || 0), every = Math.max(1, Number(arg('--every') || cfg.watch.everyMin || 5));
  let last, n = 0;
  const newsEvery = Math.max(1, Math.round((cfg.watch.newsEveryMin || 15) / every));
  do {
    try { last = await runOnce(cfg, { news: n++ % newsEvery === 0 }); } catch (e) { console.log(`::warning::盯梢检查出错: ${e.message}`); }
    const wait = Math.min(every * 60_000, until * 1000 - Date.now());
    if (!until || wait <= 0) break;
    await new Promise((r) => setTimeout(r, wait));
  } while (Date.now() < until * 1000);
  gitPush(`watch: status ${new Date().toISOString().slice(0, 16)}`);   // 收尾时把最新状态推上去
  if (process.argv.includes('--print') && last) console.log(JSON.stringify(last.next.status, null, 1));
}
