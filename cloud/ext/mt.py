"""把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/ext-mt.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/ext-mt.json' if SYN else 'data/ext-mt.json', 'w'), ensure_ascii=False, indent=1, default=str)
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)}
two = lambda z: {'21-24': per(z, ST[0], ST[1]), '25-26': per(z, ST[1], 9e9)}
fd = F[di + 25] - F[di + 1]
def pnl(s): s = np.nan_to_num(s); return (s*(yy - fd)).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), s]), axis=0))*SIDE).sum(1)
T3 = np.where(fine, tr3, 0)[di]; BASE = T3*np.nan_to_num(size[di])/K; Zb = pnl(BASE); out['基准顺势'] = two(Zb)
dr = np.log(o[di + 1]/np.vstack([np.full((1, K), np.nan), o[di[:-1] + 1]])); nd = len(di)
# ---- 2 分配:等权 / 风险平价ERC / HRP / 组合目标波动
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import squareform
def hrp(cv):
    sd = np.sqrt(np.diag(cv)); co = np.clip(cv/np.outer(sd, sd), -1, 1); q = leaves_list(linkage(squareform(np.sqrt((1 - co)/2), checks=False), 'single')); w = np.ones(len(cv)); cl = [list(q)]
    iv = lambda ix: (lambda c_: (lambda p: p@c_@p)((1/np.diag(c_))/(1/np.diag(c_)).sum()))(cv[np.ix_(ix, ix)])
    while cl:
        cl = [z[a:b] for z in cl for a, b in ((0, len(z)//2), (len(z)//2, len(z))) if len(z) > 1]
        for a in range(0, len(cl), 2): v0, v1 = iv(cl[a]), iv(cl[a+1]); al = 1 - v0/(v0 + v1); w[cl[a]] *= al; w[cl[a+1]] *= 1 - al
    return w
def erc(cv):
    w = 1/np.sqrt(np.diag(cv)); w /= w.sum()
    for _ in range(300): m = cv@w; w = w*np.sqrt((w@m/len(w))/(w*m)); w /= w.sum()
    return w
W = {k: np.zeros((nd, K)) for k in ('等权(现在)', '风险平价ERC', '分层风险平价HRP', '方向感知ERC')}; cur = {}
for i in range(nd):
    a = np.flatnonzero(fine[di[i]]); 
    if not len(a): continue
    if i % 7 == 0 or 'a' not in cur or len(cur['a']) != len(a):
        z = dr[max(0, i - 89):i + 1][:, a]; z = np.nan_to_num(z); cv = np.cov(z.T).reshape(len(a), len(a)) + np.eye(len(a))*1e-8; sg_ = np.sign(T3[i, a]); sg_ = np.where(sg_ == 0, 1, sg_); cur = {'a': a, '风险平价ERC': erc(cv) if len(a) > 1 else np.ones(1), '分层风险平价HRP': hrp(cv) if len(a) > 1 else np.ones(1)}
        cs = cv*np.outer(sg_, sg_); sh = .5*cs + .5*np.diag(np.diag(cs)); cur['方向感知ERC'] = np.nan_to_num(erc(np.maximum(sh, 0) + np.eye(len(a))*1e-8)) if len(a) > 1 else np.ones(1)
    W['等权(现在)'][i, a] = 1/K
    for k in ('风险平价ERC', '分层风险平价HRP', '方向感知ERC'): W[k][i, a] = cur[k]*len(a)/K
s1 = np.nan_to_num(size[di]); res = {k: two(pnl(T3*s1*w)) for k, w in W.items()}
pv = np.array([np.std(Zb[max(0, i-60):i])*365**.5 if i > 60 else .15 for i in range(nd)]); res['组合目标波动15%(最多2倍)'] = two(pnl(BASE*np.clip(.15/np.maximum(pv, .02), .25, 2)[:, None])); out['2 资金分配'] = res; save(); print('2', flush=True)
# ---- 5 多重检验(arch 的 SPA / 自助法):过滤是不是碰巧
import urllib.request
def g_(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
    except Exception as e: print('取不到', u[:60], e); return None
A = {}; x = g_('https://stablecoins.llama.fi/stablecoincharts/all'); sc = {int(z['date'])//86400: z['totalCirculatingUSD'].get('peggedUSD', 0)/1e9 for z in json.loads(x)} if x else {}
dy = (dd_//86400).astype(int); val = lambda m, d: next((m[d-k] for k in range(5) if d-k in m), np.nan)
def filt(up): return np.where((BASE > 0) & ~up[:, None], 0, np.where((BASE < 0) & up[:, None], 0, BASE))
for n in (14, 28, 42): 
    if sc: up = np.array([val(sc, d-1) > val(sc, d-1-n) for d in dy]); A[f'稳定币{n}天过滤'] = pnl(filt(up)); A[f'稳定币{n}天_只限多头'] = pnl(np.where((BASE > 0) & ~up[:, None], 0, BASE))
yfd = {}
try:
    import yfinance as yf
    for k in ('QQQ', '^VIX', 'DX-Y.NYB', '^TNX', 'GLD'):
        z = yf.Ticker(k).history(start='2019-06-01', interval='1d')['Close']; yfd[k] = {int(i.timestamp())//86400: float(v) for i, v in z.items()}
    print({k: len(v) for k, v in yfd.items()}, flush=True)
except Exception as e: print('yfinance', e)
for k, sgn in (('QQQ', 1), ('^VIX', -1), ('DX-Y.NYB', -1), ('^TNX', -1), ('GLD', 1)):
    if yfd.get(k): m = yfd[k]; up = np.array([sgn*(val(m, d-1) - val(m, d-1-28)) > 0 for d in dy]); A[f'{k} 28天过滤'] = pnl(filt(up)); A[f'{k} 28天_只限多头'] = pnl(np.where((BASE > 0) & ~up[:, None], 0, BASE))
for k, w in W.items(): 
    if k != '等权(现在)': A['分配:' + k] = pnl(T3*s1*w)
A['目标波动15%'] = pnl(BASE*np.clip(.15/np.maximum(pv, .02), .25, 2)[:, None])
out['5 过滤对比'] = {k: two(z) for k, z in A.items()}; m = dd_ >= ts(2021); sc_ = lambda z: z[m]/z[m].std()*Zb[m].std()      # 统一波动后比较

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
for i_, (w_, hi) in enumerate([(w_, hi) for w_ in (20, 40, 60, 90, 120) for hi in (1., 2.)]): pv_ = np.array([np.std(Zb[max(0, i-w_):i])*365**.5 if i > w_ else .15 for i in range(nd)]); A[f'目标波动15% {w_}天 上限{hi:g}'] = pnl(BASE*np.clip(.15/np.maximum(pv_, .02), .25, hi)[:, None])
t0, p1, pm = maxt(list(A.values())); out['标准化最大t检验'] = {k: {'t': round(float(a), 2), '单独p': round(float(b), 4), '校正后p': round(float(c_), 4)} for k, a, b, c_ in zip(A, t0, p1, pm)}; out['候选数'] = len(A); save(); print('完成')
