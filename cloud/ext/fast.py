"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/fast.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/fast.json' if SYN else 'data/fast.json', 'w'), ensure_ascii=False, indent=1, default=str)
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

from scipy.signal import lfilter
XB = X                                                    # 4小时模型现有的25个输入
A0, A1 = ts(2021), ts(2025); dn = np.sign(tr3[di]); W7 = lambda x: (np.asarray(x)//604800).astype(int)
# ================= 5分钟K线(币安现货,2021年起),1小时线由它合成 =================
M5T = ts(2021)
def load5(s_):
    now = dt.datetime.now(U); q = [f'https://data.binance.vision/data/spot/monthly/klines/{s_}USDT/5m/{s_}USDT-5m-{y}-{m_:02d}.zip' for y in range(2021, now.year + 1) for m_ in range(1, 13) if (y, m_) < (now.year, now.month)] + [f'https://data.binance.vision/data/spot/daily/klines/{s_}USDT/5m/{s_}USDT-5m-{now.year}-{now.month:02d}-{d_:02d}.zip' for d_ in range(1, now.day)]
    n = (int(t[-1]) + 3600 - M5T)//300; a = np.full((n, 6), np.nan, 'f8')
    with ThreadPoolExecutor(8) as p: Z_ = list(p.map(get, q))
    for x in Z_:
        if not x: continue
        r = np.array([[y[0], y[1], y[2], y[3], y[4], y[5], y[9]] for y in load_rows(x)], float); k = np.where(r[:, 0] < 1e14, r[:, 0]//1000, r[:, 0]//10**6).astype(np.int64); i = (k - M5T)//300; g = (i >= 0) & (i < n); a[i[g]] = r[g, 1:]
    return a
if SYN:
    n5 = 200000; g_ = np.random.default_rng(6); mk = g_.standard_t(4, n5)*.0009; A5 = np.empty((n5, K, 6))
    for j in range(K): r_ = mk + g_.standard_t(4, n5)*.0009; c_ = 100*np.exp(np.cumsum(r_)); o_ = np.r_[100, c_[:-1]]; w_ = abs(g_.normal(0, .0008, (2, n5))); v_ = g_.lognormal(0, .7, n5)*(1 + 300*abs(r_)); A5[:, j] = np.stack([o_, np.maximum(o_, c_)*(1 + w_[0]), np.minimum(o_, c_)*(1 - w_[1]), c_, v_, v_*np.clip(.5 + 60*r_ + g_.normal(0, .15, n5), .02, .98)], 1)
else: A5 = np.stack([load5(s_) for s_ in C], 1)
T5 = M5T + np.arange(len(A5), dtype=np.int64)*300; out['5分钟根数'] = {C[j]: int(np.isfinite(A5[:, j, 3]).sum()) for j in range(K)}; save(); print('数据', out['5分钟根数'], flush=True)
def fillna(a): # 缺的几根用前一根收盘补,成交量0
    for j in range(K):
        c_ = a[:, j, 3]; g = np.isfinite(c_); f0 = np.argmax(g); ix = np.maximum.accumulate(np.where(g, np.arange(len(c_)), 0)); z = ~g; z[:f0] = False
        for q in range(4): a[z, j, q] = c_[ix[z]]
        a[z, j, 4:] = 0
    return a
A5 = fillna(A5); A1h = np.stack([A5[0::12, :, 0], np.max([A5[k::12, :, 1] for k in range(12)], 0), np.min([A5[k::12, :, 2] for k in range(12)], 0), A5[11::12, :, 3], sum(A5[k::12, :, 4] for k in range(12)), sum(A5[k::12, :, 5] for k in range(12))], 2) if len(A5) % 12 == 0 else None
if A1h is None: n_ = len(A5)//12*12; A5 = A5[:n_]; T5 = T5[:n_]; A1h = np.stack([A5[0::12, :, 0], np.max([A5[k::12, :, 1] for k in range(12)], 0), np.min([A5[k::12, :, 2] for k in range(12)], 0), A5[11::12, :, 3], sum(A5[k::12, :, 4] for k in range(12)), sum(A5[k::12, :, 5] for k in range(12))], 2)
T1 = T5[::12]
def ema(x, a_):
    r = np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        g = np.isfinite(x[:, j]); f0 = np.argmax(g)
        if g.any(): z = np.nan_to_num(x[f0:, j]); r[f0:, j] = lfilter([a_], [1, a_ - 1], z, zi=[(1 - a_)*z[0]])[0]
    return r
def rmax(x, n, f=np.max): r = np.full(x.shape, np.nan); w = np.lib.stride_tricks.sliding_window_view(x, n, 0); [r.__setitem__((slice(k + n - 1, min(k + 60000, len(w)) + n - 1),), f(w[k:k + 60000], -1)) for k in range(0, len(w), 60000)]; return r
def sh(x, n=1): r = np.full(x.shape, np.nan); r[n:] = x[:-n]; return r
def pivots(lo, rs, hi, w=3):                             # 背离:相邻两个拐点,价格和RSI走向相反;拐点要等右边3根走完才确认
    reg, hid = np.zeros(lo.shape), np.zeros(lo.shape); mn, mx_ = rmax(lo, 2*w + 1, np.min), rmax(hi, 2*w + 1, np.max)
    for j in range(lo.shape[1]):
        for sg_, px, ex in ((1, lo, mn), (-1, hi, mx_)):
            i = np.flatnonzero(ex[2*w:, j] == px[w:-w, j]) + 2*w; p_ = i - w       # i 确认时刻,p_ 拐点
            a_, b_ = p_[:-1], p_[1:]; ok_ = (b_ - a_ >= 5) & (b_ - a_ <= 60); dp = (px[b_, j] - px[a_, j])*sg_; dr = (rs[b_, j] - rs[a_, j])*sg_; ext_ = (rs[a_, j] - 50)*sg_ < -10
            reg[i[1:][ok_ & (dp < 0) & (dr > 2) & ext_], j] = sg_; hid[i[1:][ok_ & (dp > 0) & (dr < -2)], j] = sg_
    return reg, hid
def build(a, up):                                        # up: 上一级周期的趋势方向(+1/-1),只用已收完的
    o_, h_, l_, c_, v_, b_ = [a[:, :, q] for q in range(6)]; r = np.log(c_/sh(c_)); d = np.diff(c_, axis=0, prepend=c_[:1]); u, w = ema(np.maximum(d, 0), 1/14), ema(np.maximum(-d, 0), 1/14); rs = 100*u/np.maximum(u + w, 1e-12); sd = np.sqrt(ema(r**2, 2/101)); va = ema(v_, 2/41); vr = v_/np.maximum(sh(va), 1e-9)
    e20, e60 = ema(c_, 2/21), ema(c_, 2/61); tr_ = np.sign(e20 - e60); net = 2*b_ - v_; obv = np.cumsum(np.nan_to_num(np.sign(r)*v_), 0); hi20, lo20 = sh(rmax(h_, 20)), sh(rmax(l_, 20, np.min)); oh, ol = sh(rmax(obv, 20)), sh(rmax(obv, 20, np.min)); n12 = (np.log(c_/sh(c_, 12)))/sd/12**.5; tb12 = ema(net, 2/13)/np.maximum(ema(v_, 2/13), 1e-9)
    cx = lambda x, k: np.where((sh(x) <= k) & (x > k), 1., 0); cd = lambda x, k: np.where((sh(x) >= k) & (x < k), 1., 0); brk = np.where(c_ > hi20, 1., np.where(c_ < lo20, -1., 0)); first = brk*(sh(brk) != brk); div, hid = pivots(l_, rs, h_); body = abs(c_ - o_)/np.maximum(h_ - l_, 1e-12); c50 = cx(rs, 50) - cd(rs, 50); mv = np.sign(r)*(abs(r) > 2*sh(sd)); pull = np.where((tr_ > 0) & (c_ < sh(c_, 3)) & (c_ > e60), 1., np.where((tr_ < 0) & (c_ > sh(c_, 3)) & (c_ < e60), -1., 0)); v3 = ema(v_, .5)/np.maximum(sh(va, 3), 1e-9)
    Sg = {'量价:放量突破20根高低点': first*(vr > 2), '量价:缩量突破20根高低点': first*(vr < 1), '量价:放量大涨大跌(顺着做)': mv*(vr > 2), '量价:缩量回调(顺趋势)': pull*(v3 < .7), '量价:放量滞涨止跌(反转)': -np.sign(n12)*((vr > 3) & (body < .3) & (abs(n12) > 1.5)), '量价:价新高量能没跟上(OBV背离)': np.where((brk > 0) & (obv < oh), -1., np.where((brk < 0) & (obv > ol), 1., 0)), '量价:主动买卖与价格背离': np.where((n12 > 1.5) & (tb12 < -.03), -1., np.where((n12 < -1.5) & (tb12 > .03), 1., 0)), '量价:主动买卖与价格同向': np.where((n12 > 1.5) & (tb12 > .1), 1., np.where((n12 < -1.5) & (tb12 < -.1), -1., 0)),
          'RSI:上穿下穿50(转正转负)': c50, 'RSI:正背离负背离': div, 'RSI:隐藏背离(顺趋势)': hid, 'RSI:超买超卖回归': cx(rs, 30) - cd(rs, 70), 'RSI:冲过70跌破30(顺势)': cx(rs, 70) - cd(rs, 30), '合:RSI转正转负+放量+上级趋势': c50*(vr > 1.5)*(c50*up > 0), '合:放量突破+RSI强+上级趋势': first*(vr > 2)*((rs - 50)*first > 10)*(first*up > 0), '合:RSI背离+放量': div*(np.fmax.reduce([vr, sh(vr), sh(vr, 2), sh(vr, 3)]) > 2), '合:RSI背离+上级趋势同向': div*(div*up > 0), '合:缩量回调+RSI回到40-50+上级趋势': pull*(v3 < .8)*(((rs - 50)*pull < 0) & ((rs - 50)*pull > -10))*(pull*up > 0)}
    ft = np.stack([(rs - 50)/20, (rs - sh(rs, 6))/10, np.log(np.maximum(vr, .01)), np.log(np.maximum(v3, .01)), tb12*5, ema(net, 2/49)/np.maximum(ema(v_, 2/49), 1e-9)*5, n12, np.log(c_/sh(c_, 3))/sd/3**.5, (c_ - e20)/c_/sd, (e20 - e60)/c_/sd, (obv - rmax(obv, 20, np.min))/np.maximum(rmax(obv, 20) - rmax(obv, 20, np.min), 1e-9)*2 - 1, (c_ - lo20)/np.maximum(hi20 - lo20, 1e-12)*2 - 1, np.sign(r)*np.log(np.maximum(vr, .01)), ema(div, .1)*3, ema(hid, .1)*3], 2)
    return dict(o=o_, h=h_, l=l_, c=c_, rs=rs, vr=vr, v3=v3, tr=tr_, tb12=tb12, n12=n12, div=div, hid=hid, sd=sd, obv=obv, S={k: np.nan_to_num(x).astype('i1') for k, x in Sg.items()}, ft=np.clip(np.nan_to_num(ft), -8, 8).astype('f4'), drop=(rmax(h_, 12) / rmax(l_, 12, np.min) - 1) > .06)
tr28h = np.sign(np.log(A1h[:, :, 3]/sh(A1h[:, :, 3], 672))); H1 = build(A1h, np.nan_to_num(tr28h)); up5 = np.repeat(sh(H1['tr']), 12, 0); M5 = build(A5, np.nan_to_num(up5)); print('指标', flush=True)
# 1小时线收盘时刻 T1+3600;5分钟在小时内看到的上级趋势用"上一根已收完的1小时"
# ================= 一、单独做 =================
FH = np.vstack([np.zeros((1, K)), np.cumsum(fr, 0)]); hidx = lambda tt: np.clip((np.asarray(tt) - int(t[0]))//3600, 0, N)
def trades(sig_, X, T_, step, hold):                     # 收盘出信号,下一根开盘进,持有hold根;同币持仓时不重复
    O = X['o']; R_ = []
    for j in range(K):
        i = np.flatnonzero(np.nan_to_num(sig_[:, j])); i = i[(i + hold + 1 < len(O)) & (T_[np.minimum(i, len(T_) - 1)] >= A0 + 40*86400)]; keep = []; f_ = -1
        for q in i.tolist():
            if q >= f_: keep.append(q); f_ = q + hold
        i = np.array(keep, int)
        if len(i): d = sig_[i, j]; tin = T_[i] + step; g = d*(O[i + hold + 1, j]/O[i + 1, j] - 1); fu = d*(FH[hidx(tin + hold*step), j] - FH[hidx(tin), j]); R_.append(np.c_[tin, g*1e4, g*1e4 - 2*SIDE[j]*1e4 - fu*1e4, np.full(len(i), j), d, X['drop'][i, j]])
    R_ = np.concatenate(R_) if R_ else np.zeros((0, 6)); return R_[np.isfinite(R_[:, 1])]
def dsc(R_, yrs):
    q = {}
    for lab, a, b in yrs:
        x = R_[(R_[:, 0] >= a) & (R_[:, 0] < b)]
        q[lab] = {'笔': len(x)} if len(x) < 30 else {'笔': len(x), '胜率%': round(float((x[:, 2] > 0).mean()*100), 1), '毛bp': round(float(x[:, 1].mean()), 1), '净bp': round(float(x[:, 2].mean()), 1)}
    return q
PB = (('21-24', A0, A1), ('25-26', A1, 9e12)); one = {}; Ws, nm = [], []; uw = np.arange(A0//604800, int(t[-1])//604800 + 2)
for lab, X, T_, step, hs in (('5分钟', M5, T5, 300, (12, 48)), ('1小时', H1, T1, 3600, (4, 24))):
    for k, sg_ in X['S'].items():
        for hold in hs:
            R_ = trades(sg_, X, T_, step, hold); key = f'{lab} {k} 持{hold*step//3600}小时'; one[key] = dsc(R_, PB)
            if len(R_) >= 60:
                for col_, L_ in ((2, Ws),): b_ = np.bincount(W7(R_[:, 0]) - uw[0], R_[:, col_], len(uw)); se = np.sqrt((b_**2).sum()); L_.append(b_/se); nm.append(key); one[key]['净t'] = round(float(b_.sum()/se), 2)
                b_ = np.bincount(W7(R_[:, 0]) - uw[0], R_[:, 1], len(uw)); one[key]['毛t'] = round(float(b_.sum()/np.sqrt((b_**2).sum())), 2); z = R_[R_[:, 5] == 0]; one[key]['去掉剧烈波动时段净bp'] = round(float(z[:, 2].mean()), 1) if len(z) > 30 else None
mx = (gen.choice([-1., 1.], (4000, len(uw))) @ np.array(Ws).T).max(1)
for k in nm: one[k]['净>0校正后p'] = round(float((mx >= one[k]['净t']).mean()), 3)
out['一、单独做'] = one; save(); print('单独', len(one), flush=True)
# ================= 二、给现有信号当过滤 =================
i5 = ((t[si] + 3600 - M5T)//300 - 1).astype(int); i1 = ((t[si] - M5T)//3600).astype(int); recent = lambda x, i, j, d, n: np.max([np.nan_to_num(x[np.maximum(i - q, 0), j])*d for q in range(n)], 0) > 0
def cond(i1_, i5_, j, d):                                # True = 不符合,跳过
    a = lambda X, k, i: X[k][i, j]
    return {'1小时RSI不在同侧(50)': (a(H1, 'rs', i1_) - 50)*d < 0, '1小时RSI同向过热(>70)': (a(H1, 'rs', i1_) - 50)*d > 20, '5分钟RSI不在同侧(50)': (a(M5, 'rs', i5_) - 50)*d < 0, '5分钟RSI同向过热(>70)': (a(M5, 'rs', i5_) - 50)*d > 20, '1小时有反向RSI背离(近6根)': recent(H1['div'], i1_, j, -d, 6), '1小时没有同向RSI背离(近6根)': ~recent(H1['div'], i1_, j, d, 6), '5分钟有反向RSI背离(近12根)': recent(M5['div'], i5_, j, -d, 12), '1小时缩量(<均量)': a(H1, 'vr', i1_) < 1, '1小时放量(>2倍)': a(H1, 'vr', i1_) > 2, '1小时主动买卖相反': a(H1, 'tb12', i1_)*d < 0, '5分钟主动买卖相反': a(M5, 'tb12', i5_)*d < 0, '1小时均线趋势相反': a(H1, 'tr', i1_)*d < 0, '5分钟均线趋势相反': a(M5, 'tr', i5_)*d < 0, '1小时OBV背离': recent(H1['S']['量价:价新高量能没跟上(OBV背离)'], i1_, j, -d, 3)}
ok4 = (t[si] >= ts(2022)) & (i5 < len(A5)) & (i5 > 2000); f0 = lambda z, g: {k: np.asarray(v_, bool)[g] for k, v_ in z.items()}
CS = f0(cond(np.minimum(i1, len(A1h) - 1), np.minimum(i5, len(A5) - 1), sj, sd_), ok4); s1x, s2x = ('22-24', (st[ok4] < A1)), ('25-26', st[ok4] >= A1); out['二、过滤 4小时信号(每笔净%)'] = rules(CS, sy[ok4], st[ok4], s1x, s2x)
ib, jb, db, yb = TB[:, 0].astype(int), TB[:, 2].astype(int), TB[:, 3], TB[:, 4]; k1, k5 = ((t[ib] - M5T)//3600).astype(int), ((t[ib] + 3600 - M5T)//300 - 1).astype(int); okb = (k5 > 2000) & (k5 < len(A5)); CB_ = f0(cond(np.clip(k1, 0, len(A1h) - 1), np.clip(k5, 0, len(A5) - 1), jb, db), okb); out['二、过滤 突破(每笔R)'] = rules(CB_, yb[okb], bt[okb], ('21-24', bt[okb] < A1), ('25-26', bt[okb] >= A1))
vol1 = sg[di]*math.sqrt(24); gi, gj = np.nonzero((np.abs(dn) > 0) & fine[di] & np.isfinite(vol1) & (np.abs(yy) > 0)); u1, u5 = ((t[di[gi]] - M5T)//3600).astype(int), ((t[di[gi]] + 3600 - M5T)//300 - 1).astype(int); okt = (u5 > 2000) & (u5 < len(A5)); gi, gj, u1, u5 = gi[okt], gj[okt], u1[okt], u5[okt]; yt = dn[gi, gj]*(yy - fd)[gi, gj]*100; tt_ = t[di[gi]]; out['二、过滤 顺势每天每币(%)'] = rules({k: np.asarray(v_, bool) for k, v_ in cond(u1, u5, gj, dn[gi, gj]).items()}, yt, tt_, ('21-24', tt_ < A1), ('25-26', tt_ >= A1)); save(); print('过滤', flush=True)
# ================= 三、用5分钟挑进场点:4小时信号出现后最多等1小时,等到更好的位置再进,离场时间不变 =================
def timing(kind):
    r = []
    for i, j, d in zip(i5[ok4], sj[ok4], sd_[ok4].astype(int)):
        x = i + 1 + 48; e = i + 1
        if x >= len(A5): r.append(np.nan); continue
        if kind != '立即进':
            for q in range(i + 1, i + 13):
                if kind == '等5分钟RSI回到50另一侧' and (M5['rs'][q, j] - 50)*d < 0: e = q + 1; break
                if kind == '等5分钟RSI超卖超买' and (M5['rs'][q, j] - 50)*d < -15: e = q + 1; break
                if kind == '等5分钟RSI转正转负' and M5['S']['RSI:上穿下穿50(转正转负)'][q, j]*d > 0: e = q + 1; break
                if kind == '等5分钟放量同向' and M5['vr'][q, j] > 2 and (A5[q, j, 3] - A5[q, j, 0])*d > 0: e = q + 1; break
            else: e = i + 13 if not kind.endswith('不到就放弃') else -1
        r.append((A5[x, j, 0]/A5[e, j, 0] - 1)*d*100 - 2*SIDE[j]*100)
    return np.array(r)
TM = {k: timing(k) for k in ('立即进', '等5分钟RSI回到50另一侧', '等5分钟RSI超卖超买', '等5分钟RSI转正转负', '等5分钟放量同向')}; b0 = TM['立即进']; tm = {}
for k, r in TM.items():
    g = np.isfinite(r) & np.isfinite(b0); df = (r - b0)[g]; w_ = np.bincount(W7(st[ok4][g]) - uw[0], df, len(uw)); tm[k] = {lab: round(float(r[g & q].mean()), 3) for lab, q in (('22-24', st[ok4] < A1), ('25-26', st[ok4] >= A1))}; tm[k]['比立即进多'] = round(float(df.mean()), 3); tm[k]['t'] = round(float(w_.sum()/np.sqrt((w_**2).sum() + 1e-12)), 2)
out['三、4小时信号的进场时机(每笔净%)'] = tm; save(); print('时机', flush=True)
# ================= 四、机器学习:逐年样本外 =================
HGB = S['HGB']; res = {}
def walk(name, Xq, Oq, T_, step, hold, good, sub, q_, cost_mult):   # 训练:之前全部年份抽样;门槛:训练集预测的前 q_
    lcq = np.log(Oq); Yq = np.full(Oq.shape, np.nan); Yq[:-hold-1] = lcq[hold+1:] - lcq[1:-hold]; sdq = good['sd']*hold**.5; Zq = np.clip(Yq/sdq, -5, 5); okq = good['ok'] & np.isfinite(Zq); ii = np.arange(len(T_)); PQ = []; ic = {}
    for y in range(2022, 2027):
        a0, a1 = ts(y), min(ts(y + 1), int(T_[-1])); tr = okq & ((T_ < a0 - (hold + 1)*step) & (ii % sub == 0))[:, None]; se = okq & ((T_ >= a0) & (T_ < a1))[:, None]
        if tr.sum() < 5000 or se.sum() < 100: continue
        Xt, zt = Xq[tr], Zq[tr]; m_ = HGB(max_iter=120, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=30, random_state=0).fit(Xt, zt); pt = np.abs(m_.predict(Xt[::3])); th = float(np.quantile(pt, 1 - q_)); i_, j_ = np.nonzero(se); P = np.concatenate([m_.predict(z) for z in np.array_split(Xq[se], 20)]); zz = Zq[se]; ic[y] = round(float(np.corrcoef(rankdata(P), rankdata(zz))[0, 1]), 4); E = np.abs(P)*sdq[se]; k_ = (np.abs(P) > th) & (E > cost_mult*SIDE[j_]); i_, j_, P = i_[k_], j_[k_], P[k_]; fc = [-1]*K
        for i, j, p_ in zip(i_.tolist(), j_.tolist(), P.tolist()):
            if i >= fc[j]: d = 1. if p_ > 0 else -1.; tin = T_[i] + step; g = d*(math.exp(Yq[i, j]) - 1); fu = d*(FH[hidx(tin + hold*step), j] - FH[hidx(tin), j]); PQ.append((tin, g*1e4, (g - 2*SIDE[j] - fu)*1e4, j, d, good['drop'][i, j])); fc[j] = i + hold
    R_ = np.array(PQ).reshape(-1, 6); q = dsc(R_, (('22-24', ts(2022), A1), ('25-26', A1, 9e12))); q['逐年净bp'] = {y: [int(((R_[:, 0] >= ts(y)) & (R_[:, 0] < ts(y + 1))).sum()), round(float(R_[(R_[:, 0] >= ts(y)) & (R_[:, 0] < ts(y + 1)), 2].mean()), 1) if ((R_[:, 0] >= ts(y)) & (R_[:, 0] < ts(y + 1))).any() else None] for y in range(2022, 2027)}; q['逐年排序相关'] = ic
    if len(R_) > 60: b_ = np.bincount(W7(R_[:, 0]) - uw[0], R_[:, 2], len(uw)); q['净t'] = round(float(b_.sum()/np.sqrt((b_**2).sum())), 2); z = R_[R_[:, 5] == 0]; q['去掉剧烈波动时段'] = dsc(z, (('22-24', ts(2022), A1), ('25-26', A1, 9e12)))
    res[name] = q; out['四、机器学习'] = res; save(); print(name, json.dumps(q, ensure_ascii=False)[:400], flush=True)
# 1小时:现有25个输入 vs 加上 1小时量价RSI + 5分钟量价RSI
n1 = len(T1); o0 = (M5T - int(t[0]))//3600; Xh = np.full((n1, K, XB.shape[2]), np.nan, 'f4'); m_n = min(n1, N - o0); Xh[:m_n] = XB[o0:o0 + m_n]; f5h = M5['ft'][11::12][:n1]; g1 = {'sd': H1['sd'], 'ok': np.isfinite(Xh).all(2) & np.isfinite(H1['rs']) & np.isfinite(H1['sd']), 'drop': H1['drop']}; full = np.concatenate([np.nan_to_num(Xh), H1['ft'], f5h], 2)
for hold in (1, 4):
    for q_ in (.02,): walk(f'1小时信号 持{hold}小时 只用现有输入', np.nan_to_num(Xh), A1h[:, :, 0], T1, 3600, hold, g1, 2, q_, 0); walk(f'1小时信号 持{hold}小时 加量价RSI(1小时+5分钟)', full, A1h[:, :, 0], T1, 3600, hold, g1, 2, q_, 0)
walk('1小时信号 持4小时 加量价RSI,且预期>2倍成本', full, A1h[:, :, 0], T1, 3600, 4, g1, 2, .02, 4)
# 5分钟:5分钟量价RSI + 上一根已收完1小时的量价RSI + BTC
btc5 = np.repeat(M5['ft'][:, :1, 6:10], K, 1); h1f = np.repeat(np.concatenate([np.zeros((1, K, H1['ft'].shape[2]), 'f4'), H1['ft'][:-1]]), 12, 0); X5 = np.concatenate([M5['ft'], btc5, h1f], 2); g5 = {'sd': M5['sd'], 'ok': np.isfinite(M5['rs']) & np.isfinite(M5['sd']) & (A5[:, :, 4] > 0) & (np.arange(len(T5)) > 8640)[:, None], 'drop': M5['drop']}
for hold in (3, 12, 48): walk(f'5分钟信号 持{hold*5}分钟 量价RSI 前1%', X5, A5[:, :, 0], T5, 300, hold, g5, 7, .01, 0)
walk('5分钟信号 持60分钟 量价RSI,且预期>2倍成本', X5, A5[:, :, 0], T5, 300, 12, g5, 7, .01, 4)
print('完成', flush=True)
