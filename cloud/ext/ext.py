"""把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/ext.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/ext.json' if SYN else 'data/ext.json', 'w'), ensure_ascii=False, indent=1, default=str)
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)}
two = lambda z: {'21-24': per(z, ST[0], ST[1]), '25-26': per(z, ST[1], 9e9)}
fd = F[di + 25] - F[di + 1]
def pnl(s): s = np.nan_to_num(s); return (s*(yy - fd)).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), s]), axis=0))*SIDE).sum(1)
T3 = np.where(fine, tr3, 0)[di]; BASE = T3*np.nan_to_num(size[di])/K; Zb = pnl(BASE); out['基准顺势'] = two(Zb)
# ---- 1 波动预测:现在=过去30天;对比 EWMA、GARCH、HAR
dr = np.log(o[di + 1]/np.vstack([np.full((1, K), np.nan), o[di[:-1] + 1]])); nd = len(di); rv = np.array([[np.sqrt(np.nansum(r1[i-23:i+1, j]**2)) for j in range(K)] for i in di]); V = {'过去30天(现在)': np.sqrt(np.array([np.nanmean(r1[i-719:i+1]**2, 0) if i > 719 else np.full(K, np.nan) for i in di])*24)}
def ew(hl):
    a = .5**(1/hl); v = np.full((nd, K), np.nan); m = np.zeros(K); w = np.zeros(K)
    for i in range(nd): x = np.nan_to_num(rv[i]**2); g = rv[i] > 0; m = np.where(g, a*m + x, m); w = np.where(g, a*w + 1, w); v[i] = np.sqrt(m/np.maximum(w, 1e-9))
    return v
V['EWMA半衰10天'] = ew(10); V['EWMA半衰30天'] = ew(30)
har = np.full((nd, K), np.nan); lr = np.log(np.where(rv > 0, rv, np.nan)); ma = lambda n: np.array([np.nanmean(lr[max(0, i-n+1):i+1], 0) for i in range(nd)]); f1, f5, f22 = lr, ma(5), ma(22)
for i0 in range(400, nd, 30):
    a = slice(30, i0 - 1); Xh = np.stack([f1[a], f5[a], f22[a]], 2).reshape(-1, 3); yh = lr[31:i0].reshape(-1); g = np.isfinite(Xh).all(1) & np.isfinite(yh); b = np.linalg.lstsq(np.c_[Xh[g], np.ones(g.sum())], yh[g], rcond=None)[0]; q = slice(i0, min(nd, i0 + 30)); e = (yh[g] - np.c_[Xh[g], np.ones(g.sum())]@b).var(); har[q] = np.exp(f1[q]*b[0] + f5[q]*b[1] + f22[q]*b[2] + b[3] + e/2)
V['HAR'] = har
try:
    from arch import arch_model
    gv = np.full((nd, K), np.nan)
    for j in range(K):
        x = dr[:, j]*100; st = np.flatnonzero(np.isfinite(x)); 
        if len(st) < 500: continue
        s0 = st[0]
        for i0 in range(s0 + 400, nd, 60):
            y_ = x[s0:i0 + 1]; m = arch_model(y_, vol='GARCH', p=1, o=1, q=1, dist='t', mean='Zero').fit(disp='off', show_warning=False); w, al, ga, be = [float(m.params[k]) for k in ('omega', 'alpha[1]', 'gamma[1]', 'beta[1]')]; s2 = float(m.conditional_volatility[-1]**2)
            for i in range(i0, min(nd, i0 + 60)): s2 = w + (al + ga*(x[i] < 0))*x[i]**2 + be*s2; gv[i, j] = math.sqrt(s2)/100
    V['GJR-GARCH(arch)'] = gv
except ImportError as e: print(e)
res = {}; nx = np.vstack([rv[1:], np.full((1, K), np.nan)]); cm = np.all([np.isfinite(v) & (v > 0) for v in V.values()], 0) & np.isfinite(nx) & (nx > 0)
for k, v in V.items(): u = nx[cm]**2/v[cm]**2; res[k] = {'预测误差QLIKE(越小越好)': round(float((u - np.log(u) - 1).mean()), 3), '用它定仓位的顺势': two(pnl(T3*np.nan_to_num(np.clip(.4/(np.where(cm.any(1)[:, None] & np.isfinite(v) & (v > 0), v, V['过去30天(现在)'])*365**.5), 0, 1))/K))}
out['1 波动预测'] = res; save(); print('1', flush=True)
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
# ---- 3 4小时信号:IC 衰减与持有时长(alphalens 思路)
P = np.zeros(Y.shape); SEL = np.zeros(Y.shape, bool); TH = np.full(N, 9e9)
for y, a0, a1, sel, p, th in S['PP']: P[sel] = p[sel]; SEL |= sel; TH[(t >= a0) & (t < a1)] = th
from scipy.stats import rankdata
def fut(n): q = np.full(Y.shape, np.nan); q[:N-n-1] = np.log(o[n+1:]/o[1:N-n]); return q
ic = {}; hold = {}
for n in (1, 2, 4, 8, 12, 24, 48):
    f_ = fut(n); r = []
    for lab, a, b in (('22-24', ts(2022), ts(2025)), ('25-26', ts(2025), 9e18)):
        m = SEL & np.isfinite(f_) & ((t >= a) & (t < b) & (np.arange(N) % 4 == 0))[:, None]; r.append(round(float(np.corrcoef(rankdata(P[m]), rankdata((f_/sg)[m]))[0, 1]), 4))
    ic[f'{n}小时'] = {'22-24': r[0], '25-26': r[1]}
def trades(n, mask=None):
    f_ = fut(n); g_ = np.zeros(Y.shape); g_[:N-n-1] = F[n+1:N] - F[1:N-n]; fc = [-1]*K; Q = []
    I, Jj = np.nonzero(SEL & np.isfinite(f_) & (np.abs(P) > TH[:, None]) & (mask if mask is not None else True))
    for i, j in zip(I, Jj):
        if i >= fc[j]: d = np.sign(P[i, j]); Q.append((t[i] + 3600, t[i] + 3600*(n+1), j, d*(f_[i, j] - g_[i, j]) - 2*SIDE[j], d)); fc[j] = i + n
    return np.array(Q)
D2 = lambda Q: {'22-24': S['desc'](Q[Q[:, 0] < ts(2025)], ts(2022), ts(2025), 1/K), '25-26': S['desc'](Q[Q[:, 0] >= ts(2025)], ts(2025), int(t[-1]), 1/K)}
Q4 = trades(4)
for n in (2, 4, 6, 8, 12, 24): hold[f'持有{n}小时'] = D2(trades(n))
out['3 信号IC衰减'] = ic; out['3 持有时长'] = hold; save(); print('3', flush=True)
# ---- 4 freqtrade 保护规则,用在4小时信号和插针上
def protect(Q, kind):
    keep, hist = [], []; block = {}
    for r in Q[np.argsort(Q[:, 0], kind='stable')]:
        t0, j = r[0], int(r[2]); done = [z for z in hist if z[1] <= t0]; ok_ = t0 >= block.get(j, 0) and t0 >= block.get('*', 0)
        if ok_:
            if kind == '亏损后同币冷却24小时' and any(z[2] == j and z[3] < 0 and t0 - z[1] < 86400 for z in done[-60:]): ok_ = False
            if kind == '24小时内4笔大亏→停24小时' and sum(z[3] < -.02 and t0 - z[1] < 86400 for z in done[-80:]) >= 4: block['*'] = t0 + 86400; ok_ = False
            if kind == '同币7天累计亏损→停7天': 
                z_ = [z[3] for z in done[-400:] if z[2] == j and t0 - z[1] < 7*86400]
                if len(z_) >= 2 and sum(z_) < 0: block[j] = t0 + 7*86400; ok_ = False
            if kind == '7天回撤超5%→停3天':
                z_ = np.array([z[3]/K for z in done[-400:] if t0 - z[1] < 7*86400])
                if len(z_) > 3: e = np.r_[0, np.cumsum(z_)]; 
                if len(z_) > 3 and (np.maximum.accumulate(e) - e).max() > .05: block['*'] = t0 + 3*86400; ok_ = False
        if ok_: keep.append(r); hist.append(r); hist.sort(key=lambda z: z[1]); hist = hist[-500:]
    return np.array(keep)
KN = ('不加', '亏损后同币冷却24小时', '24小时内4笔大亏→停24小时', '同币7天累计亏损→停7天', '7天回撤超5%→停3天'); out['4 保护规则_4小时信号'] = {k: D2(Q4 if k == '不加' else protect(Q4, k)) for k in KN}; save(); print('4', flush=True)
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
try:
    from arch.bootstrap import SPA, StepM, StationaryBootstrap
    M = np.stack([sc_(z) for z in A.values()], 1); sp = SPA(-Zb[m], -M, block_size=20, reps=2000, seed=1); sp.compute(); o5 = {'候选数': M.shape[1], 'SPA_p值(有没有任何一个真的比现在好)': {k: round(float(v), 3) for k, v in sp.pvalues.items()}}
    if sc: s2 = SPA(-Zb[m], -sc_(A['稳定币28天过滤'])[:, None], block_size=20, reps=2000, seed=1); s2.compute(); o5['只看稳定币28天的p值'] = round(float(s2.pvalues['consistent']), 3)
    q4d = np.bincount(np.searchsorted(dd_, Q4[:, 1], 'right').clip(0, nd-1), Q4[:, 3]/K, nd); shp = lambda x: float(x.mean()/x.std()*365**.5)
    for nm, z, a in (('顺势', Zb, 2021), ('4小时信号', q4d, 2022), ('两者各半', (Zb + q4d)/2, 2022), ('顺势+稳定币28天', A.get('稳定币28天过滤', Zb), 2021)):
        x_ = z[dd_ >= ts(a)]; b_ = StationaryBootstrap(20, x_, seed=1); v = np.array([shp(d[0][0]) for d in b_.bootstrap(3000)]); o5[f'{nm} 夏普'] = {'点估计': round(shp(x_), 2), '90%区间': [round(float(np.quantile(v, .05)), 2), round(float(np.quantile(v, .95)), 2)], '小于0的概率': round(float((v < 0).mean()), 3)}
    out['5 多重检验'] = o5
except ImportError as e: print(e)
save(); print('5', flush=True)
# ---- 6 optuna 调参:每年只用之前的数据调,再看样本外
try:
    import optuna; from sklearn.ensemble import HistGradientBoostingRegressor as HGB; optuna.logging.set_verbosity(optuna.logging.ERROR); P2 = np.zeros(Y.shape); TH2 = np.full(N, 9e9); bp_ = {}
    for y, a0, a1, sel, p, th in S['PP']:
        ii = np.arange(N); cut = a0 - 365*86400; tr = ok & ((t < cut - 5*3600) & (ii % 3 == 0))[:, None]; va = ok & ((t >= cut) & (t < a0 - 5*3600) & (ii % 4 == 0))[:, None]; Xa, ya, Xv, yv = X[tr], Z[tr], X[va], Z[va]; rk = rankdata(yv)
        def ridge(Xt, yt, lam): mu, sd = Xt.mean(0).astype('f8'), Xt.std(0).astype('f8') + 1e-6; Q = np.c_[(Xt - mu)/sd, np.ones(len(Xt))]; b = np.linalg.solve(Q.T@Q + np.eye(Q.shape[1])*len(Q)*lam, Q.T@yt); return lambda q: np.c_[(q - mu)/sd, np.ones(len(q))]@b
        def mk(q, Xt, yt):
            fl = ridge(Xt, yt, q['lam']); g = HGB(max_iter=q['it'], learning_rate=q['lr'], max_leaf_nodes=q['leaf'], min_samples_leaf=q['msl'], l2_regularization=q['l2'], random_state=0).fit(Xt, yt); a, b = 1/fl(Xt).std(), 1/g.predict(Xt).std(); return lambda z: (1 - q['w'])*fl(z)*a + q['w']*g.predict(z)*b
        def obj(tl):
            q = dict(lam=tl.suggest_float('lam', 1e-4, 1, log=True), it=tl.suggest_int('it', 20, 200), lr=tl.suggest_float('lr', .01, .15, log=True), leaf=tl.suggest_int('leaf', 4, 40), msl=tl.suggest_int('msl', 200, 6000, log=True), l2=tl.suggest_float('l2', .1, 200, log=True), w=tl.suggest_float('w', 0, 1)); pr = mk(q, Xa, ya)(Xv); return float(np.corrcoef(rankdata(pr), rk)[0, 1])
        sd_ = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=1)); sd_.optimize(obj, n_trials=25); q = sd_.best_params; tr2 = ok & ((t < a0 - 5*3600) & (ii % 3 == 0))[:, None]; f = mk(q, X[tr2], Z[tr2]); P2[sel] = f(X[sel]); TH2[(t >= a0) & (t < a1)] = np.quantile(np.abs(f(X[tr2])), .98); bp_[y] = {**{k: round(v, 4) for k, v in q.items()}, '调参期IC': round(sd_.best_value, 4), '样本外IC_调后': round(float(np.corrcoef(rankdata(P2[sel]), rankdata(Z[sel]))[0, 1]), 4), '样本外IC_现在': round(float(np.corrcoef(rankdata(p[sel]), rankdata(Z[sel]))[0, 1]), 4)}; print(y, bp_[y], flush=True)
    P0, T0_ = P, TH; P, TH = P2, TH2; out['6 optuna调参'] = {'现在': D2(Q4), '调参后': D2(trades(4)), '逐年': bp_}; P, TH = P0, T0_
except ImportError as e: print(e)
save()
# ---- 7 前视检查:线上JS只看过去722根算出的特征,和研究里用全历史算的是否一致
try:
    rj = json.load(open('/tmp/js-x.json')); idx = {int(v): i for i, v in enumerate(t)}; df = [np.abs(np.array(r['X']) - X[idx[r['t']], C.index(r['c'])]).max() for r in rj if r['t'] in idx and fine[idx[r['t']], C.index(r['c'])]]; out['7 前视检查'] = {'抽查': len(df), '最大差': round(float(max(df)), 6), '差超过0.001的': int(sum(x > 1e-3 for x in df))}
except Exception as e: print('前视检查', e)
save(); print('完成')
