"""(突破放量复核)成交量相对倍数(同一时刻近14天中位数为1)值不值得加:①BTC 5分钟放量当提醒,比价格提醒早多少、误报多少;②放量后的方向;③放进4小时模型;④过滤4小时信号和4小时突破。
只用当时已知数据。写 data/rvol2.json,不改模型,不下单。"""
import os, sys, json, math, io, csv, zipfile, time, warnings, datetime as dt, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'guide.py')).read(); s = s[:s.index("# ---- 加密顺势+目标波动")]; g_ = {'__name__': 'x', '__file__': os.path.join(H_, 'guide.py')}; exec(s, g_); warnings.filterwarnings('ignore')
np, ts, C, K, N, t, o, h, l, c, lc, X, fine, Y, G, Z, F, sg, SIDE, SYN, PP = [g_[k] for k in ('np', 'ts', 'C', 'K', 'N', 't', 'o', 'h', 'l', 'c', 'lc', 'X', 'fine', 'Y', 'G', 'Z', 'F', 'sg', 'SIDE', 'SYN')] + [g_['S']['PP']]; v, tb = g_['L']['v'], g_['L']['tb']; desc = g_['S']['desc']; U = dt.timezone.utc; r_ = lambda x, n=2: round(float(x), n); out = {}; P1 = ts(2025); END = int(t[-1]); FN = '/tmp/rvol2.json' if SYN else 'data/rvol2.json'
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
# ---- ③ 4小时模型
qv = v*c; V1 = rv(qv, 24); V4 = rv(np.stack([np.convolve(np.nan_to_num(qv[:, j]), np.ones(4))[:N] for j in range(K)], 1), 24); V24 = rv(np.stack([np.convolve(np.nan_to_num(qv[:, j]), np.ones(24))[:N] for j in range(K)], 1), 24); lg = lambda x: np.clip(np.log(np.maximum(x, .05)), -3, 4); im = np.clip(2*tb/np.maximum(v, 1e-9) - 1, -1, 1); r1 = np.vstack([np.zeros(K), np.diff(lc, axis=0)])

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

W = (BO[:, 0]//604800).astype(int); TH = (1.25, 1.5, 2, 2.5, 3, 4); u, iv = np.unique(W, return_inverse=True)
def tstat(x, y, w):                                               # 留下减跳过,按周聚类
    a, b = x[y].mean(), x[~y].mean(); z = np.where(y, (x - a)/y.sum(), -(x - b)/(~y).sum()); _, k = np.unique(w, return_inverse=True); return (a - b)/math.sqrt((np.bincount(k, z)**2).sum())
def table(m, lab):
    x, v_, w, j = BO[m, 1], BO[m, 2], W[m], BO[m, 3]; R = {}; T = np.array([tstat(x, v_ >= h_, w) for h_ in TH]); g = np.random.default_rng(1); mx = []
    for _ in range(2000):                                         # 同一个币内打乱放量倍数
        p = v_.copy()
        for q in np.unique(j): k = np.flatnonzero(j == q); sft = g.integers(1, len(k)); p[k] = p[np.roll(k, sft)]
        mx.append(max(tstat(x, p >= h_, w) for h_ in TH if 5 < (p >= h_).sum() < len(p) - 5))
    mx = np.array(mx)
    for h_, tt in zip(TH, T): y = v_ >= h_; R[f'≥{h_}倍'] = {'留下[笔,平均R]': [int(y.sum()), r_(x[y].mean())], '跳过[笔,平均R]': [int((~y).sum()), r_(x[~y].mean())], 't': r_(tt), '校正后p': r_((mx >= tt).mean(), 3)}
    out[lab] = R
for lab, m in (('11个币 21-26', BO[:, 0] > 0), ('只看BTC 21-26', BO[:, 3] == 0), ('其余10币 21-26', BO[:, 3] > 0), ('11个币 做多', BO[:, 4] > 0), ('11个币 做空', BO[:, 4] < 0)): table(m, lab)
y = BO[:, 2] >= 1.5; out['≥1.5倍 逐年[留下R,跳过R,跳过笔数]'] = {yy: [r_(BO[k & y, 1].mean()), r_(BO[k & ~y, 1].mean()), int((k & ~y).sum())] for yy in range(2021, 2027) for k in [(BO[:, 0] >= ts(yy)) & (BO[:, 0] < ts(yy + 1))]}
save(); print(json.dumps(out, ensure_ascii=False))
