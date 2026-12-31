"""成交量相对倍数(同一时刻近14天中位数为1)值不值得加:①BTC 5分钟放量当提醒,比价格提醒早多少、误报多少;②放量后的方向;③放进4小时模型;④过滤4小时信号和4小时突破。
只用当时已知数据。写 data/rvol.json,不改模型,不下单。"""
import os, sys, json, math, io, csv, zipfile, time, warnings, datetime as dt, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'guide.py')).read(); s = s[:s.index("# ---- 加密顺势+目标波动")]; g_ = {'__name__': 'x', '__file__': os.path.join(H_, 'guide.py')}; exec(s, g_); warnings.filterwarnings('ignore')
np, ts, C, K, N, t, o, h, l, c, lc, X, fine, Y, G, Z, F, sg, SIDE, SYN, PP = [g_[k] for k in ('np', 'ts', 'C', 'K', 'N', 't', 'o', 'h', 'l', 'c', 'lc', 'X', 'fine', 'Y', 'G', 'Z', 'F', 'sg', 'SIDE', 'SYN')] + [g_['S']['PP']]; v, tb = g_['L']['v'], g_['L']['tb']; desc = g_['S']['desc']; U = dt.timezone.utc; r_ = lambda x, n=2: round(float(x), n); out = {}; P1 = ts(2025); END = int(t[-1]); FN = '/tmp/rvol.json' if SYN else 'data/rvol.json'
def save(): json.dump(out, open(FN, 'w'), ensure_ascii=False, indent=1, default=float)
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
def rv(x, per, D=14):                                             # x 每行一个时段;per=一天几格;除以前14天同一格的中位数
    p = np.stack([np.r_[np.full((per*k,) + x.shape[1:], np.nan), x[:-per*k]] for k in range(1, D + 1)]); return x/np.maximum(np.nanmedian(p, 0), 1e-9)
# ---- ①② BTC 5分钟
t0 = ts(2022); nw = dt.datetime.now(U); N5 = (int(dt.datetime(nw.year, nw.month, 1, tzinfo=U).timestamp()) - t0)//300; B = np.full((N5, 6), np.nan)
if SYN: q = np.random.default_rng(3); sd = np.exp(np.cumsum(q.normal(0, .05, N5))*0 + np.repeat(q.normal(0, .5, N5//12 + 1), 12)[:N5])*1.2e-3; r = q.standard_t(4, N5)*sd/1.4; p = 3e4*np.exp(np.cumsum(r - r.mean())); O5 = np.r_[3e4, p[:-1]]; vv = sd*q.lognormal(0, .5, N5)*1e9; B = np.c_[O5, np.maximum(O5, p), np.minimum(O5, p), p, vv, vv*np.clip(.5 + r/sd*.1, .1, .9)]
else:
    def mon(q):
        b = get(f'https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/5m/BTCUSDT-5m-{q[0]}-{q[1]:02d}.zip'); z = zipfile.ZipFile(io.BytesIO(b)); return [[float(x) for x in r[:11]] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
    with ThreadPoolExecutor(8) as pp:
        for R in pp.map(mon, [(y, m) for y in range(2022, nw.year + 1) for m in range(1, 13) if (y, m) < (nw.year, nw.month)]): R = np.array(R); i = (R[:, 0]//1000).astype(np.int64); i = (i - t0)//300; g = (i >= 0) & (i < N5); B[i[g]] = R[g][:, [1, 2, 3, 4, 7, 10]]
p5, q5, b5 = np.log(B[:, 3]), B[:, 4], B[:, 5]/B[:, 4]; R5 = rv(q5, 288); op = np.log(B[:, 0]); r5 = p5 - op; tm = t0 + (np.arange(N5) + 1)*300; wk = N5/2016
def lagv(x, n): return np.r_[np.full(n, np.nan), x[:-n]]
def first(m, gap):
    R, l_ = [], -10**9
    for i in np.flatnonzero(m):
        if i - l_ >= gap: R.append(i); l_ = i
    return np.array(R, int)
r5m, r1h, r4h = r5, p5 - lagv(p5, 12), p5 - lagv(p5, 48); PA = (np.abs(r5m) >= .01) | (np.abs(r1h) >= .02) | (np.abs(r4h) >= .03); ev = {}
fh = lambda n: np.r_[np.lib.stride_tricks.sliding_window_view(np.nan_to_num(np.log(B[1:, 1])), n).max(1), np.full(n, np.nan)][:N5]; fl = lambda n: np.r_[np.lib.stride_tricks.sliding_window_view(np.nan_to_num(np.log(B[1:, 2]), nan=99), n).min(1), np.full(n, np.nan)][:N5]
BIG = {n: np.maximum(fh(n) - p5, p5 - fl(n)) >= .015 for n in (12, 48)}; okk = np.isfinite(R5) & np.isfinite(r4h); base = {n: BIG[n][okk].mean()*100 for n in BIG}; hot = np.convolve(np.nan_to_num(PA*1.), np.ones(12))[:N5] > 0
out['①平时未来1/4小时内波动≥1.5%的概率%'] = [r_(base[12], 1), r_(base[48], 1)]; pr = first(PA, 48)
def boot(x, w): u, iv = np.unique(w, return_inverse=True); a, n = np.bincount(iv, x), np.bincount(iv); g = np.random.default_rng(0).integers(0, len(u), (2000, len(u))); return [r_(z, 1) for z in np.percentile(a[g].sum(1)/n[g].sum(1), [2.5, 97.5])]
for th in (3, 5, 8, 12):
    for nm, m in (('全部', okk), ('价格还没报警(前1小时内也没有)', okk & ~hot & ~PA)):
        I = first((R5 >= th) & m, 24); I = I[I < N5 - 300]; e = {'每周几次': r_(len(I)/wk, 1), '之后1小时内波动≥1.5%的%': r_(BIG[12][I].mean()*100, 1), '4小时内%': r_(BIG[48][I].mean()*100, 1)}
        for h_, z in ((12, '1小时'), (48, '4小时'), (288, '24小时')):
            for lab, d in (('顺着K线', np.sign(r5[I])), ('顺着主动买卖', np.sign(b5[I] - .5))): x = d*(p5[I + h_] - p5[I])*1e4; x = np.nan_to_num(x); e[f'{lab}{z}毛bp 22-24/25-26'] = [r_(x[tm[I] < P1].mean(), 1), r_(x[tm[I] >= P1].mean(), 1)] + boot(x, tm[I]//604800)
        ev[f'≥{th}倍 {nm}'] = e
out['①②BTC 5分钟放量'] = ev; ld = {}
for th in (3, 5, 8):
    q = (R5 >= th) & okk; le = []; 
    for i in pr: w = np.flatnonzero(q[max(0, i - 12):i]); le.append((i - (max(0, i - 12) + w[0]))*5 if len(w) else 0)
    le = np.array(le); ld[f'≥{th}倍'] = {'价格报警前1小时内已放量的%': r_((le > 0).mean()*100, 0), '提前分钟(中位)': r_(np.median(le[le > 0]) if (le > 0).any() else 0, 0), '随便一小时内也会出现的%': r_((np.convolve(q*1., np.ones(12))[:N5] > 0)[okk].mean()*100, 0)}
out['①比价格报警早多少(价格报警共%d次)' % len(pr)] = ld; save()
# ---- ③ 4小时模型
qv = v*c; V1 = rv(qv, 24); V4 = rv(np.stack([np.convolve(np.nan_to_num(qv[:, j]), np.ones(4))[:N] for j in range(K)], 1), 24); V24 = rv(np.stack([np.convolve(np.nan_to_num(qv[:, j]), np.ones(24))[:N] for j in range(K)], 1), 24); lg = lambda x: np.clip(np.log(np.maximum(x, .05)), -3, 4); im = np.clip(2*tb/np.maximum(v, 1e-9) - 1, -1, 1); r1 = np.vstack([np.zeros(K), np.diff(lc, axis=0)])
E = [lg(V1), lg(V4), lg(V24), lg(V1)*np.sign(r1), lg(V4)*np.sign(lc - np.vstack([np.full((4, K), np.nan), lc[:-4]])), lg(V1)*im, np.repeat(lg(V1)[:, :1], K, 1), np.repeat(lg(V4)[:, :1], K, 1)]; XP = np.concatenate([X, np.nan_to_num(np.stack(E, 2)).astype('f4')], 2); ii_ = np.arange(N)
import lightgbm as lgb
from sklearn.ensemble import HistGradientBoostingRegressor as HR
def nonov(P, th, sel):
    i_, j_ = np.nonzero((np.abs(P) > np.broadcast_to(np.asarray(th).reshape(-1, 1) if np.ndim(th) else th, P.shape)) & sel); fc = [-1]*K; W = []
    for i, j in zip(i_, j_):
        if i >= fc[j] and np.isfinite(Y[i, j]): d = 1. if P[i, j] > 0 else -1.; W.append((t[i] + 3600, t[i] + 5*3600, j, d*(Y[i, j] - G[i, j]) - 2*SIDE[j], d, i)); fc[j] = i + 4
    return np.array(W).reshape(-1, 6)
def rep(R): f = lambda R, a, b: {q: x for q, x in desc(R[:, :5], a, b, 1/K).items() if q in ('n', 'bp', 't', '夏普')} if len(R) > 10 else {'n': len(R)}; return {'22-24': f(R[R[:, 0] < P1], ts(2022), P1), '25-26': f(R[R[:, 0] >= P1], P1, END)}
T4 = np.concatenate([nonov(np.where(sel, p, 0), th, sel) for y0, a0, a1, sel, p, th in PP]); M3 = {'现在的做法': rep(T4)}
for md in ('树', 'LightGBM'):
    for fs, XX in (('原特征', X), ('加成交倍数', XP)):
        W = []
        for y0 in range(2022, 2027):
            a, b = ts(y0), min(ts(y0 + 1), END); tr = fine & ((t < a - 5*3600) & (ii_ % 3 == 0))[:, None] & np.isfinite(Z); te = fine & ((t >= a) & (t < b))[:, None]; m = (HR(max_iter=80, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=1500, l2_regularization=30, random_state=0) if md == '树' else lgb.LGBMRegressor(n_estimators=80, learning_rate=.04, num_leaves=12, min_child_samples=1500, reg_lambda=30, subsample=.7, subsample_freq=1, colsample_bytree=.7, random_state=0, verbose=-1)).fit(XX[tr], Z[tr]); th = np.quantile(np.abs(m.predict(XX[tr])), .98); P = np.zeros(lc.shape); P[te] = m.predict(XX[te]); W.append(nonov(P, th, te))
        M3[f'{md} {fs}'] = rep(np.concatenate(W))
out['③4小时模型'] = M3
# ---- ④ 过滤
def grp(x, y, w):
    a, b = x[y], x[~y]; o_ = {'留下': [len(a), r_(a.mean(), 2)], '跳过': [len(b), r_(b.mean(), 2)]}
    if min(len(a), len(b)) > 15: u, iv = np.unique(w, return_inverse=True); g = np.random.default_rng(0).integers(0, len(u), (3000, len(u))); f = lambda m: (np.bincount(iv, x*m, len(u))[g].sum(1)/np.maximum(np.bincount(iv, m*1., len(u))[g].sum(1), 1)); d = f(y) - f(~y); o_['差95%'] = [r_(z, 2) for z in np.percentile(d, [2.5, 97.5])]
    return o_
i4, j4 = T4[:, 5].astype(int), T4[:, 2].astype(int); x4 = T4[:, 3]*1e4; w4 = (T4[:, 0]//604800).astype(int); F4 = {}
for nm, VV in (('1小时量', V1), ('4小时量', V4)):
    for th in (1, 1.5, 2.5): y = VV[i4, j4] >= th; F4[f'4小时信号:{nm}≥{th}倍才做(净bp)'] = {p: grp(x4[m], y[m], w4[m]) for p, m in (('22-24', T4[:, 0] < P1), ('25-26', T4[:, 0] >= P1))}
n4 = N//4; off = int((-t[0]//3600) % 4); ix = np.arange(off, N - 4, 4); O4, H4, L4, C4 = o[ix], np.stack([h[ix + k] for k in range(4)]).max(0), np.stack([l[ix + k] for k in range(4)]).min(0), c[ix + 3]; VB = V4[ix + 3]; BO = []
for j in range(K):
    hh, ll, cc = H4[:, j], L4[:, j], C4[:, j]; tr_ = np.r_[np.nan, np.maximum(hh[1:], cc[:-1]) - np.minimum(ll[1:], cc[:-1])]; pos = None
    for i in range(75, len(ix) - 1):
        if pos:
            e, d, st_, a_, i_, best = pos
            if (ll[i] <= st_) if d > 0 else (hh[i] >= st_): px = st_ if (O4[i, j] - st_)*d > 0 else O4[i, j]; BO.append((t[ix[i_]] + 14400, ((px/e - 1)*d - 2*SIDE[j])/(2*a_/e), VB[i_, j], j, d)); pos = None
            else: best = max(best, hh[i]) if d > 0 else min(best, ll[i]); at = tr_[i - 13:i + 1].mean(); ns = best - d*3*at; pos = (e, d, max(st_, ns) if d > 0 else min(st_, ns), a_, i_, best)
        if pos is None and np.isfinite(hh[i - 60:i + 1]).all():
            d = 1 if cc[i] > hh[i - 60:i].max() else -1 if cc[i] < ll[i - 60:i].min() else 0
            if d: at = tr_[i - 13:i + 1].mean(); pos = (cc[i], d, cc[i] - d*2*at, at, i, cc[i]) if np.isfinite(at) else None
BO = np.array(BO); BO = BO[np.isfinite(BO).all(1) & (BO[:, 0] >= ts(2021))]
for th in (1, 1.5, 2.5, 4): y = BO[:, 2] >= th; F4[f'4小时突破:突破那根≥{th}倍才做(R)'] = {p: grp(BO[m, 1], y[m], (BO[m, 0]//604800).astype(int)) for p, m in (('21-24', BO[:, 0] < P1), ('25-26', BO[:, 0] >= P1))}
out['④过滤'] = F4
if not SYN:                                                       # 今早这次
    z = json.loads(get('https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=1000&startTime=%d' % ((ts(2026) + 86400*350)*1000))); A = z
    while len(z) == 1000: z = json.loads(get('https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=1000&startTime=%d' % (z[-1][0] + 300000))); A += z
    a = np.array([[x[0]/1000, float(x[4]), float(x[7]), float(x[10])] for x in A]); R = rv(a[:, 2], 288, 13); f = lambda s: dt.datetime.fromtimestamp(s + 28800 + 300, U).strftime('%m-%d %H:%M'); i = np.flatnonzero((R >= 3) & (a[:, 0] >= int(dt.datetime(2026, 12, 30, 12, tzinfo=U).timestamp()))); out['今早(收盘时刻,价,倍数,主动买%)'] = [[f(a[k, 0]), a[k, 1], r_(R[k], 1), r_(a[k, 3]/a[k, 2]*100, 0)] for k in i]; k = a[:, 0] >= int(dt.datetime(2026, 12, 24, tzinfo=U).timestamp()); out['近一周≥5倍次数'] = int((R[k] >= 5).sum())
save(); print(json.dumps(out, ensure_ascii=False, default=float))
