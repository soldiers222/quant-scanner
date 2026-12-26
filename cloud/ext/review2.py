"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/review2.json,不改模型,不下单。"""
import os, sys, json, math, datetime as dt, warnings
import numpy as np
warnings.filterwarnings('ignore'); H_ = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H_, '..', 'swing', 'swing.py')).read(); U = dt.timezone.utc
def rep(a, b):
    global src
    assert src.count(a) == 1, a[:60]; src = src.replace(a, b)
rep("            for lab, q in (('全部'", "            if k == '平均': PP.append((y, a0, a1, sel, P.copy(), th[k]))\n            for lab, q in (('全部'")
rep("    g, th, M = fit(int(t[-1]) + 10**9)", "    globals()['L'] = dict(locals()); return\n    g, th, M = fit(int(t[-1]) + 10**9)")
rep("NOW = int(time.time())//86400*86400", "NOW = int(time.time())//3600*3600")
rep("    return a, fr, int(has.sum())", """    if spot:                                               # 官方日文件还没出的最近几天,用现货接口补
        for r in json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1h&limit=200') or b'[]'):
            i = (int(r[0])//1000 - T0)//3600
            if 0 <= i < N and not np.isfinite(a[i, 3]): a[i] = [float(r[j]) for j in (1, 2, 3, 4, 5, 9)]
    return a, fr, int(has.sum())""")
S = {'__name__': 'swing', 'PP': []}; exec(compile(src, 'swing', 'exec'), S); av = sys.argv; SYN = S['SYN']; S['live'](); L = S['L']; globals().update({k: L[k] for k in ('X', 'ok', 'Z', 'Y', 'G', 't', 'N', 'o', 'h', 'l', 'c', 'lc', 'r1', 'tr3', 'fine', 'size', 'di', 'yy', 'dd_', 'F', 'R', 'sg')}); C, SIDE, ts = S['C'], S['SIDE'], S['ts']; K = len(C); H = 4
out = {'time': dt.datetime.now(U).isoformat()}; ST = (ts(2021), ts(2025), int(t[-1])); YS = [p[0] for p in S['PP']]
def save(): json.dump(out, open('/tmp/review2.json' if SYN else 'data/review2.json', 'w'), ensure_ascii=False, indent=1, default=str)
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)}
two = lambda z: {'21-24': per(z, ST[0], ST[1]), '25-26': per(z, ST[1], 9e9)}
fd = F[di + 25] - F[di + 1]
def pnl(s): s = np.nan_to_num(s); return (s*(yy - fd)).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), s]), axis=0))*SIDE).sum(1)
T3 = np.where(fine, tr3, 0)[di]; BASE = T3*np.nan_to_num(size[di])/K; Zb = pnl(BASE); out['基准顺势'] = two(Zb)
dr = np.log(o[di + 1]/np.vstack([np.full((1, K), np.nan), o[di[:-1] + 1]])); nd = len(di)
def maxt(Zs, B=4000, bl=20):
    D = np.stack([sc_(z) for z in Zs], 1) - Zb[m][:, None]; n = len(D); g = np.random.default_rng(1); st = np.zeros((B, n), int); nb = D.mean(0); e = D - nb
    def se(x): w = x - x.mean(0); v = (w**2).mean(0); return np.sqrt(np.maximum(v + 2*sum((1 - k/(bl*2))*(w[k:]*w[:-k]).sum(0)/n for k in range(1, bl*2)), 1e-18)/n)
    s0 = se(D); t0 = nb/s0; mx = np.zeros(B); one = np.zeros((B, D.shape[1]))
    for r in range(B):
        ix = np.zeros(n, int); cur = g.integers(n)
        nw = g.random(n) < 1/bl; js = g.integers(0, n, n)
        for k in range(n): cur = js[k] if nw[k] else (cur + 1) % n; ix[k] = cur
        x = e[ix].mean(0)/s0; one[r] = x; mx[r] = x.max()
    return t0, (one >= t0).mean(0), (mx[:, None] >= t0).mean(0)

from scipy.stats import rankdata
import urllib.request, io, csv, zipfile
from concurrent.futures import ThreadPoolExecutor
m = dd_ >= ts(2021); sc_ = lambda z: z[m]/max(z[m].std(), 1e-12)*Zb[m].std(); A = {}; s1 = np.nan_to_num(size[di]); yr = lambda z: {y: round(float(z[(dd_ >= ts(y)) & (dd_ < ts(y+1))].sum()*100), 1) for y in range(2021, 2027)}
pv = np.array([np.std(Zb[max(0, i-60):i])*365**.5 if i > 60 else .15 for i in range(nd)]); kv = np.clip(.15/np.maximum(pv, .02), .25, 1.); kv0 = kv; out['倍数对照'] = {int(dd_[i]): round(float(kv[i]), 3) for i in range(nd-40, nd)}
def met(j):
    s_ = C[j] + 'USDT'; days = [dt.date(2021, 12, 1) + dt.timedelta(k) for k in range((dt.datetime.now(U).date() - dt.date(2021, 12, 1)).days)]; R_ = np.full((N, 5), np.nan); G_ = S['get']
    with ThreadPoolExecutor(24) as p: B_ = list(p.map(lambda d: G_(f'https://data.binance.vision/data/futures/um/daily/metrics/{s_}/{s_}-metrics-{d}.zip'), days))
    for b in B_:
        if not b: continue
        try: z = zipfile.ZipFile(io.BytesIO(b)); q = list(csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]))))
        except Exception: continue
        for r in q:
            w = r['create_time']; 
            if w[14:16] != '00': continue
            i = int((dt.datetime.fromisoformat(w[:19]).replace(tzinfo=U).timestamp() - t[0])//3600) - 1      # 整点的数据 → 刚收完的那根
            if 0 <= i < N:
                for n_, f_ in enumerate(('sum_open_interest', 'count_toptrader_long_short_ratio', 'sum_toptrader_long_short_ratio', 'count_long_short_ratio', 'sum_taker_long_short_vol_ratio')):
                    try: R_[i, n_] = float(r[f_])
                    except Exception: pass
    print(C[j], int(np.isfinite(R_[:, 0]).sum()), flush=True); return R_


if SYN: MM = np.exp(np.random.default_rng(3).normal(0, .3, (N, K, 5)))
else: MM = np.stack([met(j) for j in range(K)], 1)
roll, lag, ext, get = S['roll'], S['lag'], S['ext'], S['get']; v, tb, fr = L['v'], L['tb'], L['fr']; one = np.ones((1, K))
def zs(x, n): g = roll(np.isfinite(x)*1., n) > .9; mu = roll(np.nan_to_num(x), n); sd = np.sqrt(np.maximum(roll(np.nan_to_num(x)**2, n) - mu**2, 1e-12)); return np.where(g & np.isfinite(x), (x - mu)/sd, np.nan)
def hourly(d): a = np.full(N, np.nan); [a.__setitem__((k - int(t[0]))//3600, x) for k, x in d.items() if 0 <= (k - int(t[0]))//3600 < N]; return a
def ffill(a, n=6):
    a = a.copy(); last = -99
    for i in range(len(a)):
        if np.isfinite(a[i]): last = i
        elif i - last <= n: a[i] = a[last]
    return a
# ---- 以前没用的外部指标:Coinbase溢价、期权隐含波动率、美股、恐慌指数
cb, dv, spx, vix = [np.full(N, np.nan) for _ in range(4)]; miss = []
if SYN: g_ = np.random.default_rng(8); cb, dv, spx, vix = [np.cumsum(g_.normal(0, .001, N)) + q for q in (0, 60, 8, 20)]
else:
    def cbq(a): b = get(f'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={dt.datetime.fromtimestamp(a, U):%Y-%m-%dT%H:%M:%SZ}&end={dt.datetime.fromtimestamp(a + 299*3600, U):%Y-%m-%dT%H:%M:%SZ}'); return json.loads(b) if b else []
    try:
        with ThreadPoolExecutor(5) as p: Q = list(p.map(cbq, range(ts(2021), int(t[-1]) + 1, 300*3600)))
        cb = np.log(hourly({int(r[0]): float(r[4]) for q in Q for r in q})) - lc[:, 0]
    except Exception as e: miss.append(f'Coinbase {e}')
    try:
        D_ = {}
        for a in range(ts(2021, 3, 24), int(t[-1]) + 1, 900*3600):
            r = json.loads(get(f'https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&resolution=3600&start_timestamp={a*1000}&end_timestamp={(a + 900*3600)*1000}'))['result']['data']; D_.update({int(x[0])//1000: float(x[4]) for x in r})
        dv = hourly(D_)
    except Exception as e: miss.append(f'DVOL {e}')
    try:
        import yfinance as yf
        for nm in ('^GSPC', '^VIX'):
            q = yf.Ticker(nm).history(start='2020-10-01', interval='1d')['Close']; a = np.full(N, np.nan)
            for i_, x in q.items():
                k = (int(dt.datetime(i_.year, i_.month, i_.day, 21, tzinfo=U).timestamp()) - int(t[0]))//3600 - 1     # 收盘后才可用
                if 0 <= k < N: a[k] = float(x)
            a = ffill(a, 24*6); spx, vix = (np.log(a), vix) if nm == '^GSPC' else (spx, a)
    except Exception as e: miss.append(f'美股 {e}')
col = lambda a: a[:, None]*one; cb1 = ffill(cb, 3)[:, None]; dv1 = ffill(dv, 3)[:, None]
OI = np.log(np.where(MM[:, :, 0] > 0, MM[:, :, 0], np.nan)); LS, TP = [np.log(np.where(MM[:, :, q] > 0, MM[:, :, q], np.nan)) for q in (3, 2)]
nr = lambda n: R[n]/sg/math.sqrt(n); wd = ((t//86400) + 4) % 7; rng = h - l
DIRF = {'7天涨跌': nr(168), '14天涨跌': nr(336), '28天涨跌': nr(672), '3天涨跌(追高程度)': nr(72), '24小时涨跌': nr(24), '4小时涨跌': nr(4), '主动买卖4小时': 2*roll(tb, 4)/roll(v, 4) - 1, '主动买卖24小时': 2*roll(tb, 24)/roll(v, 24) - 1, '资金费率24小时': roll(fr, 24), '资金费率7天': roll(fr, 168), '散户多空比': zs(LS, 720), '大户持仓比': zs(TP, 720), 'Coinbase溢价24小时': col(zs(roll(cb1, 24), 720)[:, 0]), 'Coinbase溢价4小时': col(zs(roll(cb1, 4), 720)[:, 0]), '美股20日趋势': col(spx - lag(spx[:, None], 480)[:, 0]), '美股昨日涨跌': col(spx - lag(spx[:, None], 24)[:, 0]), '全体同向程度(7天)': col(np.nanmean(np.sign(R[168]), 1)), 'BTC的28天涨跌': col(nr(672)[:, 0]), '7/14/28天一致度': tr3}
RAWF = {'持仓量24小时增幅': zs(OI - lag(OI, 24), 720), '持仓量7天增幅': zs(OI - lag(OI, 168), 720), '成交量24小时/30天': np.log(roll(v, 24)/roll(v, 720)), '成交量4小时/30天': np.log(roll(v, 4)/roll(v, 720)), '波动24小时/30天': np.log(np.sqrt(roll(r1**2, 24))/np.sqrt(roll(r1**2, 720))), '期权隐含波动率': col(zs(dv1, 720)[:, 0]), '隐含减实际波动': col(dv - np.sqrt(roll(r1**2, 720))[:, 0]*8760**.5*100), '恐慌指数VIX': col(vix), '周末': col(np.where((wd == 6) | (wd == 0), 1., 0.))}
FEAT = {**{k: (np.broadcast_to(x, lc.shape), 1) for k, x in DIRF.items()}, **{k: (np.broadcast_to(x, lc.shape), 0) for k, x in RAWF.items()}}
out['取不到'] = miss; out['数据覆盖'] = {k: round(float(np.isfinite(x[t >= ts(2022)]).mean()), 2) for k, (x, _) in FEAT.items()}; save()
# ---- 4小时突破:和线上同规则,小时线推进;成绩按首仓风险R计
def bo(j):
    I = np.flatnonzero(t % 14400 == 10800); I = I[I >= 3]; ho = np.array([h[i-3:i+1, j].max() for i in I]); lo = np.array([l[i-3:i+1, j].min() for i in I]); cl = c[I, j]; pc = np.r_[np.nan, cl[:-1]]; tr = np.maximum(ho - lo, np.maximum(abs(ho - pc), abs(lo - pc))); at = np.convolve(np.nan_to_num(tr), np.ones(14)/14)[:len(tr)]; w4 = {int(i): q for q, i in enumerate(I)}; T = []; p = None
    for i in range(int(I[75]), N):
        if p:
            d = p['d']; wr, bs = (l[i, j], h[i, j]) if d > 0 else (h[i, j], l[i, j])
            if (wr - p['st'])*d <= 0:
                x = o[i, j] if (o[i, j] - p['st'])*d < 0 else p['st']; g = sum(q*((x - e)*d - (x + e)*SIDE[j]) for e, q in p['legs']); T.append((p['i'], i, d, g/(3*p['R']), p['e'], x)); p = None
            else:
                if (bs - p['b'])*d > 0: p['b'] = bs
                while len(p['legs']) < 4 and (p['b'] - (p['e'] + d*len(p['legs'])*p['R']))*d >= 0: e = p['e'] + d*len(p['legs'])*p['R']; p['legs'].append((e, (3, 3, 2, 2)[len(p['legs'])])); s = e - d*p['R']; p['st'] = s if (s - p['st'])*d > 0 else p['st']
        if i in w4 and np.isfinite(lo[max(0, w4[i]-60):w4[i]+1]).all():
            q = w4[i]
            if p: s = p['b'] - p['d']*3*at[q]; p['st'] = s if (s - p['st'])*p['d'] > 0 else p['st']
            else:
                H_1, L_1 = ho[q-60:q].max(), lo[q-60:q].min(); d = 1 if cl[q] > H_1 else -1 if cl[q] < L_1 else 0
                if d: p = {'d': d, 'e': cl[q], 'R': 2*at[q], 'st': cl[q] - d*2*at[q], 'b': cl[q], 'legs': [(cl[q], 3)], 'i': i}
    return T, p
TB = []; OPEN = {}
for j in range(K):
    T_, p_ = bo(j); TB += [(a, b, j, d, g, e, x) for a, b, d, g, e, x in T_]
    if p_: OPEN[C[j]] = {'进场': dt.datetime.fromtimestamp(int(t[p_['i']]) + 3600, U).isoformat(), '方向': p_['d'], '价': float(p_['e']), '现在R': round(float((c[-1, j] - p_['e'])*p_['d']/p_['R']), 2)}
TB = np.array(TB); bt = t[TB[:, 0].astype(int)]; wk = lambda x: (x//604800).astype(int)
sm_ = lambda q: {'笔': int(len(q)), '平均R': round(float(q[:, 4].mean()), 3), '胜率': round(float((q[:, 4] > 0).mean()), 3), '中位R': round(float(np.median(q[:, 4])), 2)} if len(q) else {'笔': 0}
A0, A1 = ts(2021), ts(2025); pa, pb = (bt >= A0) & (bt < A1), bt >= A1
out['突破'] = {'全部 21-24': sm_(TB[pa]), '全部 25-26': sm_(TB[pb]), 'BTC 21-24': sm_(TB[pa & (TB[:, 2] == 0)]), 'BTC 25-26': sm_(TB[pb & (TB[:, 2] == 0)]), '多 25-26': sm_(TB[pb & (TB[:, 3] > 0)]), '空 25-26': sm_(TB[pb & (TB[:, 3] < 0)]), '未平仓': OPEN, '最近10天平仓': [[dt.datetime.fromtimestamp(int(t[int(q[0])]) + 3600, U).isoformat()[5:16], C[int(q[2])], int(q[3]), round(float(q[4]), 2)] for q in TB if t[int(q[1])] > t[-1] - 864000]}
def rk(x): return (rankdata(x) - .5)/len(x) - .5
def test(ii_, jj_, d, y, tt, B=4000):
    res = {}; W = wk(tt); cols = {}; gen = np.random.default_rng(2)
    for k, (x, sgn) in FEAT.items():
        z = x[ii_, jj_]*(d if sgn else 1); q = {}
        for lab, mk in (('21-24', (tt >= A0) & (tt < A1)), ('25-26', tt >= A1)):
            g = mk & np.isfinite(z)
            if g.sum() < 60 or np.nanstd(z[g]) < 1e-12: q[lab] = None; continue
            a, b = rk(z[g]), rk(y[g]); ic = float((a*b).mean()/(a.std()*b.std() + 1e-12)); q1, q2 = np.quantile(z[g], [1/3, 2/3]); q[lab] = {'相关': round(ic, 3), '低三分之一': round(float(y[g & (z <= q1)].mean()), 3), '中': round(float(y[g & (z > q1) & (z <= q2)].mean()), 3) if (g & (z > q1) & (z <= q2)).any() else None, '高三分之一': round(float(y[g & (z > q2)].mean()), 3) if (g & (z > q2)).any() else None}
        g = np.isfinite(z) & (tt >= A0)
        if g.sum() >= 120 and np.nanstd(z[g]) > 1e-12:
            a, b = rk(z[g]), rk(y[g]); u, inv = np.unique(W[g], return_inverse=True); s = np.bincount(inv, a*b); cols[k] = (dict(zip(u, s)), s.sum()/np.sqrt((s**2).sum() + 1e-18)); q['t'] = round(float(cols[k][1]), 2)
        res[k] = q
    uw = np.unique(W); M_ = np.array([[cols[k][0].get(w, 0.) for w in uw] for k in cols]); sg_ = gen.choice([-1., 1.], (B, len(uw))); mx = np.abs(sg_@M_.T/np.sqrt((M_**2).sum(1) + 1e-18)).max(1)
    for k in cols: res[k]['校正后p'] = round(float((mx >= abs(cols[k][1])).mean()), 3)
    return res

BASE0 = BASE.copy(); dn = np.sign(tr3[di]); gen = np.random.default_rng(5)
# 跳过规则有没有用:跳过组减保留组的平均成绩差,按周聚类;多条规则一起做校正(随机翻号)
def rules(RS, y, tt, a_, b_, B=5000):
    W = wk(tt); uw, inv = np.unique(W, return_inverse=True); res = {}; sc = []; nm = []
    for k, bad in RS.items():
        bad = bad.astype(bool); q = {}
        for lab, g in ((a_[0], a_[1]), (b_[0], b_[1])): q[lab] = {'跳过': [int((g & bad).sum()), round(float(y[g & bad].mean()), 3) if (g & bad).any() else None], '保留': [int((g & ~bad).sum()), round(float(y[g & ~bad].mean()), 3) if (g & ~bad).any() else None], '不过滤': round(float(y[g].mean()), 3)}
        g = a_[1] | b_[1]; n1, n0 = (g & bad).sum(), (g & ~bad).sum(); res[k] = q
        if n1 < 20 or n0 < 20: continue
        m1, m0 = y[g & bad].mean(), y[g & ~bad].mean(); u = np.where(g & bad, -(y - m1)/n1, np.where(g & ~bad, (y - m0)/n0, 0)); s = np.bincount(inv, u, len(uw)); se = np.sqrt((s**2).sum()); q['保留减跳过'] = round(float(m0 - m1), 3); q['t'] = round(float((m0 - m1)/se), 2); sc.append(s/se); nm.append(k)
    if sc:
        M_ = np.array(sc); mx = (gen.choice([-1., 1.], (B, len(uw)))@M_.T).max(1)
        for k in nm: res[k]['校正后p'] = round(float((mx >= res[k]['t']).mean()), 3)
    return res
# ---- 一、4小时信号:逐年样本外的每一笔,看急涨之后追不追
SG = []
for (yr_, a0, a1, sel, P, th) in S['PP']:
    i_, j_ = np.nonzero((np.abs(P) > th) & sel); fc = [-1]*K
    for i, j in zip(i_, j_):
        if i >= fc[j]: d = np.sign(P[i, j]); SG.append((i, j, d, (d*(Y[i, j] - G[i, j]) - 2*SIDE[j])*100, abs(P[i, j])/th)); fc[j] = i + H
SG = np.array(SG); si, sj, sd_ = SG[:, 0].astype(int), SG[:, 1].astype(int), SG[:, 2]; st = t[si]; sy = SG[:, 3]; cnt = {}
for i, d in zip(si, sd_): cnt[(i, d)] = cnt.get((i, d), 0) + 1
same = np.array([cnt[(i, d)] for i, d in zip(si, sd_)]); al = lambda x: np.broadcast_to(x, lc.shape)[si, sj]*sd_; b4 = col(nr(4)[:, 0]); s1_, s2_ = ('22-24', (st >= ts(2022)) & (st < ts(2025))), ('25-26', st >= ts(2025))
prev24 = np.zeros(len(SG)); out['4小时信号 同向/反向'] = {k: {l_: [int((g & q).sum()), round(float(sy[g & q].mean()), 3) if (g & q).any() else None] for l_, g in (s1_, s2_)} for k, q in (('顺着过去4小时', al(nr(4)) > 0), ('逆着过去4小时', al(nr(4)) <= 0), ('做多', sd_ > 0), ('做空', sd_ < 0))}
RS4 = {f'顺着4小时涨跌超过{q}倍波动': al(nr(4)) > q for q in (1, 2, 3)}; RS4.update({f'顺着BTC的4小时涨跌超过{q}倍波动': al(b4) > q for q in (1, 2, 3)}); RS4.update({f'同一小时同向信号≥{q}个': same >= q for q in (3, 5)})
RS4.update({'顺着24小时涨跌超过2倍波动': al(nr(24)) > 2, '逆着28天趋势': al(nr(672)) < 0, '主动买卖4小时在顺向最高三分之一': al(DIRF['主动买卖4小时']) > np.nanquantile(al(DIRF['主动买卖4小时'])[s1_[1]], 2/3), '散户多空比同向偏高': al(DIRF['散户多空比']) > 1, '资金费率24小时同向偏高': al(roll(fr, 24)) > np.nanquantile(al(roll(fr, 24))[s1_[1]], 2/3), 'Coinbase溢价4小时不支持': al(DIRF['Coinbase溢价4小时']) < 0, '成交量4小时放大超过2倍': np.broadcast_to(RAWF['成交量4小时/30天'], lc.shape)[si, sj] > math.log(2)})
out['4小时信号:跳过规则(每笔净%)'] = rules(RS4, sy, st, s1_, s2_); save(); print('4小时', len(SG), flush=True)
# ---- 二、突破:跳过规则(不截断的真实R)
ib, jb, db = TB[:, 0].astype(int), TB[:, 2].astype(int), TB[:, 3]; yb = TB[:, 4]; ba = lambda x: np.broadcast_to(x, lc.shape)[ib, jb]*db; br = lambda x: np.broadcast_to(x, lc.shape)[ib, jb]; r1p, r2p = ('21-24', pa), ('25-26', pb)
low = lambda z: z <= np.nanquantile(z[pa], 1/3); high = lambda z: z > np.nanquantile(z[pa], 2/3)
RB = {'逆着28天趋势': ba(nr(672)) < 0, '逆着14天趋势': ba(nr(336)) < 0, '逆着14天或28天': (ba(nr(336)) < 0) | (ba(nr(672)) < 0), '28天涨跌最低三分之一': low(ba(nr(672))), '14天涨跌最低三分之一': low(ba(nr(336))), '成交量24小时最低三分之一': low(br(RAWF['成交量24小时/30天'])), '成交量4小时最低三分之一': low(br(RAWF['成交量4小时/30天'])), '持仓量24小时增幅最低三分之一': low(br(RAWF['持仓量24小时增幅'])), '散户多空比同向最高三分之一': high(ba(DIRF['散户多空比'])), 'Coinbase溢价4小时最低三分之一': low(ba(DIRF['Coinbase溢价4小时'])), '周末': br(RAWF['周末']) > 0, '3天追高最高三分之一': high(ba(nr(72)))}
out['突破:跳过规则(R)'] = rules(RB, yb, bt, r1p, r2p); bB = jb == 0; out['突破:只看BTC'] = {k: {lab: {'跳过': [int((g & bB & q).sum()), round(float(yb[g & bB & q].mean()), 2) if (g & bB & q).any() else None], '保留': [int((g & bB & ~q).sum()), round(float(yb[g & bB & ~q].mean()), 2) if (g & bB & ~q).any() else None]} for lab, g in (r1p, r2p)} for k, q in RB.items()}
if not SYN:
    i0 = int((ts(2026, 12, 25) + 12*3600 - int(t[0]))//3600) - 1; out['12-25进场落在哪一档'] = {}
    for k, (x, sgn) in FEAT.items():
        z = x[ib, jb]*(db if sgn else 1); z = z[(jb == 0) & np.isfinite(z)]; a = x[i0, 0]; out['12-25进场落在哪一档'][k] = [None if not np.isfinite(a) else round(float(a), 3), None if not np.isfinite(a) or not len(z) else int((z <= a).mean()*100)]
# 突破进场后前17小时的样子:浮亏到-0.69R的,最后怎样
def mfe(i, j, d, e, R_): return None
save(); print('突破', flush=True)
# ---- 三、顺势:反手有多少是"旧价格滚出窗口"造成的;换成更平滑的判断
sgn_ = lambda x: np.sign(np.nan_to_num(x)); z0 = np.nan_to_num(size[di])/K*np.where(fine[di], 1, 0); L1 = lc; vt = {}
dd7 = sum(sgn_(lc - lag(lc, 24*n)) for n in range(7, 29))/22; vt['7到28天逐天表决'] = pnl(dd7[di]*z0)
sb = lambda n: lc - lag(roll(lc, 72), 24*n - 36); vt['起点价用3天均价'] = pnl(((sgn_(sb(7)) + sgn_(sb(14)) + sgn_(sb(28)))/3)[di]*z0)
ma = lambda n: lc - roll(lc, 24*n); vt['改看7/14/28天均线上下'] = pnl(((sgn_(ma(7)) + sgn_(ma(14)) + sgn_(ma(28)))/3)[di]*z0)
Lz = DIRF['散户多空比']
for w_ in (480, 720, 1440):
    zz = zs(LS, w_)
    for lg_ in (0, 24, 32, 48):
        if w_ != 720 and lg_ != 32: continue
        z = (lag(zz, lg_) if lg_ else zz)[di]*dn
        for q_ in ((.5, 1.) if (w_, lg_) == (720, 32) else (.5,)): vt[f'散户同向偏多减半 {w_//24}天窗口 晚{lg_}小时 门槛{q_}'] = pnl(BASE0*np.where(z > q_, .5, 1.))
zz32 = lag(zs(LS, 720), 32)[di]*dn; vt['目标波动'] = pnl(BASE0*kv0[:, None]); vt['目标波动+散户(晚32小时,0.5)'] = pnl(BASE0*kv0[:, None]*np.where(zz32 > .5, .5, 1.))
T0_, p1_, pA_ = maxt(list(vt.values())); fd2 = lambda z: {y_: round(float(z[(dd_ >= ts(y_)) & (dd_ < ts(y_+1))].sum()*100), 1) for y_ in range(2021, 2027)}
out['顺势:改法'] = {k: {**two(z), '逐年%': fd2(z), 't': round(float(a), 2), '单独p': round(float(b), 3), '校正后p': round(float(q), 3)} for (k, z), a, b, q in zip(vt.items(), T0_, p1_, pA_)}; out['顺势:现在'] = {**two(Zb), '逐年%': fd2(Zb)}
D14 = lc - lag(lc, 336); s14 = np.sign(D14[di]); fl = np.zeros_like(s14, bool); fl[1:] = (s14[1:] != s14[:-1]) & np.isfinite(D14[di][1:]) & np.isfinite(D14[di][:-1]); new = np.abs(R[24][di]); old = np.abs(lag(lc, 336)[di] - lag(lc, 360)[di]); g = fl & np.isfinite(new) & np.isfinite(old); out['14天方向反手里,旧价格滚出的作用更大的占比'] = round(float((old[g] > new[g]).mean()), 2)
if not SYN:
    for a, b in ((23, 24), (24, 25)): i, k = [int((ts(2026, 12, q) - int(t[0]))//3600) - 1 for q in (a, b)]; out[f'12-{a}到12-{b} 14天涨跌的变化拆分%'] = {C[j]: {'新价格': round(float((lc[k, j] - lc[i, j])*100), 1), '旧价格滚出': round(float(-(lc[k-336, j] - lc[i-336, j])*100), 1)} for j in (0, 2, 3, 5, 10)}
    g = (dd_ >= ts(2026, 12, 19)); out['本周(12-19起)各改法合计%'] = {k: round(float(z[g].sum()*100), 2) for k, z in {'现在': Zb, **vt}.items()}
save(); print(json.dumps(out, ensure_ascii=False)[:200])
