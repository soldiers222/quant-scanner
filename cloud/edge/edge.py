"""期望值定价:估计"先到止盈/先到止损/到期"的概率和净期望(以R计),并做逐年向前检验。
只输出统计结果到 data/edge.json,不保存、不发布原始行情。
用法: python edge.py [--synthetic]   (--synthetic 用随机数据自检,应当得出"没有优势")"""
import json, math, sys, time, urllib.request, datetime as dt
import numpy as np
UNIV = {'SOXX':'半导体','QQQ':'纳指','SPY':'标普','NVDA':'英伟达','MU':'美光','AMD':'AMD','AVGO':'博通','TSM':'台积电','INTC':'英特尔','MRVL':'迈威尔','QCOM':'高通','WDC':'西数',
 'AAPL':'苹果','AMZN':'亚马逊','GOOGL':'谷歌','META':'Meta','MSFT':'微软','TSLA':'特斯拉','ORCL':'甲骨文','CRWD':'CrowdStrike','PLTR':'Palantir','MSTR':'MSTR','HOOD':'Robinhood','EWY':'韩国ETF',
 'GC=F':'黄金','SI=F':'白银','BZ=F':'布油','CL=F':'WTI','NG=F':'天然气','BTC-USD':'BTC','ETH-USD':'ETH','SOL-USD':'SOL'}
STOP, TARGET, HOR = 1.5, 3.0, 10          # 止损1.5×日ATR,止盈3×日ATR,最多持有10个交易日
COST = 0.0009 + 0.0004 + 0.0003 * HOR / 2  # 双边手续费+滑点+资金费率(按平均持有一半期限)
def fetch(s):
    u = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(s)}?period1=946684800&period2={int(time.time())}&interval=1d&events=split'
    for host in ('query1', 'query2', 'query1'):
        try:
            r = urllib.request.Request(u.replace('query1', host), headers={'User-Agent': 'Mozilla/5.0'})
            j = json.load(urllib.request.urlopen(r, timeout=30))['chart']['result'][0]; q = j['indicators']['quote'][0]
            a = np.array([[t, o, h, l, c] for t, o, h, l, c in zip(j['timestamp'], q['open'], q['high'], q['low'], q['close']) if None not in (o, h, l, c) and l > 0], float)
            return a
        except Exception as e: err = e; time.sleep(4)
    print('取数失败', s, err); return None
def synth(seed, n=5000):
    g = np.random.default_rng(seed); v = np.exp(np.cumsum(g.normal(0, .05, n)) * .3 - np.linspace(0, 0, n)); v = np.clip(v, .5, 2) * .018
    c = 100 * np.exp(np.cumsum(g.standard_t(4, n) * v / 1.41 - v * v / 2)); o = np.r_[100, c[:-1]]; w = np.abs(g.normal(0, .5, (2, n))) * v
    return np.c_[np.arange(n) * 86400 + 1e9, o, np.maximum(o, c) * (1 + w[0]), np.minimum(o, c) * (1 - w[1]), c]
def roll(x, n, f): 
    o = np.full(len(x), np.nan); w = np.lib.stride_tricks.sliding_window_view(x, n); o[n-1:] = f(w, axis=1); return o
def feats(a):
    c, h, l = a[:,4], a[:,2], a[:,3]; lc = np.log(c); pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc))); A = roll(tr, 14, np.mean); r = np.r_[0, np.diff(lc)]; sd = roll(r, 60, np.std)
    lag = lambda n: np.r_[np.full(n, np.nan), lc[n:] - lc[:-n]] / (sd * math.sqrt(n))
    X = np.c_[lag(2), lag(5), lag(20), lag(60), lag(250), (lc - np.log(roll(h, 250, np.max))) / (sd * 15), (lc - np.log(roll(l, 60, np.min))) / (sd * 7), (c - roll(c, 200, np.mean)) / (A * 10), np.log(roll(r, 10, np.std) / sd)]
    return np.clip(X, -4, 4), A
NAMES = ['2日','5日','20日','60日','250日动量','距年高','距60日低','距200日线','短期波动比']
def outcomes(a, A, d, stop=STOP, tgt=TARGET, hor=HOR):
    """次日开盘进场;同一天两边都碰到算止损;跳空按开盘价成交。返回净R、结果(1盈0到期-1损)"""
    n = len(a); R = np.full(n, np.nan); K = np.zeros(n, int); held = np.zeros(n, int)
    for i in range(n - hor - 1):
        if not A[i] > 0: continue
        e = a[i+1,1]; s, t = e - d*stop*A[i], e + d*tgt*A[i]; risk = stop*A[i]; x = None
        for j in range(i+1, i+1+hor):
            o, hi, lo = a[j,1], a[j,2], a[j,3]; bad, good = (lo, hi) if d > 0 else (hi, lo)
            if (bad - s)*d <= 0: x = o if (o - s)*d < 0 and j > i+1 else s; K[i] = -1; break
            if (good - t)*d >= 0: x = t; K[i] = 1; break
        if x is None: x = a[j,4]
        R[i] = (x - e)*d/risk - COST*e/risk; held[i] = j - i
    return R, K, held
def ridge(X, y, lam):
    m, s = X.mean(0), X.std(0) + 1e-9; Z = (X - m)/s; b = np.linalg.solve(Z.T@Z + lam*len(y)*np.eye(Z.shape[1]), Z.T@(y - y.mean())); return lambda Q: (Q - m)/s@b + y.mean()
def main():
    syn = '--synthetic' in sys.argv; D = {}
    for i, s in enumerate(UNIV):
        a = synth(i) if syn else fetch(s)
        if a is not None and len(a) > 600: D[s] = a
        if not syn: time.sleep(.7)
    rows = []
    for s, a in D.items():
        X, A = feats(a)
        for d in (1, -1):
            R, K, H = outcomes(a, A, d)
            ok = ~np.isnan(X).any(1)
            rows.append(dict(s=s, d=d, t=a[:,0], X=X, R=R, K=K, H=H, ok=ok, A=A, c=a[:,4]))
    yr = lambda t: np.array([dt.datetime.fromtimestamp(x, dt.timezone.utc).year for x in t])
    for r in rows: r['y'] = yr(r['t']); r['pred'] = np.full(len(r['t']), np.nan)
    last = max(r['y'].max() for r in rows)
    # 逐年向前:只用此前年份训练(并留出持有期,防止偷看),多空各一个模型
    for Y in range(max(2010, min(r['y'].min() for r in rows) + 6), last + 1):
        cut = dt.datetime(Y, 1, 1, tzinfo=dt.timezone.utc).timestamp() - 20*86400
        for d in (1, -1):
            tr = [(r['X'][m], r['R'][m]) for r in rows if r['d'] == d for m in [r['ok'] & ~np.isnan(r['R']) & (r['t'] < cut)]]
            X = np.vstack([x for x, _ in tr]); y = np.concatenate([v for _, v in tr])
            if len(y) < 3000: continue
            f = ridge(X, y, .02)
            for r in rows:
                if r['d'] == d:
                    m = r['ok'] & (r['y'] == Y); r['pred'][m] = f(r['X'][m])
    P = np.concatenate([r['pred'] for r in rows]); R = np.concatenate([r['R'] for r in rows]); T = np.concatenate([r['t'] for r in rows]); K = np.concatenate([r['K'] for r in rows]); d_ = np.concatenate([np.full(len(r['t']), r['d']) for r in rows])
    m = ~np.isnan(P) & ~np.isnan(R); P, R, T, K, d_ = P[m], R[m], T[m], K[m], d_[m]
    def cl(v, t):       # 按两周聚类的t值,避免把同一段行情重复计数
        if len(v) < 5: return None
        w = (t // (14*86400)).astype(int); u, inv = np.unique(w, return_inverse=True); e = np.bincount(inv, v - v.mean()); return round(float(v.mean() / (math.sqrt((e**2).sum()) / len(v))), 2)
    q = np.quantile(P, np.linspace(0, 1, 11)); q[-1] += 1; dec = np.digitize(P, q[1:-1])
    out = {'time': dt.datetime.now(dt.timezone.utc).isoformat(), 'synthetic': syn, 'symbols': len(D), 'setup': {'stopATR': STOP, 'targetATR': TARGET, 'days': HOR, 'cost': COST}, 'n': int(len(P)),
           'base': {('多' if d > 0 else '空'): {'meanR': round(float(R[d_ == d].mean()), 3), 'win': round(float((K[d_ == d] == 1).mean()), 3), 'stop': round(float((K[d_ == d] == -1).mean()), 3)} for d in (1, -1)},
           'corr': round(float(np.corrcoef(P, R)[0, 1]), 4),
           'deciles': [{'pred': round(float(P[dec == k].mean()), 3), 'real': round(float(R[dec == k].mean()), 3), 't': cl(R[dec == k], T[dec == k]), 'n': int((dec == k).sum())} for k in range(10)]}
    # 可执行版本:每品种同时只持一笔,预测净期望≥门槛才做
    sim = {}
    for th in (0.05, 0.10, 0.15, 0.20):
        tr = []
        for r in rows:
            i = 0
            while i < len(r['t']):
                if r['pred'][i] >= th and not np.isnan(r['R'][i]): tr.append((r['t'][i], r['R'][i], r['s'], r['d'], r['K'][i])); i += max(1, r['H'][i])
                else: i += 1
        if not tr: sim[str(th)] = {'n': 0}; continue
        tr.sort(); v = np.array([x[1] for x in tr]); t = np.array([x[0] for x in tr]); yy = yr(t); eq = np.cumsum(v)
        sim[str(th)] = {'n': len(v), 'meanR': round(float(v.mean()), 3), 't': cl(v, t), 'win': round(float((v > 0).mean()), 3), 'maxDD_R': round(float((np.maximum.accumulate(eq) - eq).max()), 1),
                        'long': round(float(v[[x[3] > 0 for x in tr]].mean()), 3) if any(x[3] > 0 for x in tr) else None, 'short': round(float(v[[x[3] < 0 for x in tr]].mean()), 3) if any(x[3] < 0 for x in tr) else None, 'nShort': int(sum(x[3] < 0 for x in tr)),
                        'byYear': {int(Y): [int((yy == Y).sum()), round(float(v[yy == Y].mean()), 2)] for Y in np.unique(yy)}}
    out['walkForward'] = sim
    # 幸存者偏差检查:个股名单是按"今天热门"挑的,做多会被高估;只看指数/商品/主流币更可信
    broad = {'SOXX','QQQ','SPY','EWY','GC=F','SI=F','BZ=F','CL=F','NG=F','BTC-USD','ETH-USD'}
    out['noStocks'] = {}
    for th in (0.05, 0.10, 0.15):
        tr = []
        for r in rows:
            if r['s'] not in broad: continue
            i = 0
            while i < len(r['t']):
                if r['pred'][i] >= th and not np.isnan(r['R'][i]): tr.append((r['t'][i], r['R'][i], r['d'])); i += max(1, r['H'][i])
                else: i += 1
        v = np.array([x[1] for x in tr]); t = np.array([x[0] for x in tr])
        out['noStocks'][str(th)] = {'n': len(v), 'meanR': round(float(v.mean()), 3) if len(v) else None, 't': cl(v, t) if len(v) else None, 'nShort': sum(x[2] < 0 for x in tr)}
    # 今天的机会:预测净期望排序
    now = []
    for r in rows:
        i = len(r['t']) - 1
        if np.isnan(r['pred'][i]): continue
        now.append({'s': r['s'], 'name': UNIV[r['s']], 'dir': '多' if r['d'] > 0 else '空', 'ev': round(float(r['pred'][i]), 3), 'close': round(float(r['c'][i]), 3), 'atrPct': round(float(r['A'][i]/r['c'][i]*100), 2), 'date': dt.datetime.fromtimestamp(r['t'][i], dt.timezone.utc).strftime('%Y-%m-%d')})
    out['today'] = sorted(now, key=lambda x: -x['ev'])
    if 'SOXX' in D: out['soxs'] = soxs(D['SOXX'])
    return out
def soxs(a, k=80):
    """SOXS(-3倍每日)专项:找历史上状态最接近今天的日子,看之后20天的路径"""
    X, A = feats(a); c = a[:,4]; pc = np.r_[c[0], c[:-1]]; ro, rh, rl, rc = (np.maximum(1 - 3*(a[:,j]/pc - 1), .01) for j in (1, 2, 3, 4))
    n = len(c); ok = [i for i in range(n - 21) if not np.isnan(X[i]).any()]; S = np.nanstd(X[ok], 0); w = np.array([1.5, 1, 1, 1, .7, 1, 1, .7, 1]); dist = (((X[ok] - X[-1])/S*w)**2).sum(1)
    pick = []
    for j in np.argsort(dist):
        if all(abs(ok[j] - p) >= 10 for p in pick): pick.append(ok[j])
        if len(pick) >= k: break
    vr = lambda i: (A[-1]/c[-1])/(A[i]/c[i])      # 把历史波动缩放到今天的水平
    def path(i):
        s = min(2.5, max(.4, vr(i))); g = lambda x: np.maximum(1 + (x - 1)*s, .02); lv = 1.0; P = []
        for j in range(i+1, i+21): P.append((lv*g(ro[j]), lv*g(rl[j]), lv*g(rh[j]), lv*g(rc[j]))); lv *= g(rc[j])
        return P                                    # 开、高、低、收(反向:指数最低=SOXS最高)
    def ev(paths, up, dn, H):
        W = L = 0; v = []
        for P in paths:
            x = None
            for o, hi, lo, cl in P[:H]:
                if lo <= 1 - dn: x = min(o, 1 - dn); L += 1; break
                if hi >= 1 + up: x = 1 + up; W += 1; break
            v.append((x if x else P[H-1][3]) - 1 - .0013 - .0003*H/2)
        v = np.array(v); g = np.random.default_rng(1); bs = np.array([g.choice(v, len(v)).mean() for _ in range(2000)])
        return {'up': up, 'dn': dn, 'days': H, 'pUp': round(W/len(v), 3), 'pDn': round(L/len(v), 3), 'breakeven': round(dn/(up+dn), 3), 'ev': round(float(v.mean()), 4), 'lo': round(float(np.quantile(bs, .1)), 4), 'hi': round(float(np.quantile(bs, .9)), 4)}
    near = [path(i) for i in pick]; allp = [path(i) for i in ok[::7]]; grid = [(.15,.10,5),(.25,.10,10),(.30,.15,10),(.40,.20,20),(.20,.20,10)]
    end = lambda ps, H: np.array([p[H-1][3] - 1 for p in ps]); worst = np.array([min(x[2] for x in p) - 1 for p in near])
    pack = lambda v: {'mean': round(float(v.mean()), 3), 'median': round(float(np.median(v)), 3), 'up': round(float((v > 0).mean()), 3)}
    # 稳健性:换相似日数量,结论是否还在
    robust = {}
    for kk in (30, 50, 80, 150, 250):
        q = []
        for j in np.argsort(dist):
            if all(abs(ok[j] - p) >= 10 for p in q): q.append(ok[j])
            if len(q) >= kk: break
        robust[str(kk)] = {f'{int(g[0]*100)}/{int(g[1]*100)}': [e['pUp'], e['ev'], e['lo']] for g in grid[1:4] for e in [ev([path(i) for i in q], *g)]}
    # 向前检验:历史上每隔5天,只用当时已走完的相似日预测 +25%/-10%/10天 的期望,再看真实结果(都不做波动缩放)
    def real(i, up=.25, dn=.10, H=10):
        lv = 1.0
        for j in range(i+1, i+1+H):
            if lv*rl[j] <= 1 - dn: return min(lv*ro[j], 1 - dn) - 1 - .0028
            if lv*rh[j] >= 1 + up: return up - .0028
            lv *= rc[j]
        return lv - 1 - .0028
    oa = np.array(ok); RR = np.array([real(i) for i in ok]); pr, re_, tt = [], [], []
    for u in range(1500, len(oa), 5):
        h = oa[:u] < oa[u] - 21; Z = X[oa[:u]][h]; sd = Z.std(0) + 1e-9; dd = (((Z - X[oa[u]])/sd*w)**2).sum(1); idx = np.argsort(dd)[:240]
        pr.append(RR[:u][h][idx].mean()); re_.append(RR[u]); tt.append(a[oa[u],0])
    pr, re_, tt = map(np.array, (pr, re_, tt)); qs = np.quantile(pr, [.2,.4,.6,.8]); b = np.digitize(pr, qs)
    wf = {'n': len(pr), 'corr': round(float(np.corrcoef(pr, re_)[0,1]), 3), 'bins': [[round(float(pr[b==z].mean()),4), round(float(re_[b==z].mean()),4), int((b==z).sum())] for z in range(5)],
          'posPred': [int((pr > 0).sum()), round(float(re_[pr > 0].mean()), 4) if (pr > 0).any() else None], 'halves': [round(float(np.corrcoef(pr[x], re_[x])[0,1]), 3) for x in (slice(0, len(pr)//2), slice(len(pr)//2, None))]}
    return {'robust': robust, 'walkForward': wf, 'state': dict(zip(NAMES, [round(float(x), 2) for x in X[-1]])), 'soxxClose': round(float(c[-1]), 2), 'n': len(near), 'dates': [dt.datetime.fromtimestamp(a[i,0], dt.timezone.utc).strftime('%Y-%m-%d') for i in pick[:15]],
            'near': [ev(near, *g) for g in grid], 'all': [ev(allp, *g) for g in grid], 'hold': {str(H): {'near': pack(end(near, H)), 'all': pack(end(allp, H))} for H in (5, 10, 20)},
            'worst20d': {'p35': round(float((worst <= -.35).mean()), 3), 'median': round(float(np.median(worst)), 3)}, 'decay250d_median': round(float(np.median([np.prod(rc[i+1:i+251]) - 1 for i in range(0, n-251, 20)])), 3)}
if __name__ == '__main__':
    o = main(); p = 'edge-selftest.json' if o['synthetic'] else 'data/edge.json'; json.dump(o, open(p, 'w'), ensure_ascii=False, indent=1); print(json.dumps({k: o[k] for k in ('symbols','n','base','corr','deciles','walkForward','noStocks')}, ensure_ascii=False)[:3500])
