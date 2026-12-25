"""节假日、Coinbase溢价、美元流动性对币价和底层策略的影响。只输出统计到 data/season.json,不下单,不改模型。"""
import sys, os, io, csv, json, math, time, zipfile, urllib.request, datetime as dt
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, '..', 'swing', 'swing.py')).read()
a = "    g, th, M = fit(int(t[-1]) + 10**9)"; assert src.count(a) == 1
src = src.replace(a, "    globals()['DUMP'] = dict(dd=dd_, p=p, q4=q4, t=t, c=c, v=v, o=o, h=h, l=l, tgt=s, yy=yy, di=di); return\n" + a)
S = {'__name__': 'swing'}; exec(compile(src, 'swing', 'exec'), S); U = dt.timezone.utc; ts = S['ts']; out = {'time': dt.datetime.now(U).isoformat()}
def get(u, n=3):
    for i in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
        except Exception as e: err = e; time.sleep(2 + 3*i)
    print('取不到', u[:90], err, flush=True); return None
def easter(y): a=y%19;b=y//100;c=y%100;d=b//4;e=b%4;f=(b+8)//25;g=(b-f+1)//3;h=(19*a+b-d-g+15)%30;i=c//4;k=c%4;l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451;return dt.date(y,(h+l-7*m+114)//31,(h+l-7*m+114)%31+1)
def nth(y, m, wd, n):
    d = dt.date(y, m, 1); d += dt.timedelta((wd - d.weekday()) % 7 + 7*(n - 1)); return d
def last(y, m, wd): d = dt.date(y, m, 31); return d - dt.timedelta((d.weekday() - wd) % 7)
def hol(y):
    f = lambda d: d - dt.timedelta(1) if d.weekday() == 5 else d + dt.timedelta(1) if d.weekday() == 6 else d
    r = {f(dt.date(y,7,4)), f(dt.date(y,12,25)), nth(y,1,0,3), nth(y,2,0,3), easter(y) - dt.timedelta(2), last(y,5,0), nth(y,9,0,1), nth(y,11,3,4)}
    if dt.date(y,1,1).weekday() != 5: r.add(f(dt.date(y,1,1)))
    if y >= 2022: r.add(f(dt.date(y,6,19)))
    return r
HOL = set().union(*[hol(y) for y in range(2017, 2028)])
# ---- 1 BTC 现货小时线 2017-08 起
def btc():
    b = 'https://data.binance.vision/data/spot'; n = dt.datetime.now(U); R = {}
    U_ = [f'{b}/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-{y}-{m:02d}.zip' for y in range(2017, n.year + 1) for m in range(1, 13) if (2017, 8) <= (y, m) < (n.year, n.month)] + [f'{b}/daily/klines/BTCUSDT/1h/BTCUSDT-1h-{n.year}-{n.month:02d}-{d:02d}.zip' for d in range(1, n.day)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(10) as p: B = list(p.map(S['get'], U_))
    for x in B:
        if x:
            for r in S['rows'](x): t = int(r[0]); t //= 1000 if t < 1e14 else 10**6; R[t] = [float(r[j]) for j in (1, 2, 3, 4, 5)]
    return R
B = btc(); px = lambda t: next((B[k][0] for k in range(int(t), int(t) + 7200, 3600) if k in B), None); print('BTC', len(B), flush=True)
hh = lambda d, h: int(dt.datetime(d.year, d.month, d.day, h, tzinfo=U).timestamp())
def seg(a, b): q = [B[k] for k in range(a, b, 3600) if k in B]; return q
yrs = {}
for y in range(2017, 2026):
    a, b = ts(y, 12, 24) + 18*3600, ts(y, 12, 25); nx = dt.date(y, 12, 26)
    while nx.weekday() > 4 or nx in HOL: nx += dt.timedelta(1)
    q = seg(a, ts(y + 1, 1, 3)); base = seg(ts(y, 12, 1), ts(y, 12, 21)); r = lambda s, e: round((px(e)/px(s) - 1)*100, 2) if px(s) and px(e) else None
    vol = lambda z: float(np.sqrt(np.mean([math.log(k[1]/k[2])**2/(4*math.log(2)) for k in z])))
    yrs[y] = {'休市期(12/24收盘→下次开盘)%': r(a, hh(nx, 14)), '12/25→1/1%': r(ts(y, 12, 25), ts(y + 1, 1, 1)), '1/1→1/8%': r(ts(y + 1, 1, 1), ts(y + 1, 1, 8)), '12/25→1/4最大涨%': round((max(k[1] for k in seg(ts(y,12,25), ts(y+1,1,4)))/px(ts(y,12,25)) - 1)*100, 1), '最大跌%': round((min(k[2] for k in seg(ts(y,12,25), ts(y+1,1,4)))/px(ts(y,12,25)) - 1)*100, 1), '波动/12月上中旬': round(vol(q)/vol(base), 2), '成交量/12月上中旬': round(np.mean([k[4] for k in q])/np.mean([k[4] for k in base]), 2)}
out['圣诞逐年'] = yrs
# 所有美股休市日(工作日):前一交易日20点→下一交易日14点;对照:普通周末同口径
def closed(pred, y0, y1):
    R = []; d = dt.date(y0, 1, 1)
    while d < dt.date(y1, 1, 1):
        tr = lambda x: x.weekday() < 5 and x not in HOL
        if tr(d) and not tr(d + dt.timedelta(1)):
            e = d + dt.timedelta(1)
            while not tr(e): e += dt.timedelta(1)
            gap = [d + dt.timedelta(i) for i in range(1, (e - d).days)]; hs = any(g in HOL for g in gap)
            s, f = px(hh(d, 20)), px(hh(e, 14))
            if hs == pred and s and f: R.append((f/s - 1)*100)
        d += dt.timedelta(1)
    R = np.array(R); return {'次数': len(R), '平均%': round(R.mean(), 3), '中位%': round(float(np.median(R)), 3), '上涨占比': round(float((R > 0).mean()), 2), 't': round(R.mean()/(R.std(ddof=1)/len(R)**.5), 2)}
out['美股休市'] = {k: {'含节假日': closed(True, *v), '普通周末': closed(False, *v)} for k, v in {'2018-2021': (2018, 2022), '2022-2026': (2022, 2027), '全部': (2018, 2027)}.items()}
# ---- 2 Coinbase 溢价 = BTC-USD /(BTCUSDT×USDT-USD)
def cb(p, a, b):
    R = {}
    for s in range(a, b, 300*3600):
        x = get(f'https://api.exchange.coinbase.com/products/{p}/candles?granularity=3600&start={dt.datetime.fromtimestamp(s,U).strftime("%Y-%m-%dT%H:%M:%SZ")}&end={dt.datetime.fromtimestamp(min(b, s+299*3600),U).strftime("%Y-%m-%dT%H:%M:%SZ")}'); time.sleep(.2)
        for r in json.loads(x) if x else []: R[r[0]] = r[4]
    return R
now = int(time.time())//3600*3600; P = {}
if len(B):
    k = json.loads(get('https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000') or b'[]'); live = {x[0]//1000: float(x[4]) for x in k}
    for y in range(2021, 2027):
        a, b = ts(y, 12, 1), min(ts(y + 1, 1, 8), now); u, w = cb('BTC-USD', a, b), cb('USDT-USD', a, b); f = lambda s, e: [1e4*(u[t]/((B[t][3] if t in B else live.get(t, np.nan))*w[t]) - 1) for t in range(s, min(e, b), 3600) if t in u and t in w and (t in B or t in live)]
        m = lambda z: round(float(np.nanmean(z)), 1) if len(z) else None; P[y] = {'12/1-12/23 bp': m(f(a, ts(y,12,24))), '12/24收盘-12/26 bp': m(f(ts(y,12,24)+18*3600, ts(y,12,27))), '12/27-1/1 bp': m(f(ts(y,12,27), ts(y+1,1,1))), '1/1-1/7 bp': m(f(ts(y+1,1,1), ts(y+1,1,8))), '最近24小时 bp': m(f(now - 86400, now)) if y == 2026 else None}
out['Coinbase溢价'] = P; print(json.dumps(P, ensure_ascii=False), flush=True)
# ---- 3 底层策略在节日窗口的表现
sys.argv = ['x', '--live']; S['live'](); D = S['DUMP']; dd, p, q4 = D['dd'], D['p'], D['q4']; day = [dt.datetime.fromtimestamp(int(x), U) for x in dd]
win = np.array([(x.month == 12 and x.day >= 24) or (x.month == 1 and x.day <= 3) for x in day]); hd = np.array([x.date() in HOL for x in day]); we = np.array([x.weekday() > 4 for x in day]); ok = dd >= ts(2021)
W = lambda m: {'天数': int(m.sum()), '日均bp': round(float(p[m].mean()*1e4), 2), '夏普': round(float(p[m].mean()/p[m].std()*365**.5), 2)}
q = [dt.datetime.fromtimestamp(int(x), U) for x in q4[:, 0]]; w4 = np.array([(x.month == 12 and x.day >= 24) or (x.month == 1 and x.day <= 3) for x in q]); h4 = np.array([x.date() in HOL or x.weekday() > 4 for x in q]); Q = lambda m: {'笔数': int(m.sum()), '平均bp': round(float(q4[m, 3].mean()*1e4), 1)} if m.any() else {'笔数': 0}
out['策略'] = {'顺势': {'12/24-1/3': W(ok & win), '美股休市日(节假日)': W(ok & hd), '周末': W(ok & we), '其余': W(ok & ~win & ~hd & ~we), '12/24-1/3逐年%': {y: round(float(p[[i for i, x in enumerate(day) if win[i] and (x.year if x.month == 12 else x.year - 1) == y]].sum()*100), 2) for y in range(2021, 2026)}}, '4小时信号': {'12/24-1/3': Q(w4), '周末和休市日': Q(h4), '其余': Q(~w4 & ~h4)}}
# ---- 4 利率与美元流动性:能否预测下一周
def J(u):
    x = get(u); 
    try: return json.loads(x) if x else {}
    except Exception as e: print('解析失败', u[:80], e); return {}
D8 = lambda z: ts(*map(int, z[:10].split('-'))); F = {'SOMA': {}, 'TGA': {}, 'RRP': {}, 'DGS2': {}, 'DGS10': {}, 'DFII10': {}, 'SOFR': {}, 'DXY': {}}
for r in J('https://markets.newyorkfed.org/api/soma/summary.json').get('soma', {}).get('summary', []): F['SOMA'][D8(r['asOfDate'])] = float(r['total'])/1e9
for y in range(2019, 2027):
    for r in J(f'https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?startDate={y}-01-01&endDate={y}-12-31').get('repo', {}).get('operations', []): F['RRP'][D8(r['operationDate'])] = float(r.get('totalAmtAccepted') or 0)/1e9
    for r in J(f'https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate={y}-01-01&endDate={y}-12-31&type=rate').get('refRates', []): F['SOFR'][D8(r['effectiveDate'])] = float(r['percentRate'])
    for typ, m in (('daily_treasury_yield_curve', {'2 Yr': 'DGS2', '10 Yr': 'DGS10'}), ('daily_treasury_real_yield_curve', {'10 YR': 'DFII10'})):
        x = get(f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type={typ}&field_tdr_date_value={y}&page&_format=csv')
        for r in csv.DictReader(io.StringIO(x.decode())) if x else []:
            mm, d_, yy_ = r['Date'].split('/')
            for a_, b_ in m.items():
                if r.get(a_): F[b_][ts(int(yy_), int(mm), int(d_))] = float(r[a_])
for r in J('https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?filter=record_date:gte:2019-01-01&fields=record_date,account_type,close_today_bal,open_today_bal&page[size]=10000').get('data', []):
    a_ = r['account_type']; v_ = r['close_today_bal'] if a_ == 'Federal Reserve Account' else r['open_today_bal'] if 'Closing Balance' in a_ else None
    if v_ not in (None, 'null'): F['TGA'][D8(r['record_date'])] = float(v_)/1e3
x = get('https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip')
if x:
    z = zipfile.ZipFile(io.BytesIO(x))
    for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode())):
        if r['Date'] < '2019': break
        e = {k.strip(): float(q) for k, q in r.items() if k and k.strip() in ('USD', 'JPY', 'GBP', 'CAD', 'SEK', 'CHF')}; u = e['USD']; F['DXY'][D8(r['Date'])] = 50.14348112*u**-.576*(e['JPY']/u)**.136*(u/e['GBP'])**-.119*(e['CAD']/u)**.091*(e['SEK']/u)**.042*(e['CHF']/u)**.036
print({k: [len(v), (max(v) if v else None)] for k, v in F.items()}, flush=True)
grid = np.arange(ts(2020), int(dd[-1]) + 86400, 86400)
def ser(r, lagd):
    k = sorted(r); 
    if not k: return np.full(len(grid), np.nan)
    j = np.searchsorted(k, grid - lagd*86400, 'right') - 1; v = np.array([r[x] for x in k]); return np.where(j >= 0, v[np.maximum(j, 0)], np.nan)
G = {'净流动性(十亿)': ser(F['SOMA'], 2) - ser(F['TGA'], 2) - ser(F['RRP'], 1), '美联储持债(十亿)': ser(F['SOMA'], 2), '财政部现金TGA(十亿)': ser(F['TGA'], 2), '隔夜逆回购(十亿)': ser(F['RRP'], 1), 'SOFR': ser(F['SOFR'], 2), '2年期利率': ser(F['DGS2'], 1), '10年期利率': ser(F['DGS10'], 1), '10年期实际利率': ser(F['DFII10'], 1), '美元指数': ser(F['DXY'], 1)}
x = get('https://stablecoins.llama.fi/stablecoincharts/all'); sc = {int(z['date'])//86400*86400: z['totalCirculatingUSD'].get('peggedUSD', 0)/1e9 for z in json.loads(x)} if x else {}; G['稳定币总量(十亿)'] = ser(sc, 1)
pb = np.array([px(t) or np.nan for t in grid]); fw = np.full(len(grid), np.nan); fw[:-7] = pb[7:]/pb[:-7] - 1; res = {}
for k, g in G.items():
    e = {'最新': round(float(g[-1]), 2), '4周变化': round(float(g[-1] - g[-29]), 2), '1周变化': round(float(g[-1] - g[-8]), 2)}
    for n in (7, 28):
        c = np.full(len(g), np.nan); c[n:] = g[n:] - g[:-n]
        if k in ('稳定币总量(十亿)', '净流动性(十亿)'): c[n:] = c[n:]/g[:-n]
        for lab, a, b in (('20-23', ts(2020, 3), ts(2024)), ('24-26', ts(2024), grid[-1])):
            m = np.isfinite(c) & np.isfinite(fw) & (grid >= a) & (grid < b) & (np.arange(len(grid)) % 7 == 0)
            if m.sum() > 20: r = float(np.corrcoef(c[m], fw[m])[0, 1]); e[f'{n}天变化→下周BTC 相关 {lab}'] = [round(r, 2), 't', round(r*math.sqrt((m.sum() - 2)/(1 - r*r)), 1)]
    res[k] = e
out['宏观'] = res
# 用宏观方向过滤顺势:多头只在条件有利时保留
sgn = {'净流动性4周上升': ('净流动性(十亿)', 1), '2年期利率4周下降': ('2年期利率', -1), '美元4周走弱': ('美元指数', -1), '稳定币4周增长': ('稳定币总量(十亿)', 1)}; T, yy = D['tgt'], D['yy']; gi = np.searchsorted(grid, dd); fl = {}
def perf(s): z = (s*yy).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(s.shape[1]), s]), axis=0))*S['SIDE']).sum(1); f = lambda a, b: (lambda m: {'夏普': round(float(z[m].mean()/z[m].std()*365**.5), 2), '年化%': round(float(z[m].mean()*36500), 1)})((dd >= a) & (dd < b)); return {'21-24': f(ts(2021), ts(2025)), '25-26': f(ts(2025), 9e9)}
fl['不过滤'] = perf(T)
for k, (n, d) in sgn.items(): g = G[n]; c = np.full(len(g), np.nan); c[28:] = g[28:] - g[:-28]; good = (np.nan_to_num(c[np.minimum(gi, len(g)-1)])*d > 0)[:, None]; fl[k + '才做多'] = perf(np.where((T > 0) & ~good, 0, T)); fl[k + '才做多、否则才做空'] = perf(np.where((T > 0) & ~good, 0, np.where((T < 0) & good, 0, T)))
fl['节日窗口(12/24-1/3)减半'] = perf(T*np.where(win, .5, 1)[:, None]); fl['节日窗口空仓'] = perf(T*np.where(win, 0, 1)[:, None]); out['顺势加过滤(不含资金费率)'] = fl
# 稳定币过滤的稳健性:不同窗口、逐年、随机平移对照
g = G['稳定币总量(十亿)']; rb = {}; zs = lambda s_: (s_*yy).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(s_.shape[1]), s_]), axis=0))*S['SIDE']).sum(1); sh = lambda z, m: float(z[m].mean()/z[m].std()*365**.5); al = dd >= ts(2021)
def filt(good): return np.where((T > 0) & ~good[:, None], 0, np.where((T < 0) & good[:, None], 0, T))
for n in (7, 14, 28, 42, 56, 90):
    c = np.full(len(g), np.nan); c[n:] = g[n:] - g[:-n]; z = zs(filt(np.nan_to_num(c[np.minimum(gi, len(g)-1)]) > 0)); rb[f'{n}天'] = {**perf(filt(np.nan_to_num(c[np.minimum(gi, len(g)-1)]) > 0)), '逐年%': {y: round(float(z[(dd >= ts(y)) & (dd < ts(y+1))].sum()*100), 1) for y in range(2021, 2027)}}
z0 = zs(T); rb['不过滤逐年%'] = {y: round(float(z0[(dd >= ts(y)) & (dd < ts(y+1))].sum()*100), 1) for y in range(2021, 2027)}
c = np.full(len(g), np.nan); c[28:] = g[28:] - g[:-28]; good = np.nan_to_num(c[np.minimum(gi, len(g)-1)]) > 0; ii = np.flatnonzero(al); real = sh(zs(filt(good)), al); R_ = []
for k in range(60, len(ii) - 60, 7): q_ = good.copy(); q_[ii] = np.roll(good[ii], k); R_.append(sh(zs(filt(q_)), al))
rb['随机平移对照'] = {'真实夏普': round(real, 2), '不过滤夏普': round(sh(z0, al), 2), '随机中位': round(float(np.median(R_)), 2), '随机超过真实的比例': round(float((np.array(R_) >= real).mean()), 3)}; out['稳定币过滤稳健性'] = rb
out['现在'] = {'顺势合计仓位%': round(float(T[-1].sum()*100), 1), '稳定币4周变化十亿': round(float(g[-1] - g[-29]), 2)}
json.dump(out, open('data/season.json', 'w'), ensure_ascii=False, indent=1, default=str); print(json.dumps(out, ensure_ascii=False, default=str))
