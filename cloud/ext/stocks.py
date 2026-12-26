"""美股USDC合约:合约真实成本(价差、深度、资金费率) + 指南里的美股做法重测(日线,只算价格涨跌,不含分红)。
只写 data/stocks.json,不下单。用法 python stocks.py [--synthetic]"""
import json, math, sys, time, datetime as dt, urllib.request, urllib.parse, warnings
import numpy as np
warnings.filterwarnings('ignore'); SYN = '--synthetic' in sys.argv; U = dt.timezone.utc; out = {'time': dt.datetime.now(U).isoformat()}
def save(): json.dump(out, open('/tmp/stocks.json' if SYN else 'data/stocks.json', 'w'), ensure_ascii=False, indent=1, default=str)
def api(m, **q):
    for h in ('https://www.deribit.com', 'https://drb.coinbase.com'):
        for n in range(3):
            try: return json.loads(urllib.request.urlopen(urllib.request.Request(f'{h}/api/v2/public/{m}?{urllib.parse.urlencode(q)}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read())['result']
            except Exception as e: err = str(e)[:100]; time.sleep(1.5*(n + 1))
    raise RuntimeError(f'{m} {q.get("instrument_name", "")} {err}')
# ---- 一、合约本身
FUND = {}
if not SYN:
    I = [x for x in api('get_instruments', currency='USDC', kind='future', expired='false') if x['instrument_name'].endswith('_USDC-PERPETUAL')]; out['USDC永续总数'] = len(I); W = json.load(open('data/stocks-list.json')); by = {x['instrument_name'].split('_')[0]: x for x in I}; out['字段示例'] = {k: v for k, v in by.get('SPY', {}).items()}; res = {}; now = int(time.time()*1000)
    for s in W:
        x = by.get(s)
        if not x: res[s] = '没有'; continue
        try:
            q = {'上线': dt.datetime.fromtimestamp(x['creation_timestamp']/1000, U).date().isoformat(), '最小张': x.get('min_trade_amount'), '合约': x.get('contract_size'), 'taker%': round((x.get('taker_commission') or 0)*100, 4), 'maker%': round((x.get('maker_commission') or 0)*100, 4)}
            b = api('get_order_book', instrument_name=x['instrument_name'], depth=20); bid, ask = b.get('best_bid_price'), b.get('best_ask_price')
            if bid and ask: mid = (bid + ask)/2; q |= {'价差bp': round((ask/bid - 1)*1e4, 1), '0.3%内深度USDC': [round(sum(p*a for p, a in b['bids'] if p > mid*.997)), round(sum(p*a for p, a in b['asks'] if p < mid*1.003))]}
            F = []; e = now
            for _ in range(5):
                r = api('get_funding_rate_history', instrument_name=x['instrument_name'], start_timestamp=e - 30*86400000, end_timestamp=e); F += r; e -= 30*86400000
                if not r: break
            d = {f['timestamp']: f['interest_1h'] for f in F}; v = np.array([d[k] for k in sorted(d)])
            if len(v): FUND[s] = v.mean()*8760; q |= {'资金费率年化%': round(float(v.mean()*876000), 1), '最近30天年化%': round(float(v[-720:].mean()*876000), 1), '小时数': len(v)}
            res[s] = q
        except Exception as e: res[s] = str(e)
        time.sleep(.15)
    out['合约'] = res; save()
# ---- 二、日线
T = ['SPY', 'QQQ', 'IWM', 'EWY', 'NVDA', 'TSLA', 'AAPL', 'MSFT', 'META', 'GOOGL', 'AMZN', 'AMD', 'AVGO', 'INTC', 'MU', 'QCOM', 'ORCL', 'TSM', 'MRVL', 'MSTR', 'WDC', 'SOXL', 'SOXS', 'TQQQ', 'SQQQ']; D = {}
if SYN:
    g = np.random.default_rng(1); mk = g.standard_t(4, 5400)*.007
    for s in T: r = mk + g.standard_t(4, 5400)*.004 + .0002; c = 100*np.exp(np.cumsum(r)); o = np.r_[100, c[:-1]]*(1 + g.normal(0, .002, 5400)); D[s] = (np.arange(5400) + 12800, o, np.maximum(o, c)*1.003, np.minimum(o, c)*.997, c)
else:
    import yfinance as yf
    for s in T:
        for n in range(3):
            try:
                q = yf.Ticker(s).history(start='2004-01-01', interval='1d', auto_adjust=False); q = q[np.isfinite(q['Close'])]
                if len(q) > 300: D[s] = (np.array([(i.date() - dt.date(1970, 1, 1)).days for i in q.index]), *[q[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close')]); break
            except Exception: pass
            time.sleep(3)
    out['日线'] = {s: [len(x[0]), str(dt.date(1970, 1, 1) + dt.timedelta(int(x[0][0]))), str(dt.date(1970, 1, 1) + dt.timedelta(int(x[0][-1]))), round(float(x[4][-1]), 2)] for s, x in D.items()}
sma = lambda x, n: np.r_[np.full(n - 1, np.nan), np.convolve(x, np.ones(n)/n, 'valid')]
def ema(x, a): r = np.empty(len(x)); r[0] = x[0]; [r.__setitem__(i, r[i-1] + a*(x[i] - r[i-1])) for i in range(1, len(x))]; return r
def rsi(c, n): d = np.r_[0, np.diff(c)]; u, w = ema(np.maximum(d, 0), 1/n), ema(np.maximum(-d, 0), 1/n); return 100*u/np.maximum(u + w, 1e-12)
def std(x, n): m = sma(x, n); return np.sqrt(np.maximum(sma(x**2, n) - m**2, 1e-18))
day = lambda y, m=1: (dt.date(y, m, 1) - dt.date(1970, 1, 1)).days; PER = (('05-14', day(2005), day(2015)), ('15-20', day(2015), day(2021)), ('21-26', day(2021), day(2030)))
SIDE = .00045 + .0003                                     # 单边:taker 0.045% + 滑点和半个价差 0.03%
fund = lambda s: max(FUND.get(s, .05), .0)                 # 做多要付的资金费率年化:用实测平均;没有就按5%
def run(s, ent, ex, mode='close', maxd=10):               # 收盘出信号,合约24小时可交易:close=收盘价附近成交;open=第二天开盘
    d, o, h, l, c = D[s]; n = len(c); pos = np.zeros(n); TR = []; p = None
    for i in range(200, n - 1):
        if p is None and ent[i]: p = i; px = c[i] if mode == 'close' else o[i+1]; e0 = i
        elif p is not None and (ex[i] or i - p >= maxd): x = c[i] if mode == 'close' else o[i+1]; k = (d[i] - d[p])/365*fund(s); TR.append((d[p], x/px - 1 - 2*SIDE - k, i - p, d[i])); pos[p:i] = 1; p = None
    return np.array(TR).reshape(-1, 4), pos
def rep(TR, pos, s):
    d, c = D[s][0], D[s][4]; r = np.r_[c[1:]/c[:-1] - 1, 0]; q = {}
    for k, a, b in PER:
        t = TR[(TR[:, 0] >= a) & (TR[:, 0] < b)]; g = (d >= max(a, d[200])) & (d < b)
        if len(t) < 8: q[k] = {'笔': len(t)}; continue
        w, z = t[t[:, 1] > 0, 1], t[t[:, 1] <= 0, 1]; e = np.cumsum(t[:, 1]); yrs = (min(b, d[-1]) - max(a, d[200]))/365.25; q[k] = {'笔': len(t), '胜率%': round(len(w)/len(t)*100, 1), '每笔%': round(float(t[:, 1].mean()*100), 3), '盈亏比PF': round(float(w.sum()/max(-z.sum(), 1e-9)), 2), '最差%': round(float(t[:, 1].min()*100), 1), '年化%': round(float(t[:, 1].sum()/yrs*100), 1), '回撤%': round(float((np.maximum.accumulate(np.r_[0, e]) - np.r_[0, e]).max()*100), 1), '持仓时间%': round(float(pos[g].mean()*100), 1)}
    return q
def sig(s):
    d, o, h, l, c = D[s]; up = c > ema(c, 2/201); z = (c - sma(c, 20))/std(c, 20); r2 = rsi(c, 2); ph = np.r_[np.nan, h[:-1]]; m5 = sma(c, 5); t = True
    E = {'Z20<-2 且在200均线上 → 破前高离场': ((z < -2) & up, c > ph), 'Z20<-2 不加均线过滤': (z < -2, c > ph), 'RSI2<10 且在200均线上 → 站上5日线离场': ((r2 < 10) & up, c > m5), 'RSI2<10 不加均线过滤': (r2 < 10, c > m5)}
    for a in (-1.5, -2.5): E[f'Z20<{a} 且在200均线上'] = ((z < a) & up, c > ph)
    for a in (5, 15, 20): E[f'RSI2<{a} 且在200均线上'] = ((r2 < a) & up, c > m5)
    return E
MR = {}; POS = {}
for s in ('SPY', 'QQQ', 'IWM', 'EWY'):
    if s not in D: continue
    MR[s] = {}
    for k, (a, b) in sig(s).items(): TR, pos = run(s, a, b); MR[s][k] = rep(TR, pos, s); POS[(s, k)] = (TR, pos)
    a, b = sig(s)['RSI2<10 且在200均线上 → 站上5日线离场']; TR, pos = run(s, a, b, 'open'); MR[s]['RSI2<10 且在200均线上,次日开盘成交'] = rep(TR, pos, s)
out['二、超卖反弹(扣费和资金费率后)'] = MR; save()
# 和"同样持仓天数、随便哪天买(200均线上方)"比,看是不是只是美股长期上涨;按月聚类,全部变体一起校正
VS = {}; sc = []; nm = []; gen = np.random.default_rng(2)
for (s, k), (TR, pos) in POS.items():
    if s not in ('SPY', 'QQQ'): continue
    d, c = D[s][0], D[s][4]; r = np.r_[c[1:]/c[:-1] - 1, 0]; up = c > ema(c, 2/201); base = (np.arange(len(c)) >= 200) & (up if '不加' not in k else True); y = r; a = base & (pos > 0); b = base & (pos == 0); m1, m0 = y[a].mean(), y[b].mean(); u = np.where(a, (y - m1)/a.sum(), np.where(b, -(y - m0)/b.sum(), 0)); mo = d//30; uw = np.arange(day(2004)//30, day(2030)//30); g_ = np.bincount(mo - uw[0], u, len(uw)); se = np.sqrt((g_**2).sum()); VS[f'{s} {k}'] = {'持仓日平均bp': round(float(m1*1e4), 1), '其他日平均bp': round(float(m0*1e4), 1), 't': round(float((m1 - m0)/se), 2)}; sc.append(g_/se); nm.append(f'{s} {k}')
mx = (gen.choice([-1., 1.], (5000, sc[0].size))@np.array(sc).T).max(1)
for k in nm: VS[k]['校正后p'] = round(float((mx >= VS[k]['t']).mean()), 4)
out['二、比随便哪天买强多少'] = VS
# 个股(只有现在还上市的热门股,有幸存者偏差,只作参考)
IND = {}
for s in ('NVDA', 'TSLA', 'AAPL', 'MSFT', 'META', 'GOOGL', 'AMZN', 'AMD', 'AVGO', 'INTC', 'MU', 'QCOM', 'ORCL', 'TSM', 'MRVL', 'MSTR', 'WDC'):
    if s in D: a, b = sig(s)['RSI2<10 且在200均线上 → 站上5日线离场']; TR, pos = run(s, a, b); q = rep(TR, pos, s); IND[s] = {k: [v.get('笔'), v.get('胜率%'), v.get('每笔%'), v.get('最差%')] for k, v in q.items()}
out['二、个股 RSI2 [笔,胜率,每笔%,最差%](有幸存者偏差)'] = IND
# ---- 三、趋势持有:每天收盘调仓
def port(s, w): d, c = D[s][0], D[s][4]; r = np.r_[c[1:]/c[:-1] - 1, 0]; k = np.r_[np.diff(d), 1]/365; w = np.nan_to_num(w); w[:200] = 0; return w*r - np.maximum(w, 0)*fund(s)*k + np.minimum(w, 0)*0 - np.abs(np.diff(np.r_[0, w]))*SIDE
def met(s, z):
    d = D[s][0]; q = {}
    for k, a, b in PER:
        x = z[(d >= max(a, d[200])) & (d < b)]
        if len(x) > 200: e = np.r_[0, np.cumsum(x)]; q[k] = {'夏普': round(float(x.mean()/(x.std() + 1e-12)*252**.5), 2), '年化%': round(float(x.mean()*25200), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)}
    return q
TRD = {}; Z = {}
for s in ('SPY', 'QQQ', 'EWY'):
    if s not in D: continue
    d, o, h, l, c = D[s]; lc = np.log(c); lg = lambda n: np.r_[np.full(n, np.nan), lc[n:] - lc[:-n]]; r = np.r_[0, np.diff(lc)]; vol = std(r, 60)*252**.5; tv = np.clip(.12/np.maximum(vol, .03), 0, 1); V = {'一直持有(合约,付资金费率)': np.ones(len(c)), '在200日均线上才持有': (c > sma(c, 200))*1., '50/200均线金叉持有': (ema(c, 2/51) > ema(c, 2/201))*1., '1/3/6个月趋势(可做空)': (np.sign(lg(21)) + np.sign(lg(63)) + np.sign(lg(126)))/3, '1/3/6个月趋势(只做多)': np.maximum((np.sign(lg(21)) + np.sign(lg(63)) + np.sign(lg(126)))/3, 0), '200日线上+目标波动12%': (c > sma(c, 200))*tv, '照搬加密:7/14/28天趋势': (np.sign(lg(5)) + np.sign(lg(10)) + np.sign(lg(20)))/3}
    TRD[s] = {k: met(s, port(s, w)) for k, w in V.items()}
out['三、趋势持有'] = TRD
# ---- 四、杠杆ETF合约长期持有的损耗
out['四、杠杆ETF一直持有'] = {s: {str(y): round(float((c[(d >= day(y)) & (d < day(y + 1))][-1]/c[(d >= day(y)) & (d < day(y + 1))][0] - 1)*100), 1) for y in range(2019, 2027) if ((d >= day(y)) & (d < day(y + 1))).sum() > 100} for s in ('SOXL', 'SOXS', 'TQQQ', 'SQQQ') if s in D for d, c in [(D[s][0], D[s][4])]}
# ---- 五、现在的状态
out['五、现在'] = {s: {'日期': str(dt.date(1970, 1, 1) + dt.timedelta(int(D[s][0][-1]))), '收盘': round(float(c[-1]), 2), '高于200日均线%': round(float((c[-1]/ema(c, 2/201)[-1] - 1)*100), 1), 'Z20': round(float(((c - sma(c, 20))/std(c, 20))[-1]), 2), 'RSI2': round(float(rsi(c, 2)[-1]), 1), '今年RSI2<10次数': int(((rsi(c, 2) < 10) & (c > ema(c, 2/201)) & (D[s][0] >= day(2026))).sum())} for s in ('SPY', 'QQQ') if s in D for c in [D[s][4]]}
# 每天盈亏,供和加密组合比相关
k0 = 'RSI2<10 且在200均线上 → 站上5日线离场'; out['日收益'] = {s: [[int(x), round(float(y), 5)] for x, y in zip(D[s][0], port(s, POS[(s, k0)][1])) if x >= day(2021)] for s in ('SPY', 'QQQ') if s in D}
save(); print(json.dumps({k: v for k, v in out.items() if k != '日收益'}, ensure_ascii=False)[:300])
