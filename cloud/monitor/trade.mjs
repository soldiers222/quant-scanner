// 深针反弹的直接下单。只有仓库主人自己配置了 COINBASE_KEY,并把变量 WICK_LIVE 设为 on,才会下单。
// 互斥:11个币里只要有任何一个有仓位(包括手动开的),就不再开新仓。
// 日志是公开的,所以这里只打印状态,不打印金额、数量、账户信息;细节只发邮件。
import crypto from 'node:crypto';
import { stats } from './swing.mjs';
export const HARD = { maxNotional: 20, slipCap: 0.003, minFree: 1.0, holdMs: 4 * 3600e3 };   // 写死的上限,配置不能放宽
const HOST = 'drb.coinbase.com', sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b64 = (x) => Buffer.from(x).toString('base64url');
export function parseKey(s) {                         // 直接粘贴下载的 JSON 密钥文件内容即可
  let j; try { j = JSON.parse(s); } catch { throw new Error('COINBASE_KEY 不是完整的 JSON,请把密钥文件内容整段粘贴'); }   // 不带原文,防止泄露
  const name = j.name || j.id, raw = (j.privateKey || j.private_key || '').replace(/\\n/g, '\n').trim();
  if (!name || !raw) throw new Error('密钥内容不完整');
  if (raw.includes('BEGIN')) { try { return { name, alg: 'ES256', key: crypto.createPrivateKey(raw) }; } catch { throw new Error('密钥格式无法识别'); } }
  const b = Buffer.from(raw, 'base64'); if (b.length !== 64 && b.length !== 32) throw new Error('密钥格式无法识别');
  return { name, alg: 'EdDSA', key: crypto.createPrivateKey({ key: Buffer.concat([Buffer.from('302e020100300506032b657004220420', 'hex'), b.subarray(0, 32)]), format: 'der', type: 'pkcs8' }) };
}
export function jwt(k, t = Math.floor(Date.now() / 1000)) {
  const body = `${b64(JSON.stringify({ alg: k.alg, kid: k.name, nonce: crypto.randomBytes(16).toString('hex'), typ: 'JWT' }))}.${b64(JSON.stringify({ iss: 'cdp', nbf: t, exp: t + 120, sub: k.name, uri: `POST ${HOST}/api/v2/public/auth` }))}`;
  return `${body}.${crypto.sign(k.alg === 'ES256' ? 'sha256' : null, Buffer.from(body), k.alg === 'ES256' ? { key: k.key, dsaEncoding: 'ieee-p1363' } : k.key).toString('base64url')}`;
}
export class Trader {
  constructor({ secret, coins, cfg, notify, base = `https://${HOST}`, log = console.log, clock = Date.now, poll = 500 }) {
    Object.assign(this, { coins, cfg, notify, base, log, clock, poll }); this.k = parseKey(secret);
    this.inst = {}; this.open = null; this.busy = false; this.dead = null; this.lastExit = 0; this.nextWatch = 0; this.id = 1; this.ready = false; this.fails = 0;
  }
  async raw(path, method, params, headers = {}, ms = 8000) {
    let r, j; try { r = await fetch(this.base + path, { method: 'POST', signal: AbortSignal.timeout(ms), headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify({ jsonrpc: '2.0', id: this.id++, method, params }) }); j = await r.json(); }
    catch (e) { const x = new Error(`${method} 无响应`); x.unknown = true; throw x; }           // 结果不明
    if (j.error) { if (j.error.code === 13009) this.tok = null; const x = new Error(`${method} 被拒:${j.error.code} ${j.error.message || ''} ${j.error.data?.reason || ''}`.trim()); x.code = j.error.code; throw x; }
    if (!r.ok || j.result === undefined) { const x = new Error(`${method} HTTP ${r.status}`); x.unknown = r.status >= 500; throw x; } return j.result;
  }
  async auth() {
    if (this.tok && this.clock() < this.tokExp) return this.tok;
    const r = await this.raw('/api/v2/public/auth', 'public/auth', { grant_type: 'coinbase_cdp', token: jwt(this.k) });
    this.tok = r.access_token; this.tokExp = this.clock() + Math.min(r.expires_in * 1000, 900e3) * 0.9; return this.tok;
  }
  async call(method, params = {}) { return this.raw('/api/v2', method, params, { Authorization: `Bearer ${await this.auth()}` }); }
  name(c) { return `${c}_USDC-PERPETUAL`; }
  async init() {
    for (const x of await this.raw('/api/v2', 'public/get_instruments', { currency: 'USDC', kind: 'future', expired: false })) { const c = this.coins.find((q) => this.name(q) === x.instrument_name); if (c) this.inst[c] = { step: x.min_trade_amount, tick: x.tick_size, steps: x.tick_size_steps || [] }; }
    await this.recover(); if (this.cfg.live) await this.review(); this.ready = true; return Object.keys(this.inst).length;
  }
  tickOf(c, p) { let t = this.inst[c].tick; for (const s of this.inst[c].steps) if (p > s.above_price) t = s.tick_size; return t; }
  px(c, p, up) { const t = this.tickOf(c, p), n = up ? Math.ceil(p / t - 1e-9) : Math.floor(p / t + 1e-9); return +(n * t).toPrecision(12); }
  qty(c, usd, p) { const s = this.inst[c].step; return +(Math.floor(usd / p / s + 1e-9) * s).toPrecision(12); }
  async held() { const ps = await this.call('private/get_positions', { currency: 'any', kind: 'future' }); return ps.filter((p) => +p.size !== 0 && this.coins.includes(p.instrument_name.split(/[-_]/)[0])); }
  async orders(c) { return this.call('private/get_open_orders_by_instrument', { instrument_name: this.name(c), type: 'all' }); }
  dayStart() { const d = new Date(this.clock() - 8 * 3600e3); d.setUTCHours(0, 0, 0, 0); return d.getTime() + 8 * 3600e3; }
  async pnl(from, label = null) {
    const r = await this.call('private/get_user_trades_by_currency_and_time', { currency: 'USDC', kind: 'future', start_timestamp: from, end_timestamp: this.clock(), count: 1000 }), t = (r.trades || r).filter((x) => (label ? x.label === label : /^wk-/.test(x.label || '')));
    return { n: t.length, usd: t.reduce((a, x) => a + (x.profit_loss || 0) - (x.fee || 0), 0), exit: t.filter((x) => x.direction === 'sell').at(-1)?.price };
  }
  async recover() {            // 重启后从账户里的挂单标签认出自己开的仓
    if (this.open) return; const held = await this.held(); if (!held.length) return;
    const own = (await this.call('private/get_open_orders', { kind: 'future', type: 'all' })).filter((o) => /^wk-\d+$/.test(o.label || ''));
    for (const h of held) {
      const c = this.coins.find((q) => this.name(q) === h.instrument_name), os = own.filter((o) => o.instrument_name === h.instrument_name); if (!c || +h.size < 0) continue;
      let label = os[0]?.label, amount = Math.abs(+h.size);
      if (!label) {            // 挂单不见了:从成交记录里看这个仓位是不是自己开的
        const r = await this.call('private/get_user_trades_by_currency_and_time', { currency: 'USDC', kind: 'future', start_timestamp: this.clock() - 2 * HARD.holdMs, end_timestamp: this.clock(), count: 1000 }), net = {};
        for (const x of r.trades || r) if (x.instrument_name === h.instrument_name && /^wk-\d+$/.test(x.label || '')) net[x.label] = (net[x.label] || 0) + (x.direction === 'buy' ? 1 : -1) * x.amount;
        const g = Object.entries(net).find(([, v]) => v > 1e-9); if (!g) continue; label = g[0]; amount = Math.min(amount, +g[1].toPrecision(12));
      }
      const s = os.find((o) => /stop/.test(o.order_type)), l = os.find((o) => o.order_type === 'limit');
      this.open = { c, label, t: +label.slice(3), amount: os[0] ? Math.min(amount, os[0].amount) : amount, sl: s?.trigger_price ?? this.px(c, h.average_price * 0.92, false), tp: l?.price }; this.log('[实盘] 已接管上一轮的仓位'); return;
    }
  }
  hasStop(os) { return os.some((o) => /stop/.test(o.order_type || '') && o.direction === 'sell' && o.reduce_only !== false); }
  async protect(p) {           // 确认止损在;不在就补挂;补不上就平仓
    for (let i = 0; i < 6; i++) { try { if (this.hasStop(await this.orders(p.c))) return true; } catch {} await sleep(this.poll); }
    try { await this.call('private/sell', { instrument_name: this.name(p.c), amount: p.amount, type: 'stop_market', trigger: 'mark_price', trigger_price: p.sl, reduce_only: true, label: p.label }); } catch (e) { this.log('[实盘] 补挂止损失败'); }
    await sleep(this.poll); try { if (this.hasStop(await this.orders(p.c))) return true; } catch {}
    await this.close(p); await this.notify('⚠️【实盘】止损挂不上,已市价平仓', [`${p.c} 标签 ${p.label}`, '请打开 Coinbase 核对仓位。']); return false;
  }
  async close(p) {
    try { await this.call('private/cancel_by_label', { label: p.label }); } catch {}
    try { await this.call('private/sell', { instrument_name: this.name(p.c), amount: p.amount, type: 'market', reduce_only: true, label: p.label }); } catch (e) { if (!e.unknown && !/reduce/i.test(e.message)) throw e; }
  }
  // cands: 同一分钟触发的候选,已按"跌最深优先"排好
  async enter(cands) {
    if (!this.cfg.live || !this.ready || this.open || this.dead) return '未启用或已有仓位';
    for (let i = 0; this.busy && i < 60; i++) await sleep(50); if (this.busy || this.open) return '正忙或已有仓位';
    if (Math.floor(this.lastExit / 60e3) >= Math.floor(this.clock() / 60e3) - 1) return '刚离场,等下一分钟';
    this.busy = true;
    try {
      const [held, acc, day] = await Promise.all([this.held(), this.call('private/get_account_summary', { currency: 'USDC' }), this.pnl(this.dayStart())]);
      if (held.length) return '互斥:已有仓位';
      if (day.usd <= -Math.abs(this.cfg.dayLoss ?? 2)) return '当日亏损已到上限';
      const usd = Math.min(this.cfg.notional ?? 5, HARD.maxNotional);
      if (acc.available_funds - usd / 10 < HARD.minFree) { await this.notify('⚠️【实盘】出现深针,但可用保证金不足,没有开仓', []); return '保证金不足'; }
      const x = cands.find((q) => this.inst[q.coin] && this.qty(q.coin, usd, q.ask) > 0); if (!x) return '没有可下单的币';
      return await this.fire(x, this.qty(x.coin, usd, x.ask));
    } catch (e) { this.log(`[实盘] ${e.message}`); await this.notify('⚠️【实盘】开仓过程出错', [e.message, '没有重试。请打开 Coinbase 核对。']); return '出错'; }
    finally { this.busy = false; this.nextWatch = 0; }
  }
  async fire(x, amount) {
    const c = x.coin, t = this.clock(), label = `wk-${t}`, lim = this.px(c, x.ask * (1 + HARD.slipCap), true), tp = this.px(c, x.tp, false), sl = this.px(c, x.sl, false), p = { c, label, t, amount, sl, tp };
    let got = 0, avg = null, err = null;
    try {
      const r = await this.call('private/buy', { instrument_name: this.name(c), amount, type: 'limit', price: lim, time_in_force: 'immediate_or_cancel', label, linked_order_type: 'one_triggers_one_cancels_other', trigger_fill_condition: 'first_hit',
        otoco_config: [{ type: 'limit', direction: 'sell', amount, price: tp, reduce_only: true, time_in_force: 'good_til_cancelled', label }, { type: 'stop_market', direction: 'sell', amount, trigger: 'mark_price', trigger_price: sl, reduce_only: true, label }] });
      got = +r.order?.filled_amount || 0; avg = r.order?.average_price;
    } catch (e) { err = e; if (!e.unknown) throw e; }
    if (err) { await sleep(this.poll * 2); if ((await this.held()).some((q) => q.instrument_name === this.name(c))) got = amount; }   // 结果不明:查账户,绝不重发
    if (!got) { try { await this.call('private/cancel_by_label', { label }); } catch {} this.log('[实盘] 未成交'); await this.notify('【实盘】深针出现,但没买到', [`${c} 价格已超出限价 ${lim}`]); return '未成交'; }
    p.amount = got; this.open = p; this.log('[实盘] 已成交');
    if (!(await this.protect(p))) { this.open = null; this.lastExit = this.clock(); return '已平仓'; }
    await this.notify(`💰【实盘】已买入 ${c}`, [`数量 ${got} ${c},均价 ${avg ?? '待查'}(约 ${(got * (avg || x.ask)).toFixed(2)} USDC)`, `5分钟跌幅 ${(x.drop * 100).toFixed(2)}%`, `止盈 ${tp},止损 ${sl}(都已挂在 Coinbase)`, '最多持有4小时。持仓期间其他10个币不开仓。']); return '已买入';
  }
  // 评估:从账户成交记录按标签还原每笔净收益%。每10笔发一次期望值等;最近50笔合计为负就自动停开新仓
  async review(mailAt = false) {
    let xs = []; for (const h of [false, true]) try { const r = await this.call('private/get_user_trades_by_currency_and_time', { currency: 'USDC', kind: 'future', start_timestamp: this.clock() - 400 * 86400e3, end_timestamp: this.clock(), count: 1000, ...(h ? { historical: true } : {}) }); xs.push(...(r.trades || r)); } catch { }
    const seen = new Set(), g = {}; for (const x of xs) { const id = `${x.instrument_name}:${x.trade_id ?? JSON.stringify(x)}`; if (!/^wk-\d+$/.test(x.label || '') || seen.has(id)) continue; seen.add(id); const e = g[x.label] ||= { t: +x.label.slice(3), buy: 0, net: 0, q: 0 }; e.net += (x.profit_loss || 0) - (x.fee || 0); if (x.direction === 'buy') e.buy += x.amount * x.price; e.q += (x.direction === 'buy' ? 1 : -1) * x.amount; }
    const p = Object.values(g).filter((e) => e.buy >= 1 && Math.abs(e.q) < 1e-9).sort((a, b) => a.t - b.t).map((e) => e.net / e.buy * 100), s = stats(p), last = p.slice(-50), sum = last.reduce((a, x) => a + x, 0);
    if (last.length >= 50 && sum < 0 && this.cfg.live) { this.cfg.live = false; this.log('[实盘] 最近50笔合计为负,停开新仓'); await this.notify('⚠️【实盘】插针已自动停开新仓', [`最近50笔合计 ${sum.toFixed(2)}%`, '已有仓位照常止盈止损。模拟继续记账。']); }
    if (mailAt && s.n && s.n % 10 === 0) await this.notify(`📊 【实盘】插针满 ${s.n} 笔评估,无需操作`, [`胜率 ${(s.win * 100).toFixed(0)}%(回测 71%)`, `平均每笔 ${s.avg.toFixed(2)}%(回测 +1.0%),t ${s.t.toFixed(2)}`, `最差5%平均亏 ${s.es.toFixed(2)}%(回测 12.9%)`, `半凯利:本金的 ${s.kelly.toFixed(2)} 倍(样本少时误差很大,只作参考)`, '不会自动改仓位。']);
    return s;
  }
  async watch() {
    if (!this.ready || this.busy || this.dead || this.clock() < this.nextWatch) return; this.busy = true; this.nextWatch = this.clock() + (this.open ? 5000 : 60000);
    try {
      if (!this.open) { await this.recover(); if (this.open) this.nextWatch = 0; this.fails = 0; return; }
      const p = this.open, on = (await this.held()).some((q) => q.instrument_name === this.name(p.c));
      if (on && this.clock() - p.t >= HARD.holdMs) { await this.close(p); await sleep(this.poll); if ((await this.held()).some((q) => q.instrument_name === this.name(p.c))) return; return await this.done(p, '到时平仓'); }
      if (!on) return await this.done(p, null);
      if (p.sl && !this.hasStop(await this.orders(p.c)) && !(await this.protect(p))) { this.open = null; this.lastExit = this.clock(); }
    } catch (e) { this.log(`[实盘] 查询失败 ${e.code || ''}`); if (++this.fails === 24) await this.notify('⚠️【实盘】连续查不到仓位状态', ['止盈止损仍挂在 Coinbase。请打开核对。']); return; }
    finally { this.busy = false; } this.fails = 0;
  }
  async done(p, how) {
    try { await this.call('private/cancel_by_label', { label: p.label }); } catch {}
    this.open = null; this.lastExit = this.clock(); let r = null; try { r = await this.pnl(p.t - 60e3, p.label); } catch {}
    this.log('[实盘] 已离场'); await this.notify(`💰【实盘】${p.c} 已离场 ${r ? `${r.usd >= 0 ? '+' : ''}${r.usd.toFixed(3)} USDC` : ''}`, [`方式:${how || (r?.exit && p.tp && r.exit >= p.tp * 0.999 ? '止盈' : '止损或手动')}`, r?.exit ? `离场价 ${r.exit}` : '离场价待查', '其他币可以重新开仓。']);
    try { await this.review(true); } catch {}
  }
  async check() {              // 只读检查
    const [a, h] = [await this.call('private/get_account_summary', { currency: 'USDC' }), await this.held()];
    return [`登录成功,找到 ${Object.keys(this.inst).length} 个币的合约`, `USDC 权益 ${(+a.equity).toFixed(2)},可用 ${(+a.available_funds).toFixed(2)}`, h.length ? `11个币里已有仓位:${h.map((x) => x.instrument_name).join('、')}(期间不会开新仓)` : '11个币里没有仓位'];
  }
  async test(ask) {            // 最小一张 SOL 走完整流程:买入→确认止盈止损→撤单→平仓
    if (this.open || (await this.held()).length) return ['已有仓位,没有做试单']; this.busy = true; const out = [], n0 = this.notify; this.notify = async (s, l) => { out.push(s, ...l); };
    try { const c = 'SOL', r = await this.fire({ coin: c, ask, tp: ask * 1.1, sl: ask * 0.9, drop: 0 }, this.inst[c].step); out.push(`试单结果:${r}`);
      if (this.open) { const p = this.open, os = await this.orders(c); out.push(`挂单:${os.map((o) => `${o.order_type}@${o.trigger_price ?? o.price}`).join(',')}`); await this.close(p); await sleep(this.poll * 2); const left = (await this.held()).length, lo = (await this.orders(c)).filter((o) => o.label === p.label).length; out.push(left || lo ? `⚠️ 平仓后仍有残留:仓位${left} 挂单${lo}` : '已平仓,没有残留'); this.open = left ? p : null; this.testOk = !left && !lo && this.hasStop(os); }
    } catch (e) { out.push(`试单失败:${e.message}`); } finally { this.notify = n0; this.busy = false; this.lastExit = this.clock(); } return out;
  }
}
