// 原油 + 地缘新闻检测:只做计算和取公开标题,不下单、不预测油价。盯盘和历史回放用同一份代码。
// 门槛随波动走(EWMA,滚动验证里明显好于固定窗口);两种原油同方向才算,防单个合约跳价。
export const OILS = ['BRENTOIL', 'WTIOIL'], NAME = { BRENTOIL: '布油', WTIOIL: 'WTI' };
export const MC = { half: 2 * 288, m15: { k: 5, min: 1.5 }, h1: { k: 4, min: 2.5 }, coolH: 4, extra: 2.5, newsWin: 30, newsMin: 8, newsX: 3, newsCoolH: 6, maxAgeMin: 20 };
const pct = (a, b) => (a / b - 1) * 100;
/* ---------- 原油 ---------- */
export class Oil {
  constructor(cfg = {}, st = {}) { this.c = { ...MC, ...cfg }; this.m = {}; this.v = {}; this.n = {}; this.last = st.olast ||= {}; this.p5 = {}; }
  ring(o, bars1) { this.m[o] = bars1.map((x) => [...x]); }                                   // 启动或重连后,用1分钟线补齐最近4.5小时
  seed(o, bars5) { if (!bars5.length) return; delete this.p5[o]; this.v[o] = this.n[o] = 0; for (const [t, c] of bars5) this.#vol(o, t, c); }                          // bars5: [收盘秒, 收盘价],5分钟
  #vol(o, t, c) { const g = this.p5[o]; if (g && t - g[0] < 300) return; if (g && t - g[0] <= 900) { const r = Math.max(-5, Math.min(5, pct(c, g[1]))), a = 1 - 0.5 ** (1 / this.c.half); const n = this.n[o] = (this.n[o] || 0) + 1, w = Math.max(a, 1 / n); this.v[o] = (1 - w) * (this.v[o] || 0) + w * r * r; } this.p5[o] = [t, c]; }
  add(o, t, c) { const q = this.m[o] ||= []; if (q.length && t - q.at(-1)[0] < 30) return; q.push([t, c]); while (q[0][0] < t - 16200) q.shift(); this.#vol(o, t, c); }
  chg(o, sec, t) { const q = this.m[o]; if (!q?.length || t - q.at(-1)[0] > 180) return null; let ref = null; for (const x of q) { if (x[0] <= t - sec) ref = x; else break; } return ref && t - sec - ref[0] < 300 ? pct(q.at(-1)[1], ref[1]) : null; }
  sig(o, sec) { return this.n[o] >= 288 ? Math.sqrt(this.v[o] * sec / 300) : null; }
  check(t) {
    const out = [];
    for (const [name, sec, g] of [['15分钟', 900, this.c.m15], ['1小时', 3600, this.c.h1]]) {
      const r = OILS.map((o) => this.chg(o, sec, t)), s = OILS.map((o) => this.sig(o, sec)); if (r.some((x) => x == null) || s.some((x) => x == null)) continue;
      const th = s.map((x) => Math.max(g.min, g.k * x)), i = Math.abs(r[0]) / th[0] >= Math.abs(r[1]) / th[1] ? 0 : 1, d = Math.sign(r[i]);
      if (Math.abs(r[i]) < th[i] || r[1 - i] * d < th[1 - i] / 2) continue;
      const k = d > 0 ? 'up' : 'dn', px = this.m[OILS[0]].at(-1)[1], l = this.last[k];
      if (l && t - l.t < this.c.coolH * 3600 && pct(px, l.px) * d < this.c.extra) continue;       // 4小时内同方向只在又走了2.5%时再报
      this.last[k] = { t, px }; out.push({ type: 'oil', t, d, win: name, pct: +r[i].toFixed(2), oil: NAME[OILS[i]], other: +r[1 - i].toFixed(2), px: Object.fromEntries(OILS.map((o) => [NAME[o], this.m[o].at(-1)[1]])), x: +(Math.abs(r[i]) / s[i]).toFixed(1) }); break;
    }
    return out;
  }
}
/* ---------- 新闻标题 ---------- */
const GEO = /\b(iran|iranian|iran's|tehran|hormuz|irgc|khamenei|saudi|aramco|qatar|kuwait|bahrain|uae|emirates|iraq|iraqi|israel|israeli|houthis?|red sea|kharg|gulf)\b/i, OIL = /\b(oil|crude|brent|wti|opec\+?|refiner(y|ies)|pipelines?|tankers?|petroleum)\b/i;
const HIT = /\b(air ?strikes?|strikes?|striking|struck|attack(s|ed|ing)?|missiles?|drones?|explosions?|blasts?|bomb(s|ed|ing|ings)?|retaliat\w+|war resumes|seiz\w+|blockade\w*|force majeure|shuts?|closes?|closed|halts? exports?|invad\w+)\b/i;
const PRE = /\b(weigh(s|ing)?|consider(s|ing)?|prepar(e|es|ing|ations?)|poised|ready to|imminent|evacuat\w+|withdraws?|ultimatum|deadline|threat\w*|warns?|warning|options?|could strike|may strike|set to|build-?up|urges citizens)\b/i;
const EASE = /\b(cease-?fire|truce|peace (deal|memorandum|agreement)|de-?escalat\w+|deal reached|agree(s|d)? (to|on)|signs?|reopen(s|ed|ing)?|call(s|ed) off|halt(s|ed)? (attacks?|strikes?|fighting)|lifts? sanctions|resum\w+ (transit|exports?|shipping|talks))\b/i;
const FAIL = /\b(collaps\w+|reject\w*|fail\w*|violat\w+|breach\w*|broke(n)?|shatter\w*|despite|end of|unravel\w*|breaks?|without|no (deal|ceasefire|truce)|vows?|demands?|calls? for|urges?)\b/i;
const CUT = /\b(cuts?|cutting|extends?)\b.*\b(output|production|supply)\b|\b(output|production|supply) cuts?\b|\b(inventories|stockpiles)\b.*\b(fall|drop|draw|decline|plunge)/i, ADD = /\b(raise|raises|hike|increase|increases|boost|boosts)\b.*\b(output|production|supply)\b|\b(inventories|stockpiles)\b.*\b(rise|rises|build|jump|surge)|\bstrategic reserve\b.*\brelease|\brelease\b.*\breserve/i;
export function classify(title) {       // 升级 / 预警 / 缓和 / 减产 / 增产 / null
  const g = GEO.test(title), o = OIL.test(title); if (!g && !o) return null; if (/\b(not|nothing|no) imminent|\bno (plans?|imminent)\b/i.test(title)) return null;
  if (o && ADD.test(title)) return '增产'; if (o && CUT.test(title) && !/forecast|demand/i.test(title)) return '减产'; if (EASE.test(title)) return !FAIL.test(title) ? '缓和' : HIT.test(title) ? '升级' : g ? '预警' : null;
  if (!g && !/hormuz|tanker|refiner|pipeline/i.test(title)) return null; if (PRE.test(title)) return '预警'; return HIT.test(title) ? '升级' : null;
}
const dec = (s) => s.replace(/<!\[CDATA\[|\]\]>/g, '').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
export function parse(xml, src) {        // RSS → [{t, title, src}];谷歌新闻标题末尾带“ - 媒体名”
  const out = []; for (const m of xml.matchAll(/<item[\s>]([\s\S]*?)<\/item>/g)) { const f = (k) => dec((m[1].match(new RegExp(`<${k}[^>]*>([\\s\\S]*?)</${k}>`)) || [])[1] || ''); let title = f('title'), s = f('source') || src; let pd = f('pubDate'); if (/^\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?$/.test(pd)) pd = pd.replace(' ', 'T') + 'Z'; const t = Date.parse(pd) / 1000; if (s && title.endsWith(` - ${s}`)) title = title.slice(0, -s.length - 3); if (title && Number.isFinite(t)) out.push({ t, title, src: s }); }
  return out;
}
const norm = (s) => s.toLowerCase().replace(/[^a-z0-9 ]/g, '').split(' ').slice(0, 9).join(' ');
export const KINDS = ['升级', '缓和', '预警'];
export class News {
  constructor(cfg = {}, st = {}) { this.c = { ...MC, warm: 24, ...cfg }; this.items = []; this.seen = new Map(); this.last = st.nlast ||= {}; this.h = st.nh ||= []; }   // nh: [[半小时编号, 升级, 缓和, 预警], …] 最近24小时
  add(list, now) { let n = 0; for (const x of list) { const k = `${x.src}|${norm(x.title)}`; if (this.seen.has(k) || x.t > now + 300 || x.t < now - 26 * 3600) continue; this.seen.set(k, x.t); const kind = classify(x.title); if (!kind) continue; this.items.push({ ...x, kind, at: now }); n++; } this.items.sort((a, b) => a.t - b.t); while (this.items.length && this.items[0].t < now - 26 * 3600) this.items.shift(); if (this.seen.size > 9000) for (const [k, t] of this.seen) if (t < now - 26 * 3600) this.seen.delete(k); return n; }
  count(kind, a, b) { const s = new Set(), h = new Set(); for (const x of this.items) if (x.kind === kind && x.t > a && x.t <= b) { const k = norm(x.title); if (h.has(k)) continue; h.add(k); s.add(x.src); } return s.size; }   // 不同媒体数;同一篇转载只算一次
  base(i, now) { const z = Math.floor(now / 1800), a = this.h.filter((x) => x[0] < z - 1 && x[0] >= z - 49).map((x) => x[i + 1]).sort((x, y) => x - y); return a.length >= this.c.warm ? a[a.length >> 1] : null; }      // 前24小时的中位数;不够12小时先不报
  check(now) {
    const out = [], z = Math.floor(now / 1800), N = KINDS.map((k) => this.count(k, now - this.c.newsWin * 60, now)); this.n = Object.fromEntries(KINDS.map((k, i) => [k, N[i]]));
    let r = this.h.at(-1); if (r?.[0] !== z) { r = [z, 0, 0, 0]; this.h.push(r); while (this.h.length > 52) this.h.shift(); } N.forEach((n, i) => { r[i + 1] = Math.max(r[i + 1], n); });
    for (const [i, kind] of KINDS.entries()) { const n = N[i], b = this.base(i, now); if (b == null || n < this.c.newsMin || n < this.c.newsX * b) continue; if (this.last[kind] && now - this.last[kind] < this.c.newsCoolH * 3600) continue; this.last[kind] = now; const h = new Set(), ex = this.items.filter((x) => x.kind === kind && x.t > now - this.c.newsWin * 60).reverse().filter((x) => { const k = norm(x.title); if (h.has(k)) return false; h.add(k); return true; }).slice(0, 5).map((x) => ({ t: x.t, src: x.src, title: x.title })); out.push({ type: 'news', t: now, kind, n, base: b, ex }); }
    return out;
  }
}
const GN = (q) => `https://news.google.com/rss/search?q=${encodeURIComponent(q)}&hl=en-US&gl=US&ceid=US:en`;
export const FEEDS = [['', GN('(Iran OR Hormuz OR Tehran) (strike OR strikes OR attack OR missiles OR explosions) when:1h')], ['', GN('(Iran OR Hormuz) (ceasefire OR truce OR deal OR talks OR embassy OR imminent) when:1h')], ['', GN('(oil OR crude OR OPEC) (price OR prices OR output OR tanker) when:1h')],
  ['CNBC', 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19836768'], ['BBC', 'https://feeds.bbci.co.uk/news/world/middle_east/rss.xml'], ['Al Jazeera', 'https://www.aljazeera.com/xml/rss/all.xml'], ['OilPrice', 'https://oilprice.com/rss/main']];
export async function pull(feeds = FEEDS) { const ok = [], bad = []; await Promise.all(feeds.map(async ([s, u]) => { try { const r = await fetch(u, { signal: AbortSignal.timeout(15000), headers: { 'User-Agent': 'Mozilla/5.0' } }); if (!r.ok) throw new Error(`HTTP ${r.status}`); ok.push(...parse(await r.text(), s)); } catch (e) { bad.push(`${s || '谷歌新闻'} ${e.message}`.slice(0, 60)); } })); return { ok, bad }; }

/* ---------- 合在一起:事件状态、模拟账、后续记录 ---------- */
const FEE = 0.09;                        // 进出各按吃单 0.045%
export class Macro {
  constructor(st, cfg = {}) { this.st = st; st.since ||= null; st.log ||= []; st.risk ||= null; for (const k of ['a', 'b']) st[k] ||= { pos: null, closed: [] }; this.oil = new Oil(cfg, st); this.news = new News(cfg, st); this.btc = []; }
  price(t, p) { const q = this.btc; if (q.length && t - q.at(-1)[0] < 30) return; q.push([t, p]); while (q[0][0] < t - 4500) q.shift(); }
  bchg(t) { const q = this.btc; if (!q.length || t - q.at(-1)[0] > 120) return null; let r = null; for (const x of q) { if (x[0] <= t - 3600) r = x; else break; } return r && t - 3600 - r[0] < 300 ? pct(q.at(-1)[1], r[1]) : null; }
  #log(e, t, p) { this.st.log.push({ t: Math.round(t), k: e.type === 'oil' ? `油${e.d > 0 ? '涨' : '跌'}` : e.kind, v: e.type === 'oil' ? e.pct : e.n, p }); if (this.st.log.length > 120) this.st.log.shift(); }
  // 每30秒左右调用一次。p=BTC现价。返回要发的提醒
  tick(t, p) {
    const S = this.st, out = []; S.since ||= new Date(t * 1000).toISOString();
    for (const x of S.log) for (const [k, m] of [['r15', 900], ['r60', 3600], ['r240', 14400], ['r1440', 86400]]) if (!(k in x) && t >= x.t + m) x[k] = t <= x.t + m + 900 ? +((p / x.p - 1) * 1e4).toFixed(1) : null;       // 停机错过就留空,不补编
    for (const [k, B] of [['a', S.a], ['b', S.b]]) if (B.pos && t >= B.pos.until) { const x = B.pos, late = t > x.until + 1800; B.closed.push({ t: x.t, d: x.d, entry: x.entry, exit: late ? null : p, pct: late ? null : +(x.d * pct(p, x.entry) - FEE).toFixed(3) }); if (B.closed.length > 300) B.closed.shift(); B.pos = null; B.lastT = Math.round(t); out.push({ type: 'book', k, what: late ? '作废' : '离场' }); }
    const b1 = this.bchg(t), o1 = this.oil.chg('BRENTOIL', 3600, t), sg = this.oil.sig('BRENTOIL', 3600), open = (B, k, d, h) => { if (B.pos || (B.lastIn && t - B.lastIn < 14400)) return; B.lastIn = Math.round(t); B.pos = { t: Math.round(t), d, entry: p, until: Math.round(t + h * 3600) }; out.push({ type: 'book', k, what: '进场' }); };
    if (b1 != null && o1 != null && sg != null) { if (o1 >= Math.max(2.5, 4 * sg) && b1 > -0.3) open(S.a, 'a', -1, 1); if (b1 <= -1.5 && o1 >= 1) open(S.b, 'b', 1, 24); }
    for (const e of this.oil.check(t)) { this.#log(e, t, p); this.#risk(e.d > 0, `${e.oil}${e.win}${e.pct > 0 ? '+' : ''}${e.pct}%`, t); out.push(e); }
    return out;
  }
  #risk(up, why, t) { if (up) this.st.risk = { since: this.st.risk && t < this.st.risk.until ? this.st.risk.since : Math.round(t), until: Math.round(t + 86400), why }; else this.st.risk = null; }
  headlines(list, t, p) { this.news.add(list, t); const ev = this.news.check(t); for (const e of ev) { this.#log(e, t, p); if (e.kind !== '预警') this.#risk(e.kind === '升级', `${e.n}家媒体报道升级`, t); } return ev; }
  lines(t) {                             // 给 BTC 急动提醒加背景
    const f = (o) => { const a = this.oil.chg(o, 900, t), b = this.oil.chg(o, 3600, t); return a == null || b == null ? null : `${NAME[o]} 15分钟 ${a >= 0 ? '+' : ''}${a.toFixed(1)}%、1小时 ${b >= 0 ? '+' : ''}${b.toFixed(1)}%`; }, o = OILS.map(f).filter(Boolean), n = this.news.n, R = this.st.risk, out = [];
    if (o.length) out.push(`同期原油:${o.join(';')}`); if (n) out.push(`近30分钟地缘新闻:升级 ${n.升级} 家、预警 ${n.预警} 家、缓和 ${n.缓和} 家媒体`); if (R && t < R.until) out.push(`事件风险:高(${R.why})`); return out;
  }
  now(t) { const r = (x) => (x == null ? null : +x.toFixed(2)); return { t: Math.round(t), 原油: Object.fromEntries(OILS.map((o) => [NAME[o], [this.oil.m[o]?.at(-1)?.[1] ?? null, r(this.oil.chg(o, 3600, t)), r(this.oil.sig(o, 3600))]])), 新闻: this.news.n || null, 新闻条数: this.news.items.length, 事件风险: this.st.risk && t < this.st.risk.until ? this.st.risk.why : null }; }
  daily(t) {
    const S = this.st, sum = (B) => { const c = B.closed.filter((x) => x.pct != null), n = c.length; return `${n} 笔${n ? `,赢 ${c.filter((x) => x.pct > 0).length},平均每笔 ${(c.reduce((a, x) => a + x.pct, 0) / n).toFixed(2)}%` : ''}${B.pos ? ',持仓中' : ''}`; }, c = S.log.filter((x) => x.t >= t - 86400), g = (k) => c.filter((x) => x.k === k).length;
    return ['—— 原油和地缘新闻 ——', `过去24小时:原油急涨 ${g('油涨')} 次、急跌 ${g('油跌')} 次;新闻升级 ${g('升级')} 次、缓和 ${g('缓和')} 次、预警 ${g('预警')} 次`, `模拟A 油涨而BTC没动→空1小时:${sum(S.a)}`, `模拟B BTC急跌且油涨→多24小时:${sum(S.b)}`];
  }
}
