"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/reverse.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/reverse.json' if SYN else 'data/reverse.json', 'w'), ensure_ascii=False, indent=1, default=str)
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

# 反着做:毛收益取反,手续费滑点照付,资金费率反向。net原 = 毛 - 成本,所以 net反 = -毛 - 成本
W_ = lambda x: (x//604800).astype(int)
def desc(y, tt, per_, unit=1):
    q = {}
    for lab, a, b in per_:
        z = y[(tt >= a) & (tt < b)]
        if len(z) < 5: q[lab] = {'笔': len(z)}; continue
        w, l_ = z[z > 0], z[z <= 0]; q[lab] = {'笔': len(z), '胜率%': round(len(w)/len(z)*100, 1), '每笔': round(float(z.mean()*unit), 3), '平均赚': round(float(w.mean()*unit), 2) if len(w) else 0, '平均亏': round(float(l_.mean()*unit), 2) if len(l_) else 0, '最差': round(float(z.min()*unit), 2)}
    return q
now_ = float(t[-1]); PB = (('21-24', A0, A1), ('25-26', A1, 9e12), ('最近90天', now_ - 90*86400, 9e12)); PS4 = (('22-24', ts(2022), A1), ('25-26', A1, 9e12), ('最近90天', now_ - 90*86400, 9e12))
# 一、4小时信号
cst = 2*SIDE[sj]*100; net = sy; rev = -(net + cst) - cst; r4 = {'正着做': desc(net, st, PS4), '反着做': desc(rev, st, PS4), '平均成本%': round(float(cst.mean()), 3)}
d28 = np.nan_to_num(R[672][si, sj])*sd_; SUB4 = {'反着做:只反逆28天趋势的': d28 < 0, '反着做:只反顺28天趋势的': d28 > 0, '反着做:只反做多信号': sd_ > 0, '反着做:只反做空信号': sd_ < 0, '反着做:只反顺着急涨急跌(4小时>2倍波动)的': np.broadcast_to(nr(4), lc.shape)[si, sj]*sd_ > 2, '反着做:只反最强的三分之一': SG[:, 4] > np.quantile(SG[:, 4], 2/3)}
for k, g in SUB4.items(): r4[k] = desc(rev[g], st[g], PS4)
out['一、4小时信号(每笔%)'] = r4
# 二、突破:镜像(同进同出、方向相反);另做真正的逆势单:反向进场,止损2倍ATR,止盈1R/2R或满10天
e_, x_, d_, jj = TB[:, 5], TB[:, 6], TB[:, 3], TB[:, 2].astype(int); ii = TB[:, 0].astype(int); i2 = TB[:, 1].astype(int)
one_ = lambda j, i, d, tp, dys=10: None
def atr4(j): I = np.flatnonzero(t % 14400 == 10800); I = I[I >= 3]; ho = np.array([h[i-3:i+1, j].max() for i in I]); lo_ = np.array([l[i-3:i+1, j].min() for i in I]); cl = c[I, j]; pc = np.r_[np.nan, cl[:-1]]; tr = np.maximum(ho - lo_, np.maximum(abs(ho - pc), abs(lo_ - pc))); return dict(zip(I.tolist(), np.convolve(np.nan_to_num(tr), np.ones(14)/14)[:len(tr)]))
AT = [atr4(j) for j in range(K)]; Rr = np.array([2*AT[j][i]/e for i, j, e in zip(ii, jj, e_)]); g1 = (x_/e_ - 1)*d_; f1 = np.array([(F[b + 1, j] - F[a + 1, j])*d for a, b, j, d in zip(ii, i2, jj, d_)]); c2 = 2*SIDE[jj]
def fade(tp):
    r = np.zeros(len(TB))
    for q, (i, j, d, e, rr) in enumerate(zip(ii, jj, -d_, e_, Rr)):
        sl, tg, z = e*(1 - d*rr), e*(1 + d*rr*tp), None
        for k in range(i + 1, min(i + 241, N)):
            wr, bs = (l[k, j], h[k, j]) if d > 0 else (h[k, j], l[k, j])
            if (wr - sl)*d <= 0: z = (o[k, j] if (o[k, j] - sl)*d < 0 else sl); break
            if (bs - tg)*d >= 0: z = tg; break
        if z is None: k = min(i + 240, N - 1); z = c[k, j]
        r[q] = ((z/e - 1)*d - c2[q] - (F[min(k + 1, N), j] - F[i + 1, j])*d)/rr
    return r
FD1, FD2 = fade(1.), fade(2.); BR = {'正着做(单仓,不加仓)': (g1 - c2 - f1)/Rr, '正着做(按线上规则加仓)': TB[:, 4], '反着做:完全镜像': (-g1 - c2 + f1)/Rr, '反着做:逆势单 止盈1R': FD1, '反着做:逆势单 止盈2R': FD2}; b28 = np.nan_to_num(R[672][ii, jj])*d_
C1 = c[:, :]; rs1 = None
def rsi1(): dC = np.vstack([np.full((1, K), np.nan), np.diff(c, axis=0)]); up, dw = np.zeros((N, K)), np.zeros((N, K)); u = np.zeros(K); w = np.zeros(K); D0 = np.nan_to_num(dC); [(u.__iadd__((np.maximum(D0[i], 0) - u)/14), w.__iadd__((np.maximum(-D0[i], 0) - w)/14), up.__setitem__(i, u), dw.__setitem__(i, w)) for i in range(N)]; return 100*up/np.maximum(up + dw, 1e-12)
q1 = (rsi1()[ii, jj] - 50)*d_; SUBB = {'反着做 止盈1R:只反逆28天趋势的': (FD1, b28 < 0), '反着做 止盈2R:只反逆28天趋势的': (FD2, b28 < 0), '反着做 止盈1R:只反RSI不够强的': (FD1, q1 < 20), '反着做 止盈2R:只反RSI不够强的': (FD2, q1 < 20), '反着做 止盈2R:逆趋势且RSI不够强': (FD2, (b28 < 0) & (q1 < 20))}
rb = {k: desc(y, bt, PB) for k, y in BR.items()}; rb.update({k: desc(y[g], bt[g], PB) for k, (y, g) in SUBB.items()}); out['二、突破 11个币(每笔R)'] = rb; bB = jj == 0; out['二、突破 只看BTC(每笔R)'] = {k: desc(y[bB], bt[bB], PB) for k, y in BR.items()}
# 三、顺势:一段=同方向从建仓到反手;另给整本账反着做
seg = []
for j in range(K):
    s0 = 0; a = None
    for q in range(nd):
        s1_1 = dn[q, j] if fine[di][q, j] else 0
        if s1_1 != s0:
            if s0: x0, x1 = o[di[a] + 1, j], o[di[q] + 1, j]; seg.append((t[di[a]], s0, (x1/x0 - 1)*s0*100, 2*SIDE[j]*100, (F[di[q] + 1, j] - F[di[a] + 1, j])*s0*100))
            a = q; s0 = s1_1
seg = np.array(seg); sn = seg[:, 2] - seg[:, 3] - seg[:, 4]; sr = -seg[:, 2] - seg[:, 3] + seg[:, 4]; out['三、顺势 每段(每笔%)'] = {'正着做': desc(sn, seg[:, 0], PB), '反着做': desc(sr, seg[:, 0], PB)}
Zr = pnl(-BASE); mt = lambda z, a, b: (lambda x: {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '赚钱的天%': round(float((x > 0).mean()*100), 1)})(z[(dd_ >= a) & (dd_ < b)]); out['三、顺势 整本账'] = {k: {lab: mt(z, a, b) for lab, a, b in PB} for k, z in (('正着做', Zb), ('反着做', Zr))}
# 四、反着做的所有版本一起校正:有没有哪个可靠为正
IT_ = {'4小时 反着做': (rev, st), **{f'4小时 {k}': (rev[g], st[g]) for k, g in SUB4.items()}, **{f'突破 {k}': (y, bt) for k, y in BR.items() if '反' in k}, **{f'突破 {k}': (y[g], bt[g]) for k, (y, g) in SUBB.items()}, '顺势每段 反着做': (sr, seg[:, 0])}; uw = np.arange(ts(2021)//604800, int(now_)//604800 + 2); M_ = []; T_ = {}
for k, (y, tt) in IT_.items(): g = tt >= A0; b_ = np.bincount(W_(tt[g]) - uw[0], y[g], len(uw)); se = np.sqrt((b_**2).sum()); T_[k] = b_.sum()/se; M_.append(b_/se)
mx = (np.random.default_rng(1).choice([-1., 1.], (5000, len(uw)))@np.array(M_).T).max(1); out['四、反着做 是否可靠为正'] = {k: {'t': round(float(v), 2), '校正后p': round(float((mx >= v).mean()), 3)} for k, v in T_.items()}
save(); print(json.dumps(out, ensure_ascii=False)[:200])
