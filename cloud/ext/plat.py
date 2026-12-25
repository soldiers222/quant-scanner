"""交易机器人和链上平台的做法实测:网格、马丁加仓、移动止损、配对套利、资金费率套利、链上指标、持仓与多空比。
原始说明:把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/plat.json,不改模型,不下单。"""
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
def save(): json.dump(out, open('/tmp/plat.json' if SYN else 'data/plat.json', 'w'), ensure_ascii=False, indent=1, default=str)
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
pv = np.array([np.std(Zb[max(0, i-60):i])*365**.5 if i > 60 else .15 for i in range(nd)]); kv = np.clip(.15/np.maximum(pv, .02), .25, 1.); A['目标波动(影子账2)'] = pnl(BASE*kv[:, None]); out['倍数对照'] = {int(dd_[i]): round(float(kv[i]), 3) for i in range(nd-40, nd)}
MK, TK = 1.8e-4, 4.5e-4
hd = (t//86400); d_i = {int(x): i for i, x in enumerate((dd_//86400).astype(int))}
def daily(ev): z = np.zeros(nd); [z.__setitem__(d_i[k], z[d_i[k]] + v) for k, v in ev if k in d_i]; return z          # ev: (天, 收益)
show = lambda z: {**two(z), '逐年%': yr(z), '与顺势相关': round(float(np.corrcoef(z[m], Zb[m])[0, 1]), 2)}
# ---- 网格(中性,合约):区间±w,每边n格;出界就全平并重新居中
def grid(j, w, n, neutral=True):
    ev = []; cen = None; pos = cash = 0.; prev = None; u = 1/n
    for i in np.flatnonzero(np.isfinite(c[:, j]) & (t >= ts(2021))):
        if cen is None: cen = o[i, j]; lv = 0; g = w/n; pos = 0. if neutral else .5; ent = cen; cash = -pos*1.; eq0 = 0.
        path = (l[i, j], h[i, j], c[i, j]) if c[i, j] > o[i, j] else (h[i, j], l[i, j], c[i, j]); pnl_ = 0; out_ = False
        for p in path:
            x = p/cen - 1
            while x <= -(lv + 1)*g + 0 and lv < n: lv += 1; q = u if neutral else u/2; pos += q; cash -= q*(1 - lv*g) + q*MK
            while x >= -(lv - 1)*g and lv > -n: lv -= 1; q = u if neutral else u/2; pos -= q; cash += q*(1 - lv*g) - q*MK
            if abs(x) > w + g:
                x0 = o[i, j]/cen - 1; x = x0 if abs(x0) > w + g else math.copysign(w + g, x)      # 触线价平仓;开盘就跳空出界才用开盘价
                cash += pos*(1 + x) - abs(pos)*(TK + SIDE[j]); pos = 0; out_ = True; break
        e = cash + (0 if out_ else pos*(c[i, j]/cen)) - pos*0; f = -pos*(F[i+1, j] - F[i, j]); cash += f; ev.append((int(hd[i]), e + f - eq0)); eq0 = e + f
        if out_: cen = None
    return daily(ev)
for lab, w, n, ne in (('网格±10%中性', .10, 10, True), ('网格±20%中性', .20, 20, True), ('网格±20%偏多', .20, 20, False)): z = sum(grid(j, w, n, ne) for j in range(K))/K; out[lab] = show(z)
hold = pnl(np.where(np.isfinite(yy) & (np.abs(yy) > 0), 1., 0)/K); out['一直持有'] = show(hold); save(); print('网格', flush=True)
# ---- 马丁/DCA:首单+5次加仓,每次1.5倍,跌2%/5%/10%/17%/27%加,均价+1.5%止盈;资金满仓=1
def dca(j, stop=None):
    ev = []; S_ = np.array([1, 1.5, 2.25, 3.375, 5.06, 7.59]); S_ /= S_.sum(); L_ = [0, .02, .05, .10, .17, .27]; pos = cost = 0.; k = 0; eq = eq0 = 0.; nn = win = 0
    for i in np.flatnonzero(np.isfinite(c[:, j]) & (t >= ts(2021))):
        if pos == 0: p0 = o[i, j]; pos = S_[0]/p0; cost = S_[0]; k = 1; eq -= S_[0]*TK
        while k < 6 and l[i, j] <= p0*(1 - L_[k]): q = p0*(1 - L_[k]); pos += S_[k]/q; cost += S_[k]; eq -= S_[k]*MK; k += 1
        av = cost/pos; eq -= pos*c[i, j]*(F[i+1, j] - F[i, j]); un = pos*c[i, j] - cost
        if stop and l[i, j] <= av*(1 - stop): eq += cost*(-stop) - cost*(TK + SIDE[j]); pos = 0; un = 0; nn += 1
        elif h[i, j] >= av*1.015: eq += cost*.015 - cost*MK; pos = 0; un = 0; nn += 1; win += 1
        ev.append((int(hd[i]), eq + un - eq0)); eq0 = eq + un
    return daily(ev), nn, win
for lab, st in (('马丁加仓 不止损', None), ('马丁加仓 均价-15%止损', .15)): R_ = [dca(j, st) for j in range(K)]; out[lab] = {**show(sum(r[0] for r in R_)/K), '完成单数': sum(r[1] for r in R_), '单次胜率': round(sum(r[2] for r in R_)/max(1, sum(r[1] for r in R_)), 3)}
save(); print('马丁', flush=True)
# ---- 配对套利:55对,30天对数比价z>2进、回到0.5内出、z>4止损,每对占1/55本金(两腿各半)
pr = np.zeros(nd); cnt = 0; H12 = np.flatnonzero((np.arange(N) % 4 == 3) & (t >= ts(2020, 6)))
def mr(x, n): s_ = np.cumsum(np.r_[0, np.nan_to_num(x)]); q = np.full(len(x), np.nan); q[n-1:] = (s_[n:] - s_[:-n])/n; return q
for a_ in range(K):
    for b_ in range(a_ + 1, K):
        r = lc[:, a_] - lc[:, b_]; g = np.isfinite(r); 
        if g.sum() < 2000: continue
        f0 = np.flatnonzero(g)[0]; mu = mr(r - r[f0], 720); sd = np.sqrt(np.maximum(mr((r - r[f0])**2, 720) - mu**2, 1e-10)); z = (r - r[f0] - mu)/sd; s_ = 0; ev = []
        for i in H12:
            if i < f0 + 800 or i + 5 >= N or not np.isfinite(z[i]): continue
            n_ = s_
            if s_ == 0: n_ = -1 if 2 < z[i] < 3.5 else 1 if -3.5 < z[i] < -2 else 0
            elif abs(z[i]) < .5 or abs(z[i]) > 4 or z[i]*s_ > 0: n_ = 0
            x = -abs(n_ - s_)*(SIDE[a_] + SIDE[b_])/2; s_ = n_
            if s_: x += s_*.5*((o[i+5, a_]/o[i+1, a_] - 1 - F[i+5, a_] + F[i+1, a_]) - (o[i+5, b_]/o[i+1, b_] - 1 - F[i+5, b_] + F[i+1, b_]))
            if x and np.isfinite(x): ev.append((int(hd[i+1]), x))
        pr += daily(ev); cnt += 1
out['配对套利'] = show(pr/cnt); save(); print('配对', flush=True)
# ---- 资金费率套利:现货多+合约空(只收资金费),过去7天年化>10%才做,<3%平;现货单边10bp
fr = F[1:] - F[:-1]; car = np.zeros(nd); on = np.zeros(K); fd7 = np.array([(F[i+1] - F[max(0, i-167)])*52 for i in di]); held = []
for i in range(nd): new = np.where(on > 0, (fd7[i] > .03)*1., (fd7[i] > .10)*1.)*fine[di[i]]; car[i] = (new*(F[di[i]+25] - F[di[i]+1]) - np.abs(new - on)*(1e-3 + SIDE)).sum()/K/2; on = new; held.append(new.sum())
out['资金费率套利(现货多+合约空)'] = {**show(car), '平均持有币数': round(float(np.mean(held)), 1)}; out['最近30天资金费率年化%'] = {k: round(float((F[-1, j] - F[-721, j])*12.17*100), 1) for j, k in enumerate(C)}; save(); print('费率', flush=True)
# ---- 移动止损/固定止损
P = np.zeros(Y.shape); SEL = np.zeros(Y.shape, bool); TH = np.full(N, 9e9)
for y, a0, a1, sel, p, th in S['PP']: P[sel] = p[sel]; SEL |= sel; TH[(t >= a0) & (t < a1)] = th
def tr4(stop=None, trail=None, arm=0.):
    fc = [-1]*K; Q = []
    for i, j in zip(*np.nonzero(SEL & np.isfinite(Y) & (np.abs(P) > TH[:, None]))):
        if i < fc[j]: continue
        d = np.sign(P[i, j]); e = o[i+1, j]; r = d*(o[i+5, j]/e - 1); best = 0.
        for k in range(i+1, i+5):
            ad = (l[k, j]/e - 1) if d > 0 else (1 - h[k, j]/e); lv = max([-9 if stop is None else -stop] + ([best - trail] if trail and best >= arm else []))
            if ad <= lv: r = min(lv, d*(o[k, j]/e - 1)) - 5e-4; break
            best = max(best, (h[k, j]/e - 1) if d > 0 else (1 - l[k, j]/e))
        Q.append((t[i] + 3600, t[i] + 3600*5, j, r - d*(F[i+5, j] - F[i+1, j]) - 2*SIDE[j], d)); fc[j] = i + 4
    return np.array(Q)
D2 = lambda Q: {a_: {k: v for k, v in S['desc'](q, x, y, 1/K).items() if k in ('n', 'bp', 't', '夏普', '年化%', '回撤%', '最差周%')} for a_, q, x, y in (('22-24', Q[Q[:, 0] < ts(2025)], ts(2022), ts(2025)), ('25-26', Q[Q[:, 0] >= ts(2025)], ts(2025), int(t[-1])))}
out['4小时信号 止损'] = {n_: {**D2(tr4(**kw)), '最差一笔%': round(float(tr4(**kw)[:, 3].min()*100), 1)} for n_, kw in (('不设止损(现在)', {}), ('固定3%', dict(stop=.03)), ('固定5%', dict(stop=.05)), ('固定8%', dict(stop=.08)), ('移动3%', dict(stop=.05, trail=.03, arm=.01)), ('赚2%后移动1.5%', dict(stop=.05, trail=.015, arm=.02)))}
def trst(x):                                               # 顺势:从入场后最好价回撤x就平,等方向变了再进
    s = T3*s1/K; q = s.copy()
    for j in range(K):
        d0 = 0; best = None; off = False
        for i in range(nd):
            d = np.sign(T3[i, j]); px = o[di[i]+1, j]
            if d != d0: d0 = d; best = px; off = False
            if d == 0 or off or not np.isfinite(px): q[i, j] = 0 if (off or d == 0) else q[i, j]; continue
            best = max(best, px) if d > 0 else min(best, px)
            if (px/best - 1)*d < -x: off = True; q[i, j] = 0
    return q
for x in (.08, .15, .25): A[f'顺势 移动止损{int(x*100)}%'] = pnl(trst(x))
save(); print('止损', flush=True)
# ---- 链上(CoinMetrics 免费接口,滞后2天)
def g_(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
    except Exception as e: print('取不到', u[:120], e, flush=True); return None
def filt(up): return np.where((BASE > 0) & ~up[:, None], 0, np.where((BASE < 0) & up[:, None], 0, BASE))
dy = (dd_//86400).astype(int); val = lambda M_, d: next((M_[d-k] for k in range(5) if d-k in M_), np.nan); on_ = {}; pbtc = np.array([o[i+1, 0] for i in di]); f7 = np.full(nd, np.nan); f7[:-7] = pbtc[7:]/pbtc[:-7] - 1; f28 = np.full(nd, np.nan); f28[:-28] = pbtc[28:]/pbtc[:-28] - 1
def icx(x, f, a, b, stp): q = (dd_ >= a) & (dd_ < b) & np.isfinite(x) & np.isfinite(f) & (np.arange(nd) % stp == 0); r = np.corrcoef(rankdata(x[q]), rankdata(f[q]))[0, 1] if q.sum() > 20 else np.nan; return [round(float(r), 3), 't', round(float(r*math.sqrt((q.sum()-2)/(1-r*r))), 1)] if q.sum() > 20 else None
for met in ('CapMVRVCur', 'FlowInExNtv', 'FlowOutExNtv', 'AdrActCnt', 'SplyExNtv', 'TxTfrValAdjUSD'):
    x = g_(f'https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics={met}&frequency=1d&start_time=2019-06-01&page_size=10000')
    if x: on_[met] = {int(dt.datetime.fromisoformat(z['time'][:10]).replace(tzinfo=U).timestamp())//86400: float(z[met]) for z in json.loads(x)['data'] if z.get(met)}
print({k: len(v) for k, v in on_.items()}, flush=True); sig = {}
if 'CapMVRVCur' in on_: v = np.array([val(on_['CapMVRVCur'], d-2) for d in dy]); v1 = np.array([val(on_['CapMVRVCur'], d-30) for d in dy]); sig['MVRV水平(低=便宜)'] = -v; sig['MVRV 4周变化'] = v - v1
if 'FlowInExNtv' in on_ and 'FlowOutExNtv' in on_: nf = {d: on_['FlowInExNtv'][d] - on_['FlowOutExNtv'].get(d, np.nan) for d in on_['FlowInExNtv']}; sig['交易所净流出7天(流出=看多)'] = -np.array([np.nansum([nf.get(d-2-k, np.nan) for k in range(7)]) for d in dy])
if 'AdrActCnt' in on_: sig['活跃地址4周变化'] = np.array([val(on_['AdrActCnt'], d-2)/val(on_['AdrActCnt'], d-30) - 1 for d in dy])
out['链上指标 对BTC未来的排序相关'] = {k: {'未来7天 21-24': icx(x, f7, ts(2021), ts(2025), 7), '未来7天 25-26': icx(x, f7, ts(2025), 9e9, 7), '未来28天 21-24': icx(x, f28, ts(2021), ts(2025), 28), '未来28天 25-26': icx(x, f28, ts(2025), 9e9, 28)} for k, x in sig.items()}
for k, x in sig.items(): md = np.array([np.nanmedian(x[max(0, i-365):i]) if i > 60 else np.nan for i in range(nd)]) if '变化' not in k else 0; A['顺势+' + k] = pnl(filt(np.nan_to_num(x - md) > 0))
save(); print('链上', flush=True)
# ---- 持仓量/多空比/大户 vs 散户(币安公开 metrics,2021-12 起)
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
if not SYN:
    MM = np.stack([met(j) for j in range(K)], 1); roll, lag = S['roll'], S['lag']; Lg = np.log(np.where(MM > 0, MM, np.nan))
    def zs(x, n=720): mu = roll(np.nan_to_num(x, nan=0), n); sd = np.sqrt(np.maximum(roll(np.nan_to_num(x)**2, n) - mu**2, 1e-10)); g = roll(np.isfinite(x)*1., n) > .9; return np.where(g & np.isfinite(x), (x - mu)/sd, np.nan)
    sg_ = {'散户多空比(反着做)': -zs(Lg[:, :, 3]), '大户持仓比(跟着做)': zs(Lg[:, :, 2]), '大户减散户(聪明钱代理)': zs(Lg[:, :, 2] - Lg[:, :, 3]), '主动买卖比24小时': zs(roll(np.nan_to_num(Lg[:, :, 4]), 24)), '持仓量24小时增幅(反着做)': -zs(Lg[:, :, 0] - lag(Lg[:, :, 0], 24))}
    def fut(n): q = np.full(Y.shape, np.nan); q[:N-n-1] = np.log(o[n+1:]/o[1:N-n]); return q
    o_ = {}
    for k, x in sg_.items():
        o_[k] = {}
        for n in (4, 24, 72):
            f_ = fut(n)/sg
            for lab, a, b in (('22-24', ts(2022), ts(2025)), ('25-26', ts(2025), 9e18)):
                q = np.isfinite(x) & np.isfinite(f_) & ((t >= a) & (t < b) & (np.arange(N) % n == 0))[:, None]; o_[k][f'{n}小时 {lab}'] = round(float(np.corrcoef(rankdata(x[q]), rankdata(f_[q]))[0, 1]), 4) if q.sum() > 100 else None
        w_ = np.clip(np.nan_to_num(x[di]), -2, 2)/2*s1/K; w_ = np.where(np.abs(w_) > 0, w_, 0); ema = np.zeros_like(w_); 
        for i in range(1, nd): ema[i] = ema[i-1]*.7 + w_[i]*.3
        o_[k]['单独做(每天调仓)'] = show(pnl(ema)); up = x[di]; A['顺势+' + k] = pnl(np.where(np.sign(BASE)*np.nan_to_num(up) < -1, 0, BASE))
    out['合约持仓数据'] = o_
save(); print('持仓', flush=True)
out['过滤对比'] = {k: two(z) for k, z in A.items()}; t0, p1, pm = maxt(list(A.values())); out['校正检验'] = {k: {'t': round(float(a), 2), '单独p': round(float(b), 3), '校正后p': round(float(c_), 3)} for k, a, b, c_ in zip(A, t0, p1, pm)}
save(); print('完成')
