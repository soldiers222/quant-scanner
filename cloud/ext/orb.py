"""评估帖子的4条规则:15分钟区间突破 + 成交量≥过去30分钟平均的2.5倍 + BTC方向一致 + 止损1.5%/止盈2.5%(价格),25倍。
1分钟K线,11个币,2022年至今;信号收盘后下一根开盘进,同一根K线里止损止盈都碰到算止损;每币同时一笔。写 data/orb.json,不下单。"""
import sys, io, csv, json, zipfile, time, math, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
U = dt.timezone.utc; SYN = '--synthetic' in sys.argv; C = ['BTC', 'ETH', 'SOL', 'XRP', 'DOGE', 'BNB', 'ADA', 'LINK', 'AVAX', 'LTC', 'SUI']; SL = dict(zip(C, (.1, .2, .5, 1, 2.5, 1, 2.5, 2.5, 2.5, 2.5, 2.5))); COST = {c: 2*(4.5 + SL[c])/1e4 for c in C}; T0 = int(dt.datetime(2022, 1, 1, tzinfo=U).timestamp()); now = dt.datetime.now(U); T1 = int(dt.datetime(now.year, now.month, 1, tzinfo=U).timestamp()); N = (T1 - T0)//60; P1 = (int(dt.datetime(2025, 1, 1, tzinfo=U).timestamp()) - T0)//60; r_ = lambda x, n=2: round(float(x), n); out = {'time': now.isoformat(), '来回成本bp': {c: r_(COST[c]*1e4, 1) for c in C}}
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
def load(c):
    a = np.full((N, 5), np.nan); M = [(y, m) for y in range(2022, now.year + 1) for m in range(1, 13) if (y, m) < (now.year, now.month)]
    if SYN: g = np.random.default_rng(C.index(c)); s = np.exp(np.repeat(g.normal(0, .5, N//60 + 1), 60)[:N])*8e-4; r = np.random.default_rng(99).standard_t(4, N)*s*.5 + g.standard_t(4, N)*s*.5; p = 100*np.exp(np.cumsum(r - r.mean())); o = np.r_[100, p[:-1]]; return np.c_[o, np.maximum(o, p), np.minimum(o, p), p, g.lognormal(0, 1, N)]
    for y, m in M:
        b = get(f'https://data.binance.vision/data/futures/um/monthly/klines/{c}USDT/1m/{c}USDT-1m-{y}-{m:02d}.zip')
        if not b: continue
        z = zipfile.ZipFile(io.BytesIO(b)); f = io.TextIOWrapper(z.open(z.namelist()[0])); h = f.readline(); x = np.loadtxt(f, delimiter=',', usecols=range(6), ndmin=2)
        if h[0].isdigit(): x = np.vstack([np.array([float(v) for v in h.split(',')[:6]]), x])
        i = (x[:, 0]//60000).astype(np.int64) - T0//60; g = (i >= 0) & (i < N); a[i[g]] = x[g, 1:6]
    return a
def lag(x, n): r = np.full(len(x), np.nan); r[n:] = x[:-n]; return r
def rmax(x, n, f): w = np.lib.stride_tricks.sliding_window_view(x, n); r = np.full(len(x), np.nan); r[n - 1:] = f(w, axis=1); return r
def mean(x, n): s = np.cumsum(np.r_[0, np.nan_to_num(x)]); r = np.full(len(x), np.nan); r[n - 1:] = (s[n:] - s[:-n])/n; return r
def sim(o, h, l, c, E, D, sl, tp, cost):
    """E=进场那根的序号(开盘进),D=方向。返回 [序号, 净收益, 是否止盈, 持有分钟]"""
    R = []; free = 0; n = len(o)
    for i, d in zip(E, D):
        if i < free or i >= n - 2 or not np.isfinite(o[i]): continue
        e = o[i]; s, t = e*(1 - d*sl), e*(1 + d*tp); a = i
        while True:
            b = min(a + 720, n); hh, ll = h[a:b], l[a:b]; ks = (ll <= s) if d > 0 else (hh >= s); kt = (hh >= t) if d > 0 else (ll <= t); q = ks | kt
            if q.any():
                k = int(q.argmax()); j = a + k
                if ks[k]: x = s if (o[j] - s)*d > 0 or j == i else o[j]; win = 0          # 跳空穿过止损按开盘价
                else: x = t; win = 1
                break
            if b >= n: j = n - 1; x = c[j]; win = 0; break
            a = b
        if np.isfinite(x): R.append((i, (x/e - 1)*d - cost, win, j - i))
        free = j + 1
    return np.array(R).reshape(-1, 4)
def one(c, a, btc):
    o, h, l, p, v = a.T; R = {}; g = np.random.default_rng(7 + C.index(c))
    for bar in (1, 5):                                            # 用1分钟或5分钟K线收盘确认
        if bar == 5: m = len(o)//5*5; q = a[:m].reshape(-1, 5, 5); O, H, L, P, V = q[:, 0, 0], q[:, :, 1].max(1), q[:, :, 2].min(1), q[:, 4, 3], q[:, :, 4].sum(1)
        else: O, H, L, P, V = o, h, l, p, v
        n15, n30 = 15//bar, 30//bar; hi, lo = lag(rmax(H, n15, np.max), 1), lag(rmax(L, n15, np.min), 1); up, dn = P > hi, P < lo; vol = V >= 2.5*lag(mean(V, n30), 1); bc = btc if bar == 1 else btc[4::5][:len(P)]; b15 = np.sign(bc/lag(bc, n15) - 1); d = np.where(up, 1, np.where(dn, -1, 0)); S = {'只看突破': d, '突破+放量': d*vol, '突破+BTC同向': d*(b15 == d), '四条全用': d*vol*(b15 == d), '四条全用,反着做': -d*vol*(b15 == d)}
        for k, z in S.items(): i = np.flatnonzero(z); R[f'{bar}分钟K线 {k}'] = sim(o, h, l, p, (i + 1)*bar, z[i], .015, .025, COST[c])
        z = S['四条全用']; i = np.flatnonzero(z)
        if bar == 5:
            for nm, (sl, tp) in {'止损0.75%止盈1.25%': (.0075, .0125), '止损3%止盈5%': (.03, .05), '止损1.5%止盈1.5%': (.015, .015), '止损2.5%止盈1.5%': (.025, .015)}.items(): R[f'5分钟K线 四条全用 {nm}'] = sim(o, h, l, p, (i + 1)*5, z[i], sl, tp, COST[c])
            q = np.sort(g.integers(100, len(o)//5 - 10, len(i))); R['对照:随机时间随机方向'] = sim(o, h, l, p, q*5, g.choice([-1, 1], len(q)), .015, .025, COST[c])
    return R
btc = load('BTC'); f = btc[:, 3]; ALL = {}
def job(c): a = btc if c == 'BTC' else load(c); return c, one(c, a, f)
with ThreadPoolExecutor(3) as p:
    for c, R in p.map(job, C):
        print(c, {k: len(v) for k, v in list(R.items())[:4]}, flush=True)
        for k, v in R.items(): ALL.setdefault(k, {})[c] = v
def st(X):
    if len(X) < 30: return {'笔': len(X)}
    v = X[:, 1]; w = (X[:, 0]//10080).astype(int); u, iv = np.unique(w, return_inverse=True); s, n = np.bincount(iv, v), np.bincount(iv); g = np.random.default_rng(0).integers(0, len(u), (2000, len(u))); b = s[g].sum(1)/n[g].sum(1); return {'笔': len(X), '止盈%': r_(X[:, 2].mean()*100, 1), '每笔净%': r_(v.mean()*100, 3), '95%区间': [r_(q*100, 3) for q in np.percentile(b, [2.5, 97.5])], '持有中位小时': r_(np.median(X[:, 3])/60, 1)}
for k, G in ALL.items(): X = np.concatenate(list(G.values())); out.setdefault('规则', {})[k] = {'22-24': st(X[X[:, 0] < P1]), '25-26': st(X[X[:, 0] >= P1])}
G = ALL['5分钟K线 四条全用']; out['5分钟四条全用 分币(每笔净%,22-24/25-26)'] = {c: [r_(X[X[:, 0] < P1, 1].mean()*100, 3), r_(X[X[:, 0] >= P1, 1].mean()*100, 3)] for c, X in G.items() if len(X) > 50}
# 25倍、每笔用账户10%做保证金:从100开始,单做BTC
def path(X, lev=25, frac=.1):
    e = 1.; half = None
    for j, r in enumerate(X[:, 1]):
        e *= max(1 + frac*max(lev*r, -1), 1e-9)
        if half is None and e < .5: half = j + 1
    return {'笔': len(X), '100变成': r_(e*100, 2), '亏一半用了几笔': half}
out['25倍 每笔用10%账户做保证金'] = {}
for k in ('1分钟K线 四条全用', '5分钟K线 四条全用'): X = np.concatenate(list(ALL[k].values())); X = X[np.argsort(X[:, 0], kind='stable')]; Y = X[X[:, 0] >= P1]; out['25倍 每笔用10%账户做保证金'][k] = {'只做BTC 25-26': path(ALL[k]['BTC'][ALL[k]['BTC'][:, 0] >= P1]), '11个币 25-26': path(Y)}
json.dump(out, open('/tmp/orb.json' if SYN else 'data/orb.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
