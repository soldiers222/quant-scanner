"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/candle.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/candle.json' if SYN else 'data/candle.json', 'w'), ensure_ascii=False, indent=1, default=str)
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

roll, lag, ext, get, load_rows = S['roll'], S['lag'], S['ext'], S['get'], S['rows']; v, tb, fr = L['v'], L['tb'], L['fr']; one = np.ones((1, K)); gen = np.random.default_rng(5)
nr = lambda n: R[n]/sg/math.sqrt(n); col = lambda a: a[:, None]*one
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
SG = []
for (yr_, a0, a1, sel, P, th) in S['PP']:
    i_, j_ = np.nonzero((np.abs(P) > th) & sel); fc = [-1]*K
    for i, j in zip(i_, j_):
        if i >= fc[j]: d = np.sign(P[i, j]); SG.append((i, j, d, (d*(Y[i, j] - G[i, j]) - 2*SIDE[j])*100, abs(P[i, j])/th)); fc[j] = i + H
SG = np.array(SG); si, sj, sd_ = SG[:, 0].astype(int), SG[:, 1].astype(int), SG[:, 2]; st = t[si]; sy = SG[:, 3]; cnt = {}
for i, d in zip(si, sd_): cnt[(i, d)] = cnt.get((i, d), 0) + 1
same = np.array([cnt[(i, d)] for i, d in zip(si, sd_)]); al = lambda x: np.broadcast_to(x, lc.shape)[si, sj]*sd_; s1_, s2_ = ('22-24', (st >= ts(2022)) & (st < ts(2025))), ('25-26', st >= ts(2025))

SGN = np.sign; dn = SGN(tr3[di]); A0, A1 = ts(2021), ts(2025)
# ---- 蜡烛图:+1 看涨,-1 看跌。形态都要求前面有相反的走势(反转类);加密货币没有跳空,刺透/乌云/星线按"收盘相接"的写法
def bars(n):                                         # 小时线合成 n 小时K线,返回 收盘所在的小时下标 和 OHLC
    I = np.flatnonzero((t + 3600) % (n*3600) == 0); I = I[I >= n - 1]; hh = np.stack([h[I - q] for q in range(n)]); ll = np.stack([l[I - q] for q in range(n)]); return I, o[I - n + 1], hh.max(0), ll.min(0), c[I]
def pats(O, H_1, L_1, C_1):
    p = lambda x, k=1: np.vstack([np.full((k, x.shape[1]), np.nan), x[:-k]]); bd = C_1 - O; B = abs(bd); rg = np.maximum(H_1 - L_1, 1e-12); up = H_1 - np.maximum(O, C_1); dw = np.minimum(O, C_1) - L_1; ab = roll(B, 14); at = roll(rg, 14); tr_ = lambda k: SGN(p(C_1, k) - p(C_1, k + 5)); T1, T2, T0_ = tr_(1), tr_(2), SGN(C_1 - p(C_1, 5)); d = SGN(bd); d1, d2 = p(d), p(d, 2); B1, B2 = p(B), p(B, 2); O1, C1_ = p(O), p(C_1); mid1 = (O1 + C1_)/2; mid2 = (p(O, 2) + p(C_1, 2))/2; w = lambda q, s_: np.where(q, s_, 0.)
    P = {}; hi, lo = np.maximum(O, C_1), np.minimum(O, C_1); hi1, lo1 = p(hi), p(lo)
    P['吞没'] = w((d == -d1) & (hi >= hi1) & (lo <= lo1) & (B > B1*1.05) & (B > .5*ab) & (T1 == -d), d)
    P['锤子/流星'] = w((dw >= 2*B) & (up <= .15*rg) & (B > .03*rg) & (rg > .7*at) & (T1 < 0), 1.) + w((up >= 2*B) & (dw <= .15*rg) & (B > .03*rg) & (rg > .7*at) & (T1 > 0), -1.)
    P['倒锤/上吊'] = w((up >= 2*B) & (dw <= .15*rg) & (B > .03*rg) & (rg > .7*at) & (T1 < 0), 1.) + w((dw >= 2*B) & (up <= .15*rg) & (B > .03*rg) & (rg > .7*at) & (T1 > 0), -1.)
    P['孕线'] = w((d == -d1) & (hi <= hi1) & (lo >= lo1) & (B < .5*B1) & (B1 > ab) & (T1 == d1), -d1)
    P['刺透/乌云'] = w((d == -d1) & (B1 > ab) & ((C_1 - mid1)*d > 0) & ((C_1 - O1)*d < 0) & (T1 == d1), d)
    P['启明星/黄昏星'] = w((d2 == -d) & (B2 > ab) & (B1 < .4*B2) & (B > .6*ab) & ((C_1 - mid2)*d > 0) & (T2 == d2), d)
    P['红三兵/三乌鸦'] = w((d == d1) & (d1 == d2) & (np.minimum(np.minimum(B, B1), B2) > .6*ab) & (B/rg > .5) & (p(B/rg) > .5) & (p(B/rg, 2) > .5), d)
    P['十字星'] = w((B < .08*rg) & (rg > .7*at) & (T1 != 0), -T1)
    P['镊子顶底'] = w((d == 1) & (d1 == -1) & (abs(L_1 - p(L_1)) < .05*at) & (T1 < 0), 1.) + w((d == -1) & (d1 == 1) & (abs(H_1 - p(H_1)) < .05*at) & (T1 > 0), -1.)
    P['大阳/大阴'] = w((B > .85*rg) & (B > 2*ab), d)
    P['反转合计'] = np.clip(sum(P[k] for k in ('吞没', '锤子/流星', '孕线', '刺透/乌云', '启明星/黄昏星', '镊子顶底')), -1, 1); return P
def ema(x, a, w=0):
    e = np.full(x.shape[1], np.nan); r = np.full(x.shape, np.nan)
    for i in range(len(x)): g = np.isfinite(x[i]); e = np.where(g, np.where(np.isfinite(e), e + a*(np.nan_to_num(x[i]) - np.nan_to_num(e)), x[i]), e); r[i] = np.where(g, e, np.nan)
    return r
def ind(H_1, L_1, C_1):
    dC = np.vstack([np.full((1, C_1.shape[1]), np.nan), np.diff(C_1, axis=0)]); u, w = ema(np.maximum(dC, 0), 1/14), ema(np.maximum(-dC, 0), 1/14); rsi = 100*u/np.maximum(u + w, 1e-12); mac = ema(C_1, 2/13) - ema(C_1, 2/27); hist = mac - ema(mac, .2); at = ema(H_1 - L_1, 1/14)
    lo9, hi9 = ext(L_1, 9, np.min), ext(H_1, 9, np.max); k = ema(100*(C_1 - lo9)/np.maximum(hi9 - lo9, 1e-12), 1/3); dd = ema(k, 1/3); mu = roll(C_1, 20); sd = np.sqrt(np.maximum(roll(C_1**2, 20) - mu**2, 1e-18)); return {'RSI': rsi, 'MACD线': mac/at, 'MACD柱': hist/at, 'KDJ的J': 3*k - 2*dd, '布林位置': (C_1 - mu)/(2*sd)}
TF = {}
for nm, n in (('1小时', 1), ('4小时', 4), ('日线', 24)): I, O, H_1, L_1, C_1 = bars(n); TF[nm] = (n, I, O, H_1, L_1, C_1, pats(O, H_1, L_1, C_1), ind(H_1, L_1, C_1))
def asof(I, x): r = np.full((N, x.shape[1]), np.nan); k = np.searchsorted(I, np.arange(N), 'right') - 1; g = k >= 0; r[g] = x[k[g]]; return r
last = lambda x, k: sum(np.vstack([np.zeros((q, x.shape[1])), x[:len(x) - q]])*(1 if q == 0 else 1) for q in range(k))       # 最近k根合计
# ---- 一、形态和指标单独做进场信号:下一根开盘进,持有固定时间
def ev(items, B=4000):
    res = {}; cols = []; nm = []
    for k, tt, y, cost in items:
        g = np.isfinite(y) & (tt >= A0); tt, y, cost = tt[g], y[g], cost[g]; q = {}
        for lab, e in (('21-24', tt < A1), ('25-26', tt >= A1)): q[lab] = {'次': int(e.sum()), '平均bp': round(float(y[e].mean()*1e4), 1), '扣费后': round(float((y - cost)[e].mean()*1e4), 1), '对的比例': round(float((y[e] > 0).mean()), 3)} if e.sum() >= 20 else {'次': int(e.sum())}
        res[k] = q
        if len(y) >= 60: W = (tt//604800).astype(int); cols.append(dict(zip(*[a.tolist() for a in (np.unique(W), np.bincount(np.unique(W, return_inverse=True)[1], y))]))); nm.append(k)
    uw = sorted(set().union(*cols)); M_ = np.array([[q.get(w, 0.) for w in uw] for q in cols]); se = np.sqrt((M_**2).sum(1)); T_ = M_.sum(1)/se; mx = np.abs(gen.choice([-1., 1.], (B, len(uw)))@M_.T/se).max(1)
    for k, x in zip(nm, T_): res[k]['t'] = round(float(x), 2); res[k]['校正后p'] = round(float((mx >= abs(x)).mean()), 3)
    return res
IT = []
def add(nm, tt, op, P, hold, Cst):                       # P: 信号(在K线收盘时已知);op: 每根开盘价
    f = np.full(op.shape, np.nan); f[:len(op) - hold - 1] = np.log(op[hold + 1:]/op[1:len(op) - hold]); mu = np.nanmean(np.where((tt >= A0)[:, None], f, np.nan), 0)
    for k, s_ in P.items(): i_, j_ = np.nonzero(np.nan_to_num(s_)); IT.append((f'{nm} {k}', tt[i_], s_[i_, j_]*(f[i_, j_] - mu[j_]), 2*Cst[j_]))
def cross(I_): r = I_['RSI']; pr = np.vstack([r[:1]*np.nan, r[:-1]]); hs = I_['MACD柱']; ph = np.vstack([hs[:1]*np.nan, hs[:-1]]); j9 = I_['KDJ的J']; pj = np.vstack([j9[:1]*np.nan, j9[:-1]]); b_ = I_['布林位置']; pb_ = np.vstack([b_[:1]*np.nan, b_[:-1]]); return {'RSI超买超卖回归': np.where((pr < 30) & (r >= 30), 1., 0) - np.where((pr > 70) & (r <= 70), 1., 0), 'MACD金叉死叉': np.where((ph <= 0) & (hs > 0), 1., 0) - np.where((ph >= 0) & (hs < 0), 1., 0), 'KDJ超买超卖回归': np.where((pj < 0) & (j9 >= 0), 1., 0) - np.where((pj > 100) & (j9 <= 100), 1., 0), '布林轨外回归': np.where((pb_ < -1) & (b_ >= -1), 1., 0) - np.where((pb_ > 1) & (b_ <= 1), 1., 0)}
for nm, hold in (('1小时', 4), ('4小时', 6), ('日线', 3)): n, I, O, H_1, L_1, C_1, P_, I_ = TF[nm]; add(nm, t[I].astype(float) + 3600, O, {**P_, **cross(I_)}, hold, SIDE)
# 15分钟:只用 BTC ETH SOL
def m15(s_):
    now = dt.datetime.now(U); q = [f'https://data.binance.vision/data/spot/monthly/klines/{s_}USDT/15m/{s_}USDT-15m-{y}-{m_:02d}.zip' for y in range(2021, now.year + 1) for m_ in range(1, 13) if (y, m_) < (now.year, now.month)]; a = {}
    with ThreadPoolExecutor(12) as p: Z_ = list(p.map(get, q))
    for r in (r for x in Z_ if x for r in load_rows(x)): k = int(r[0]); a[k//1000 if k < 1e14 else k//10**6] = [float(r[q_]) for q_ in (1, 2, 3, 4)]
    e = ts(now.year, now.month)*1000
    while True:
        b = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol={s_}USDT&interval=15m&limit=1000&startTime={e}') or b'[]')
        for r in b[:-1] if len(b) < 1000 else b: a[int(r[0])//1000] = [float(r[q_]) for q_ in (1, 2, 3, 4)]
        if len(b) < 1000: return a
        e = int(b[-1][0]) + 900000
if SYN: g_ = np.random.default_rng(4); T15 = ts(2021) + np.arange(150000)*900; c15 = 100*np.exp(np.cumsum(g_.normal(0, .002, (150000, 3)), 0)); o15 = np.vstack([c15[:1], c15[:-1]]); w15 = abs(g_.normal(0, .001, (2, 150000, 3))); h15, l15 = np.maximum(o15, c15)*(1 + w15[0]), np.minimum(o15, c15)*(1 - w15[1])
else:
    Q = [m15(s_) for s_ in ('BTC', 'ETH', 'SOL')]; T15 = np.arange(ts(2021), max(Q[0]) + 900, 900); a15 = np.full((len(T15), 3, 4), np.nan)
    for j, q in enumerate(Q):
        for k, x in q.items(): a15[(k - ts(2021))//900, j] = x
    o15, h15, l15, c15 = [a15[:, :, q] for q in range(4)]
P15, I15 = pats(o15, h15, l15, c15), ind(h15, l15, c15); add('15分钟', T15.astype(float) + 900, o15, {**P15, **cross(I15)}, 16, SIDE[[0, 1, 2]]); out['一、单独做信号(持有:15分→4小时,1小时→4小时,4小时→24小时,日线→3天;已减去平均涨跌)'] = ev(IT); save(); print('单独', len(IT), flush=True)
# ---- 二、当过滤:进场方向和蜡烛图/指标相反就不做
a_of = {nm: {**{k: asof(x[1], y) for k, y in {'反1': x[6]['反转合计'], '反3': np.clip(last(x[6]['反转合计'], 3), -1, 1), '吞3': np.clip(last(x[6]['吞没'], 3), -1, 1), '大1': x[6]['大阳/大阴']}.items()}, **{k: asof(x[1], y) for k, y in x[7].items()}} for nm, x in TF.items()}
def fam(ii_, jj_, d): g = lambda nm, k: a_of[nm][k][ii_, jj_]*d; q = lambda nm, k, mid=0: (a_of[nm][k][ii_, jj_] - mid)*d; return {'1小时反转形态相反(近3根)': g('1小时', '反3') < 0, '4小时反转形态相反(当根)': g('4小时', '反1') < 0, '4小时反转形态相反(近3根)': g('4小时', '反3') < 0, '4小时吞没相反(近3根)': g('4小时', '吞3') < 0, '日线反转形态相反(当根)': g('日线', '反1') < 0, '日线反转形态相反(近3根)': g('日线', '反3') < 0, 'RSI 1小时同向过热(>70)': q('1小时', 'RSI', 50) > 20, 'RSI 4小时同向过热(>70)': q('4小时', 'RSI', 50) > 20, 'RSI 日线同向过热(>70)': q('日线', 'RSI', 50) > 20, 'RSI 日线不在同侧(50)': q('日线', 'RSI', 50) < 0, 'MACD柱 4小时相反': g('4小时', 'MACD柱') < 0, 'MACD柱 日线相反': g('日线', 'MACD柱') < 0, 'MACD线 日线相反': g('日线', 'MACD线') < 0, 'KDJ 4小时同向过热': q('4小时', 'KDJ的J', 50) > 50, '布林 日线同向出轨': g('日线', '布林位置') > 1}
ib, jb, db = TB[:, 0].astype(int), TB[:, 2].astype(int), TB[:, 3]; yb = TB[:, 4]; FB = fam(ib, jb, db); FS = fam(si, sj, sd_); r1p, r2p = ('21-24', pa), ('25-26', pb)
vol1 = sg[di]*math.sqrt(24); gi, gj = np.nonzero((np.abs(dn) > 0) & fine[di] & np.isfinite(vol1) & (np.abs(yy) > 0)); yt = dn[gi, gj]*(yy - fd)[gi, gj]*100; tt_ = t[di[gi]]; FT = fam(di[gi], gj, dn[gi, gj]); r1t, r2t = ('21-24', (tt_ >= A0) & (tt_ < A1)), ('25-26', tt_ >= A1)
out['二、过滤 突破(R)'] = rules(FB, yb, bt, r1p, r2p); out['二、过滤 4小时信号(净%)'] = rules(FS, sy, st, s1_, s2_); out['二、过滤 顺势每天每币(%)'] = rules(FT, yt, tt_, r1t, r2t)
bB = jb == 0; out['二、过滤 突破只看BTC(R)'] = {k: {lab: [[int((g & bB & q).sum()), round(float(yb[g & bB & q].mean()), 2) if (g & bB & q).any() else None], [int((g & bB & ~q).sum()), round(float(yb[g & bB & ~q].mean()), 2)]] for lab, g in (r1p, r2p)} for k, q in FB.items()}
# ---- 三、检验"做错方向时K线信号刚好相反":亏的单和赚的单里,信号相反的比例
def opp(Fm, y, g): return {k: {'亏的单里相反%': round(float(q[g & (y < 0)].mean()*100), 1), '赚的单里相反%': round(float(q[g & (y > 0)].mean()*100), 1)} for k, q in Fm.items() if '形态相反' in k or '吞没' in k or 'MACD' in k}
out['三、做错时信号相反吗'] = {'突破': opp(FB, yb, bt >= A0), '4小时信号': opp(FS, sy, st >= ts(2022)), '顺势': opp(FT, yt, tt_ >= A0)}; save(); print('过滤', flush=True)
# ---- 四、放进4小时模型重新训练:逐年样本外
def shape(x): n, I, O, H_1, L_1, C_1, P_, _ = x; rg = np.maximum(H_1 - L_1, 1e-12); return [asof(I, q) for q in ((C_1 - O)/rg, (H_1 - np.maximum(O, C_1) - (np.minimum(O, C_1) - L_1))/rg, np.log(rg/roll(rg, 14)), np.nan_to_num(np.clip(sum(P_[k] for k in ('吞没', '锤子/流星', '孕线', '刺透/乌云', '启明星/黄昏星', '镊子顶底')), -2, 2)), np.nan_to_num(P_['红三兵/三乌鸦'] + P_['大阳/大阴']))]
XC = [q for x in TF.values() for q in shape(x)]; XI = [a_of[nm][k]/(1 if k != 'KDJ的J' else 50) if k != 'RSI' else (a_of[nm][k] - 50)/20 for nm in TF for k in ('RSI', 'MACD线', 'MACD柱', 'KDJ的J', '布林位置')]
HGB = S['HGB']; ii_ = np.arange(N); SETS = {'现有25个输入': [], '+蜡烛图': XC, '+RSI/MACD/KDJ/布林': XI, '+两者': XC + XI}; XS = {k: np.concatenate([X, np.nan_to_num(np.clip(np.stack(q, 2), -8, 8)).astype('f4')], 2) if q else X for k, q in SETS.items()}; res = {}; WIC = {}; TR = {}
for k, Xq in XS.items():
    PQ = []; ic = {}
    for y in range(2022, 2027):
        a0, a1 = ts(y), min(ts(y + 1), int(t[-1])); tr = ok & ((t < a0 - (H + 1)*3600) & (ii_ % 3 == 0))[:, None]; Xt, z_ = Xq[tr], Z[tr]; mu, sd = Xt.mean(0).astype('f8'), Xt.std(0).astype('f8') + 1e-6; Q = np.c_[(Xt - mu)/sd, np.ones(len(Xt))]; b = np.linalg.solve(Q.T@Q + np.eye(Q.shape[1])*len(Q)*3e-3, Q.T@z_); m_ = HGB(max_iter=80, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=1500, l2_regularization=30, random_state=0).fit(Xt, z_); fl = lambda q: np.c_[(q - mu)/sd, np.ones(len(q))]@b; p1, p2 = fl(Xt), m_.predict(Xt); s1x, s2x = p1.std(), p2.std(); th = float(np.quantile(np.abs(p1/s1x + p2/s2x)/2, .98)); sel = ok & ((t >= a0) & (t < a1))[:, None]; P = np.zeros(lc.shape); P[sel] = (fl(Xq[sel])/s1x + m_.predict(Xq[sel])/s2x)/2
        rx, ry = rankdata(P[sel]), rankdata(Z[sel]); ic[y] = round(float(np.corrcoef(rx, ry)[0, 1]), 4); i_, j_ = np.nonzero(sel); u, iv = np.unique(t[i_]//604800, return_inverse=True); a_, b_ = (rx - rx.mean())/rx.std(), (ry - ry.mean())/ry.std(); [WIC.setdefault(k, {}).__setitem__(int(w), x) for w, x in zip(u, np.bincount(iv, a_*b_)/len(rx))]
        i_, j_ = np.nonzero((np.abs(P) > th) & sel); fc = [-1]*K
        for i, j in zip(i_, j_):
            if i >= fc[j]: d = np.sign(P[i, j]); PQ.append((t[i], d*(Y[i, j] - G[i, j]) - 2*SIDE[j])); fc[j] = i + H
    PQ = np.array(PQ); q = lambda a, b: {'笔': int(((PQ[:, 0] >= a) & (PQ[:, 0] < b)).sum()), '每笔净bp': round(float(PQ[(PQ[:, 0] >= a) & (PQ[:, 0] < b), 1].mean()*1e4), 1), '胜率': round(float((PQ[(PQ[:, 0] >= a) & (PQ[:, 0] < b), 1] > 0).mean()), 3), '合计%(每币1/11)': round(float(PQ[(PQ[:, 0] >= a) & (PQ[:, 0] < b), 1].sum()/K*100), 1)}; res[k] = {'输入个数': Xq.shape[2], '22-24': q(ts(2022), A1), '25-26': q(A1, 9e12), '逐年排序相关': ic}
    if k != '现有25个输入': w = sorted(WIC[k]); df = np.array([WIC[k][x] - WIC['现有25个输入'][x] for x in w]); res[k]['比现有多的预测力 t'] = {'22-26': round(float(df.sum()/np.sqrt(((df - df.mean())**2).sum())), 2), '25-26': round(float((e := df[np.array(w)*604800 >= A1]).sum()/np.sqrt(((e - e.mean())**2).sum())), 2)}
    print(k, res[k], flush=True)
out['四、放进4小时模型重训'] = res; save()
# ---- 五、整套换成经典指标,和顺势比(每天调仓,同样的仓位和费用)
D1, D4 = a_of['日线'], a_of['4小时']; w0 = np.nan_to_num(size[di])/K*np.where(fine[di], 1, 0); sv = {}
hold_ = lambda e, x: (lambda s_: [s_.__setitem__(i, np.where(e[i] != 0, e[i], np.where(x[i], 0, s_[i-1]))) for i in range(1, len(s_))] and s_)(np.zeros_like(w0)); r_ = np.nan_to_num(D1['RSI'][di], nan=50.)
sv['日线MACD线正负'] = pnl(SGN(np.nan_to_num(D1['MACD线'][di]))*w0); sv['日线MACD柱正负'] = pnl(SGN(np.nan_to_num(D1['MACD柱'][di]))*w0); sv['日线RSI在50哪侧'] = pnl(SGN(r_ - 50)*w0); sv['日线RSI超买做空超卖做多'] = pnl(hold_(np.where(r_ < 30, 1., np.where(r_ > 70, -1., 0)), abs(r_ - 50) < 5)*w0); sv['蜡烛图日线反转,持有3天'] = pnl(np.nan_to_num(a_of['日线']['反3'][di])*w0)
b0 = BASE; sv['顺势 反向日线形态时减半'] = pnl(b0*np.where(np.nan_to_num(D1['反3'][di])*dn < 0, .5, 1)); sv['顺势 MACD柱相反时减半'] = pnl(b0*np.where(np.nan_to_num(D1['MACD柱'][di])*dn < 0, .5, 1)); sv['顺势 RSI过热时减半'] = pnl(b0*np.where((r_ - 50)*dn > 20, .5, 1))
T0x, p1x, pAx = maxt(list(sv.values())); out['五、整套换成经典指标'] = {'顺势(现在)': {**two(Zb), '逐年%': yr(Zb)}, **{k: {**two(z), '逐年%': yr(z), '与顺势相关': round(float(np.corrcoef(z[m], Zb[m])[0, 1]), 2), 't': round(float(a), 2), '校正后p': round(float(q), 3)} for (k, z), a, q in zip(sv.items(), T0x, pAx)}}; save()
# ---- 12月 BTC 每根K线收盘时的形态和指标(公开行情,供人工对照)
def dump(T_, n, P_, I_, op, cl, j): g = T_ >= ts(2026, 12, 8); return [[int(T_[i]) + n, round(float(cl[i, j]), 1), {k: int(x[i, j]) for k, x in P_.items() if x[i, j]}, [round(float(x[i, j]), 2) for x in I_.values()]] for i in np.flatnonzero(g)]
if not SYN: json.dump({'列': ['收盘时刻', '收盘价', '形态', list(I15)], '15分钟': dump(T15, 900, P15, I15, o15, c15, 0), **{nm: dump(t[x[1]] - (x[0] - 1)*3600, x[0]*3600, x[6], x[7], x[2], x[5], 0) for nm, x in TF.items()}, 'SOL 15分钟': [x for x in dump(T15, 900, P15, I15, o15, c15, 2) if ts(2026, 12, 15) < x[0] < ts(2026, 12, 17)]}, open('data/candle-dec.json', 'w'), ensure_ascii=False, default=float)
print(json.dumps(out, ensure_ascii=False)[:150])
