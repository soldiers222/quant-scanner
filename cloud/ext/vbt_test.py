"""实测 vectorbt:4950 组均线交叉(BTC 1小时,多空都做),用 2021-23 挑选,看 2024 年以后还灵不灵;同样流程跑在打乱顺序的假行情上做对照;并和自己写的回测核对。写 data/vbt.json。"""
import gc, sys, io, csv, json, time, zipfile, urllib.request, datetime as dt, itertools, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd; warnings.filterwarnings('ignore'); import vectorbt as vbt
U = dt.timezone.utc; SYN = '--synthetic' in sys.argv; now = dt.datetime.now(U); FEE = .00046; CH = 50; r_ = lambda x, n=2: round(float(x), n); out = {'版本': vbt.__version__}
def mon(q):
    b = urllib.request.urlopen(urllib.request.Request(f'https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-{q[0]}-{q[1]:02d}.zip', headers={'User-Agent': 'x'}), timeout=60).read(); z = zipfile.ZipFile(io.BytesIO(b)); return [[int(r[0]), float(r[4])] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
if SYN: n = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 8000; p = 100*np.exp(np.cumsum(np.random.default_rng(0).standard_t(4, n)*.004)); ix = pd.date_range('2021-01-01' if n > 9000 else '2023-07-01', periods=n, freq='h')
else:
    with ThreadPoolExecutor(10) as e: R = sum(e.map(mon, [(y, m) for y in range(2020, now.year + 1) for m in range(1, 13) if (y, m) >= (2020, 12) and (y, m) < (now.year, now.month)]), [])
    a = np.array(R, float); t = np.where(a[:, 0] < 1e14, a[:, 0]/1e3, a[:, 0]/1e6); ix = pd.to_datetime(t, unit='s'); p = a[:, 1]
W = list(range(5, 105, 5)) + list(range(110, 510, 10)) + list(range(520, 1320, 20)) if not SYN else list(range(5, 105, 5)); PR = list(itertools.combinations(W, 2)); out['组数'] = len(PR); cut = ix < '2024-01-01'; use = ix >= '2021-01-01'
def allrun(px):
    s = pd.Series(px, index=ix); M = {w: s.rolling(w).mean().values for w in W}; T1, T2 = [], []; t0 = time.time()
    for k in range(0, len(PR), CH):
        q = PR[k:k + CH]; up = np.stack([M[f] > M[g] for f, g in q], 1); ok = np.stack([np.isfinite(M[g]) for _, g in q], 1); col = pd.MultiIndex.from_tuples(q); D = lambda x: pd.DataFrame(x, index=ix, columns=col); c = pd.DataFrame(np.repeat(px[:, None], len(q), 1), index=ix, columns=col)
        pf = vbt.Portfolio.from_signals(c, entries=D(up & ok), short_entries=D(~up & ok), fees=FEE, freq='1h', init_cash=100., size=np.inf); r = pf.returns().values; sh = lambda m: r[m].mean(0)/(r[m].std(0) + 1e-12)*8760**.5; T1.append(sh(cut & use)); T2.append(sh(~cut)); del pf, r, c, up, ok; gc.collect()
    return np.concatenate(T1), np.concatenate(T2), time.time() - t0
def summ(a, b, sec):
    o = np.argsort(-a); f = lambda i: {'挑选期夏普': r_(np.median(a[i])), '之后夏普(中位)': r_(np.median(b[i])), '之后仍赚钱%': r_((b[i] > 0).mean()*100, 0)}; n = len(a); rk = lambda x: np.argsort(np.argsort(x)); lose = a <= 0
    return {'用时秒': r_(sec, 0), '两段排名相关': r_(np.corrcoef(rk(a), rk(b))[0, 1]), '第1名': f(o[:1]), '前10名': f(o[:10]), '前1%': f(o[:max(1, n//100)]), '全部': f(o), '挑选期亏钱被淘汰的%': r_(lose.mean()*100, 0), '被淘汰的之后其实赚钱%': r_((b[lose] > 0).mean()*100, 0) if lose.any() else None, '留下的之后亏钱%': r_((b[~lose] <= 0).mean()*100, 0) if (~lose).any() else None, '第1名参数': PR[o[0]]}
a, b, s = allrun(p); out['真实BTC'] = summ(a, b, s); F = []; L = np.diff(np.log(p)); L = L - L.mean()
for k in range(1 if SYN else 5): g = np.random.default_rng(k); q = p[0]*np.exp(np.r_[0, np.cumsum(g.permutation(L))]); a, b, s = allrun(q); F.append(summ(a, b, s))
out['打乱顺序的假行情(本来就没有规律)'] = F
f, g = 20, 100; S_ = pd.Series(p); up = (S_.rolling(f).mean() > S_.rolling(g).mean()).values; pos = np.where(np.isfinite(S_.rolling(g).mean()), np.where(up, 1, -1), 0); ret = np.r_[0, pos[:-1]*(p[1:]/p[:-1] - 1)] - FEE*np.abs(np.diff(np.r_[0, pos])); c = pd.Series(p, index=ix); pf = vbt.Portfolio.from_signals(c, entries=pd.Series(pos > 0, index=ix), short_entries=pd.Series(pos < 0, index=ix), fees=FEE, freq='1h', init_cash=100., size=np.inf); r = pf.returns().values; out['和自己的回测核对(20/100)'] = {'每小时收益相关': r_(np.corrcoef(r, ret)[0, 1], 4), '夏普 vectorbt/自己': [r_(r.mean()/r.std()*8760**.5), r_(ret.mean()/ret.std()*8760**.5)]}
json.dump(out, open('/tmp/vbt.json' if SYN else 'data/vbt.json', 'w'), ensure_ascii=False, indent=1, default=str); print(json.dumps(out, ensure_ascii=False, default=str))
