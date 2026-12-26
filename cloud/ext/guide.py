"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/guide.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/guide.json' if SYN else 'data/guide.json', 'w'), ensure_ascii=False, indent=1, default=str)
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

roll, lag, ext = S['roll'], S['lag'], S['ext']; fr = L['fr']; o_ = lambda n: np.vstack([np.full((n, K), np.nan), lc[di][:-n]]); cd = lc[di]; W0 = np.nan_to_num(size[di])/K*np.where(fine[di], 1, 0); dn = np.sign(tr3[di])
def ema(x, a): e = np.full(K, np.nan); r = np.full(x.shape, np.nan); [(lambda g: (e.__setitem__(slice(None), np.where(g, np.where(np.isfinite(e), e + a*(np.nan_to_num(x[i]) - np.nan_to_num(e)), x[i]), e)), r.__setitem__(i, np.where(g, e, np.nan))))(np.isfinite(x[i])) for i in range(len(x))]; return r
C_ = np.exp(cd); dC = np.vstack([np.full((1, K), np.nan), np.diff(C_, axis=0)]); rs = lambda n: (lambda u, w: 100*u/np.maximum(u + w, 1e-12))(ema(np.maximum(dC, 0), 1/n), ema(np.maximum(-dC, 0), 1/n)); mac = ema(C_, 2/13) - ema(C_, 2/27); hs = mac - ema(mac, .2); m200 = roll(C_, 200); above = np.where(np.isfinite(m200), np.sign(C_ - m200), 0); r14, r2 = rs(14), rs(2); f7 = np.nan_to_num(roll(fr, 168)[di]); r28 = cd - o_(28); r10 = cd - o_(10)
def rank(x): z = np.where(fine[di] & np.isfinite(x), x, np.nan); q = np.argsort(np.argsort(np.where(np.isfinite(z), z, 9e9), 1), 1).astype(float); n = np.isfinite(z).sum(1, keepdims=True); return np.where(np.isfinite(z), q/np.maximum(n - 1, 1) - .5, 0)
def hold(e, x): s_ = np.zeros_like(W0); [s_.__setitem__(i, np.where(e[i] != 0, e[i], np.where(x[i], 0, s_[i-1]))) for i in range(1, len(s_))]; return s_
hi20, lo20 = [np.vstack([np.full((1, K), np.nan), ext(C_, 20, f)[:-1]]) for f in (np.max, np.min)]; hi10, lo10 = [np.vstack([np.full((1, K), np.nan), ext(C_, 10, f)[:-1]]) for f in (np.max, np.min)]; don = np.zeros_like(W0)
for i in range(1, nd): p = don[i-1]; p = np.where((p > 0) & (C_[i] < lo10[i]), 0, np.where((p < 0) & (C_[i] > hi10[i]), 0, p)); don[i] = np.where(C_[i] > hi20[i], 1, np.where(C_[i] < lo20[i], -1, p))
trio = np.where((hs > 0) & (r14 > 50) & (above > 0), 1., 0); trio2 = trio - np.where((hs < 0) & (r14 < 50) & (above < 0), 1., 0); xs = lambda q: np.where(q > .25, 1., np.where(q < -.25, -1., 0)); m3 = xs(rank(r28)); car = xs(-rank(f7)); mix = xs(rank(r28) - rank(f7))
V = {'MACD单独(只做多)': (hs > 0)*W0, 'MACD+RSI>50+200日线(只做多)': trio*W0, 'MACD+RSI+200日线(可做空)': trio2*W0, '唐奇安20/10突破': don*W0, '顺势+200日线过滤(逆着200日线不做)': BASE*np.where(above*dn >= 0, 1, 0), '顺势+暴涨30%后不新开空': BASE*np.where((dn < 0) & (r10 > .3), 0, 1), '顺势+费率过热减半': BASE*np.where(f7*dn > np.nanquantile(np.abs(f7), .8), .5, 1), '币间动量(强减弱)': m3*W0, '币间费率(低减高)': car*W0, '币间动量+费率': mix*W0, '顺势和币间动量+费率各半': (BASE + mix*W0)/2, 'RSI2抄底摸顶(5日线离场)': hold(np.where((r2 < 10) & (above > 0), 1., np.where((r2 > 90) & (above < 0), -1., 0)), np.abs(r2 - 50) < 20)*W0}
Zs = {k: pnl(v) for k, v in V.items()}; T0_, p1_, pA_ = maxt(list(Zs.values())); out['加密部分'] = {'顺势(现在)': {**two(Zb), '逐年%': yr(Zb)}, **{k: {**two(z), '逐年%': yr(z), '与顺势相关': round(float(np.corrcoef(z[m], Zb[m])[0, 1]), 2), 't': round(float(a), 2), '校正后p': round(float(q), 3)} for (k, z), a, q in zip(Zs.items(), T0_, pA_)}}
# ---- 加密顺势+目标波动 和 美股超卖反弹放一起
try:
    J = json.load(open('/tmp/stocks.json' if SYN else 'data/stocks.json'))['日收益']; tv = pnl(BASE*kv[:, None]); dd1 = (dd_//86400).astype(int); q = np.zeros(nd)
    for s_ in J: b_ = dict(map(tuple, J[s_])); q += np.array([b_.get(int(x), 0.) for x in dd1])/2
    g = dd_ >= ts(2021); out['合在一起'] = {'相关': round(float(np.corrcoef(tv[g], q[g])[0, 1]), 3), '顺势+目标波动': two(tv), '美股反弹(SPY QQQ各半)': two(q), '加密占全部+美股反弹1倍叠加': two(tv + q), '各半': two((tv + q)/2)}
except Exception as e: out['合在一起'] = str(e)
save(); print(json.dumps(out, ensure_ascii=False)[:200])
