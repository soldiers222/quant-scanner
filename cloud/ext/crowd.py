"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/crowd.json,不改模型,不下单。"""
import os, sys, json, math, datetime as dt, warnings
import numpy as np
warnings.filterwarnings('ignore'); H_ = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H_, '..', 'swing', 'swing.py')).read(); U = dt.timezone.utc
def rep(a, b):
    global src
    assert src.count(a) == 1, a[:60]; src = src.replace(a, b)
rep("            for lab, q in (('全部'", "            if k == '平均': PP.append((y, a0, a1, sel, P.copy(), th[k]))\n            for lab, q in (('全部'")
rep("    g, th, M = fit(int(t[-1]) + 10**9)", "    globals()['L'] = dict(locals()); return\n    g, th, M = fit(int(t[-1]) + 10**9)")
S = {'__name__': 'swing', 'PP': []}; exec(compile(src, 'swing', 'exec'), S); av = sys.argv; SYN = S['SYN']; S['live'](); L = S['L']; globals().update({k: L[k] for k in ('X', 'ok', 'Z', 'Y', 'G', 't', 'N', 'o', 'h', 'l', 'c', 'lc', 'r1', 'tr3', 'fine', 'size', 'di', 'yy', 'dd_', 'F', 'R', 'sg')}); C, SIDE, ts = S['C'], S['SIDE'], S['ts']; K = len(C); H = 4
out = {'time': dt.datetime.now(U).isoformat()}; ST = (ts(2021), ts(2025), int(t[-1])); YS = [p[0] for p in S['PP']]
def save(): json.dump(out, open('/tmp/crowd.json' if SYN else 'data/crowd.json', 'w'), ensure_ascii=False, indent=1, default=str)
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

show = lambda z: {**two(z), '逐年%': yr(z), '与顺势相关': round(float(np.corrcoef(z[m], Zb[m])[0, 1]), 2)}
if SYN: g_ = np.random.default_rng(3); MM = np.exp(g_.normal(0, .3, (N, K, 5)))
else: MM = np.stack([met(j) for j in range(K)], 1)
roll, lag = S['roll'], S['lag']; Lg = np.log(np.where(MM[:, :, 3] > 0, MM[:, :, 3], np.nan)); ST2 = max(ts(2022, 2), int(t[0])); m2 = dd_ >= ST2
def zs(x, n): mu = roll(np.nan_to_num(x), n); sd = np.sqrt(np.maximum(roll(np.nan_to_num(x)**2, n) - mu**2, 1e-10)); g = roll(np.isfinite(x)*1., n) > .9; return np.where(g & np.isfinite(x), (x - mu)/sd, np.nan)
def pos(L_, win=720, lg=0, sm=.3, cl=2., neutral=False, sw=None):
    z = -zs(L_, win); z = lag(z, lg) if lg else z; w = np.clip(np.nan_to_num(z[di]), -cl, cl)/cl
    if neutral: k = (np.abs(w) > 0).sum(1, keepdims=True); w = np.where(np.abs(w) > 0, w - w.sum(1, keepdims=True)/np.maximum(k, 1), 0)
    w = w*s1/K; e = np.zeros_like(w)
    for i in range(1, nd): e[i] = e[i-1]*(1 - sm) + w[i]*sm
    return e
V = {'基准(30天窗口,无延迟)': pos(Lg), '延迟1小时': pos(Lg, lg=1), '延迟6小时': pos(Lg, lg=6), '延迟24小时': pos(Lg, lg=24), '延迟32小时': pos(Lg, lg=32), '延迟48小时': pos(Lg, lg=48)}
for w_ in (240, 480, 1440, 2160): V[f'{w_//24}天窗口 延迟32小时'] = pos(Lg, win=w_, lg=32)
for sm in (.15, 1.): V[f'平滑{sm} 延迟32小时'] = pos(Lg, lg=32, sm=sm)
V['币间中性 延迟32小时'] = pos(Lg, lg=32, neutral=True)
rz = zs(lc, 720); V['只用价格反转(对照)'] = pos(np.where(np.isfinite(lc), lc, np.nan)); 
# 去掉能被过去涨跌解释的部分
q = np.isfinite(Lg) & np.isfinite(rz); zz = zs(Lg, 720); g2 = np.isfinite(zz) & np.isfinite(rz) & (t < ts(2025))[:, None]; b_ = np.polyfit(rz[g2], zz[g2], 1); out['与30天价格位置的关系'] = {'斜率': round(float(b_[0]), 3), '相关': round(float(np.corrcoef(rz[g2], zz[g2])[0, 1]), 3)}
res = zz - (b_[0]*rz + b_[1]); w = np.clip(np.nan_to_num(-lag(res, 32)[di]), -2, 2)/2*s1/K; e = np.zeros_like(w)
for i in range(1, nd): e[i] = e[i-1]*.7 + w[i]*.3
V['去掉价格影响 延迟32小时'] = e
P2 = lambda z: {'22-24': per(z, ST2, ts(2025)), '25-26': per(z, ts(2025), 9e9)}
Zs = {k: pnl(v) for k, v in V.items()}; out['变体'] = {k: {**P2(z), '逐年%': {y: v for y, v in yr(z).items() if y > 2021}, '与顺势相关': round(float(np.corrcoef(z[m2], Zb[m2])[0, 1]), 2)} for k, z in Zs.items()}
zv = pnl(BASE*kv0[:, None]); zc = Zs['延迟32小时']
ex = np.abs(V['延迟32小时']).sum(1); out['敞口%'] = {'平均': round(float(ex[m2].mean()*100)), '最大': round(float(ex[m2].max()*100))}; out['每币贡献(延迟32小时,年化%)'] = {C[j]: round(float(((V['延迟32小时'][:, j]*(yy - fd)[:, j])[m2]).mean()*36500), 2) for j in range(K)}
q4 = np.concatenate([x for x in [S['L']['q4']]]) if 'q4' in S['L'] else None; dq = np.bincount(np.searchsorted(dd_, q4[:, 1], 'right').clip(0, nd-1), q4[:, 3]/K, nd) if q4 is not None else np.zeros(nd)
vs = lambda z: z/max(z[m2].std(), 1e-9)*Zb[m2].std(); out['组合(各按同等波动)'] = {k: P2(z) for k, z in {'顺势': Zb, '顺势+目标波动': zv, '4小时信号': dq, '散户反向(延迟32小时)': zc, '目标波动+散户反向': (vs(zv) + vs(zc))/2, '目标波动+4小时': (vs(zv) + vs(dq))/2, '三者': (vs(zv) + vs(dq) + vs(zc))/3}.items()}
# 随机平移 + 自助法
ii = np.flatnonzero(m2); sh = lambda z: float(z[m2].mean()/z[m2].std()*365**.5); base_ = V['延迟32小时']; R_ = []
for s_ in range(45, len(ii) - 45, 9): w = np.zeros_like(base_); w[ii] = np.roll(base_[ii], s_, 0); R_.append(sh(pnl(w)))
out['随机平移'] = {'真实夏普': round(sh(zc), 2), '随机中位': round(float(np.median(R_)), 2), '随机超过真实': round(float((np.array(R_) >= sh(zc)).mean()), 3)}
try:
    from arch.bootstrap import StationaryBootstrap; v = np.array([(x := d[0][0]).mean()/x.std()*365**.5 for d in StationaryBootstrap(20, zc[m2], seed=1).bootstrap(3000)]); out['夏普90%区间'] = [round(float(np.quantile(v, q_)), 2) for q_ in (.05, .95)]
except ImportError: pass
out['最新文件覆盖到'] = [dt.datetime.fromtimestamp(int(t[np.flatnonzero(np.isfinite(Lg[:, j]))[-1]]), U).isoformat() for j in (0, 5)]
save(); print(json.dumps(out, ensure_ascii=False)[:200])
