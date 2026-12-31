"""复盘一次急涨:分钟级谁先动、成交、主动买盘、Coinbase溢价;历史上类似急涨之后的走势。只读公开行情,写 data/surge.json。"""
import json, io, csv, zipfile, time, math, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
U = dt.timezone.utc; r_ = lambda x, n=2: round(float(x), n); out = {}; C = ['BTC', 'ETH', 'SOL', 'XRP', 'DOGE', 'BNB', 'ADA', 'LINK', 'AVAX', 'LTC', 'SUI']; bj = lambda s: dt.datetime.fromtimestamp(s + 28800, U).strftime('%m-%d %H:%M')
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
now = int(time.time()); s0 = int(dt.datetime(2026, 12, 28, 0, tzinfo=U).timestamp())
def kl(c, a, b):
    R = []
    while a < b:
        x = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol={c}USDT&interval=1m&limit=1000&startTime={a*1000}'))
        if not x: break
        R += [[k[0]//1000, float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[7]), float(k[10])] for k in x]; a = R[-1][0] + 60
        if len(x) < 1000: break
    return np.array(R)
with ThreadPoolExecutor(4) as p: M = dict(zip(C, p.map(lambda c: kl(c, s0, now), C)))
T = lambda d, h, m=0: int(dt.datetime(2026, 12, d, h, m, tzinfo=U).timestamp()); at = lambda c, t: M[c][min(np.searchsorted(M[c][:, 0], t), len(M[c]) - 1), 1]; end = int(M['BTC'][-1, 0])
SEG = {'12-31 05:13~06:10 起步': (T(30, 21, 13), T(30, 22, 10)), '06:10~06:15 冲5万': (T(30, 22, 10), T(30, 22, 15)), '06:15~08:15 横盘': (T(30, 22, 15), T(31, 0, 15)), '08:15~08:45 第二波': (T(31, 0, 15), T(31, 0, 45)), '08:45~现在': (T(31, 0, 45), end), '05:13~现在合计': (T(30, 21, 13), end)}; q = {}
for k, (a, b) in SEG.items():
    e = {c: r_((at(c, b)/at(c, a) - 1)*100) for c in C}; x = M['BTC']; m = (x[:, 0] >= a) & (x[:, 0] < b); w = max((b - a)//60, 1); tod = [(x[:, 0] >= a - 86400*z) & (x[:, 0] < b - 86400*z) for z in (1, 2)]; base = np.mean([x[z, 5].sum() for z in tod if z.sum() > 0] or [np.nan]); q[k] = {'涨跌%': e, 'BTC成交(百万美元)': r_(x[m, 5].sum()/1e6, 1), '是前两天同时段的几倍': r_(x[m, 5].sum()/base, 1), 'BTC主动买占比%': r_(x[m, 6].sum()/max(x[m, 5].sum(), 1)*100, 1)}
out['分段'] = q; x = M['BTC']; o = np.argsort(-np.abs(np.log(x[:, 4]/x[:, 1])))[:6]; out['BTC最猛的分钟'] = [[bj(x[i, 0]), r_((x[i, 4]/x[i, 1] - 1)*100), r_(x[i, 5]/1e6, 1), r_(x[i, 6]/x[i, 5]*100, 0)] for i in o]
a, b = T(30, 21, 0), end; lr = {c: np.diff(np.log(M[c][(M[c][:, 0] >= a) & (M[c][:, 0] <= b), 4])) for c in C}; n = min(map(len, lr.values())); B = lr['BTC'][:n]; out['领先滞后(分钟,相关) BTC领先为正'] = {c: [int(k), r_(v)] for c in C[1:] for v, k in [max((np.corrcoef(B[max(0, -l):n - max(0, l)], lr[c][:n][max(0, l):n - max(0, -l)])[0, 1], l) for l in range(-5, 6))]}
try:                                                            # Coinbase 相对币安价差(币安是USDT,含USDT折溢价)
    R = []
    for s in range(T(30, 12), now, 300*300): z = json.loads(get(f'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300&start={dt.datetime.fromtimestamp(s, U).isoformat().replace("+00:00", "Z")}&end={dt.datetime.fromtimestamp(min(s + 300*299, now), U).isoformat().replace("+00:00", "Z")}')); R += z
    U2 = {int(k[0]): float(k[4]) for k in json.loads(get('https://api.exchange.coinbase.com/products/USDT-USD/candles?granularity=300'))}; G = {}; V = {}
    for k in R: t = int(k[0]); i = np.searchsorted(x[:, 0], t + 240); G[t] = (float(k[4])/(x[min(i, len(x) - 1), 4]*U2.get(t, 1.)) - 1)*1e4; V[t] = float(k[5])*float(k[4])
    out['Coinbase溢价bp'] = {k: r_(np.mean([v for t, v in G.items() if a <= t < b]), 1) for k, (a, b) in {'起步前6小时': (T(30, 15), T(30, 21)), **SEG}.items() if any(a <= t < b for t in G)}; out['Coinbase BTC成交(百万)'] = {k: r_(sum(v for t, v in V.items() if a <= t < b)/1e6, 1) for k, (a, b) in SEG.items()}
except Exception as e: out['Coinbase错误'] = repr(e)[:200]
try:
    z = json.loads(get(f'https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&resolution=3600&start_timestamp={T(29, 0)*1000}&end_timestamp={now*1000}'))['result']['data']; out['隐含波动DVOL'] = [[bj(k[0]/1000), k[4]] for k in z[-20:]]
    for i in ('BTC-PERPETUAL',): z = json.loads(get(f'https://www.deribit.com/api/v2/public/get_last_trades_by_instrument_and_time?instrument_name={i}&start_timestamp={T(30, 21)*1000}&end_timestamp={now*1000}&count=1000&sorting=asc'))
except Exception as e: out['DVOL错误'] = repr(e)[:200]
# 起涨前形态
i0 = np.searchsorted(x[:, 0], T(30, 21, 13)); w = x[i0 - 720:i0]; p24 = x[i0 - 1440:i0]; out['起涨前'] = {'前12小时振幅%': r_((w[:, 2].max()/w[:, 3].min() - 1)*100), '前3小时振幅%': r_((x[i0 - 180:i0, 2].max()/x[i0 - 180:i0, 3].min() - 1)*100), '前3小时成交÷前两天同时段': r_(x[i0 - 180:i0, 5].sum()/np.mean([x[i0 - 180 - 1440*z:i0 - 1440*z, 5].sum() for z in (1, 2)])), '前3小时主动买%': r_(x[i0 - 180:i0, 6].sum()/x[i0 - 180:i0, 5].sum()*100, 1), '低点': [r_(w[:, 3].min(), 1), bj(w[w[:, 3].argmin(), 0])]}; json.dump(out, open('data/surge.json', 'w'), ensure_ascii=False, indent=1)
# ---- 历史:BTC 15分钟K线,2020年起
nw = dt.datetime.now(U); MS = [(y, m) for y in range(2020, nw.year + 1) for m in range(1, 13) if (y, m) < (nw.year, nw.month)]; t0 = int(dt.datetime(2020, 1, 1, tzinfo=U).timestamp()); N = (int(dt.datetime(nw.year, nw.month, 1, tzinfo=U).timestamp()) - t0)//900; K = np.full((N, 6), np.nan)
def mon(q):
    b = get(f'https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/15m/BTCUSDT-15m-{q[0]}-{q[1]:02d}.zip'); z = zipfile.ZipFile(io.BytesIO(b)); return [[float(v) for v in r[:11]] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
with ThreadPoolExecutor(10) as p:
    for R in p.map(mon, MS):
        R = np.array(R); t = np.where(R[:, 0] < 1e14, R[:, 0]//1000, R[:, 0]//10**6).astype(np.int64); i = (t - t0)//900; K[i] = np.c_[R[:, 1:5], R[:, 7], R[:, 10]]
c = K[:, 3]; hi, lo, qv, tb = K[:, 1], K[:, 2], K[:, 4], K[:, 5]; L = np.log(c); tm = t0 + (np.arange(N) + 1)*900; hr = (tm//3600) % 24
def roll(x, n, f): w = np.lib.stride_tricks.sliding_window_view(x, n); r = np.full(len(x), np.nan); r[n - 1:] = f(w, axis=1); return r
lg = lambda x, n: np.r_[np.full(n, np.nan), x[:-n]]; r1h = L - lg(L, 4); H12, L12 = lg(roll(hi, 48, np.max), 1), lg(roll(lo, 48, np.min), 1); rng = lg(H12/L12 - 1, 4); vol = roll(qv, 4, np.sum)/lg(roll(qv, 96*7, np.mean)*4, 4); buy = roll(tb, 4, np.sum)/roll(qv, 4, np.sum); tr = L - lg(L, 96*28); dnb = c < L12; rec = np.zeros(N, bool); ld = np.maximum.accumulate(np.where(dnb, np.arange(N), -999)); rec = (c > H12) & (np.arange(N) - ld <= 48)
def first(m, gap=48):
    R = []; l_ = -999
    for i in np.flatnonzero(m):
        if i - l_ > gap: R.append(i)
        l_ = i
    return np.array(R, int)
def fw(I):
    o = {'次数': len(I)}
    for h, nm in ((4, '1小时'), (16, '4小时'), (96, '24小时'), (288, '72小时')):
        J = I[I + h < N]; v = (np.exp(L[J + h] - L[J]) - 1)*100; v = v[np.isfinite(v)]; g = np.random.default_rng(0)
        if len(v) > 8: b = v[g.integers(0, len(v), (3000, len(v)))].mean(1); o[nm] = {'平均%': r_(v.mean()), '95%': [r_(z) for z in np.percentile(b, [2.5, 97.5])], '上涨%': r_((v > 0).mean()*100, 0)}
    return o
S = r1h >= math.log(1.02); allI = first(S); f = lambda m: allI[m[allI]]; HS = {'平时(每12小时取一次)': fw(np.arange(3000, N - 300, 48)), '1小时涨≥2%': fw(allI), '同上,2023年起': fw(allI[tm[allI] > t0 + 86400*1096]), '同上,美股收盘后到亚洲早盘(UTC 21-01点)': fw(f((hr >= 21) | (hr <= 1))), '同上,之前12小时振幅<2.5%': fw(f(rng < .025)), '同上,28天趋势向上': fw(f(tr > 0)), '同上,28天趋势向下': fw(f(tr <= 0)), '先跌破12小时低点、12小时内反手突破12小时高点': fw(first(rec)), '12月24日到1月3日': fw(f(np.array([(lambda z: (z.month == 12 and z.day >= 24) or (z.month == 1 and z.day <= 3))(dt.datetime.fromtimestamp(int(s), U)) for s in tm])))}
out['历史急涨之后'] = HS; I = allI[(allI > 3000)]; out['急涨前特征 对 平时(中位)'] = {k: [r_(np.nanmedian(lg(z, 4)[I]), 3), r_(np.nanmedian(z), 3)] for k, z in {'前12小时振幅': rng, '成交倍数': vol, '主动买占比': buy}.items()}
json.dump(out, open('data/surge.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
