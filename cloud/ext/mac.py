"""评估:1小时MA20定方向,5分钟MA5/MA20交叉进场,ADX>20过滤,ATR止损,反向交叉离场;每币同时一笔,不补仓。
5分钟K线,2022年至今;收盘确认、下一根开盘成交;1小时均线只用已收完的小时。写 data/mac.json,不下单。"""
import os, sys, json; H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'orb.py')).read(); s = s[:s.index('def one(c, a, btc):')].replace("/1m/{c}USDT-1m-", "/5m/{c}USDT-5m-").replace('//60000)', '//300000)').replace('T0//60;', 'T0//300;').replace('(T1 - T0)//60;', '(T1 - T0)//300;').replace('.timestamp()) - T0)//60;', '.timestamp()) - T0)//300;'); assert s.count('//300') == 4, s.count('//300'); exec(s)
def rma(x, n):
    r = np.full(len(x), np.nan); a = 1/n; f = np.flatnonzero(np.isfinite(x)); e = np.nan
    if not len(f): return r
    y = x.tolist(); out_ = [np.nan]*len(y)
    for i in range(f[0], len(y)):
        v = y[i]
        if v == v: e = v if e != e else e + a*(v - e)
        out_[i] = e
    return np.array(out_)
def ma(x, n): f = np.isfinite(x); m = mean(x, n); k = mean(f*1., n); return np.where(k > .999, m, np.nan)
def ind(h, l, p, n=14): pc = lag(p, 1); tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))); u, d = h - lag(h, 1), lag(l, 1) - l; pd, md = np.where((u > d) & (u > 0), u, 0.), np.where((d > u) & (d > 0), d, 0.); at = rma(tr, n); a, b = rma(pd, n)/at, rma(md, n)/at; return at, rma(100*np.abs(a - b)/np.maximum(a + b, 1e-12), n)
def trade(o, h, l, p, E, D, at, x, k, cost):
    """E=信号那根(收盘确认),x=交叉方向序列(反向交叉那根收盘后下一根开盘离场),k=ATR倍数(None=不设止损)"""
    n = len(o); R = []; free = 0; up, dn = np.flatnonzero(x > 0), np.flatnonzero(x < 0)
    for i, d in zip(E, D):
        if i + 1 < free or i + 2 >= n or not np.isfinite(o[i + 1]*at[i]): continue
        e = o[i + 1]; z = dn if d > 0 else up; q = np.searchsorted(z, i, 'right'); j = (z[q] + 1) if q < len(z) else n - 1; j = min(j, n - 1); hit = 0; ex = o[j]
        if k is not None:
            st = e - d*k*at[i]; w = (l[i + 1:j] <= st) if d > 0 else (h[i + 1:j] >= st)
            if w.any(): j = i + 1 + int(w.argmax()); ex = st if (o[j] - st)*d > 0 else o[j]; hit = 1
        if np.isfinite(ex): R.append((i, (ex/e - 1)*d - cost, hit, j - i - 1))
        free = j
    return np.array(R).reshape(-1, 4)
def one(c, a):
    o, h, l, p, v = a.T; m = len(o)//12*12; hc = p[:m].reshape(-1, 12)[:, 11]; h20 = ma(hc, 20); up1 = np.where(np.isfinite(h20), np.sign(hc - h20), 0); sl1 = np.nan_to_num(np.sign(h20 - lag(h20, 1))); ix = np.arange(len(o)); hh = (ix + 1)//12 - 1; g = lambda z: np.where(hh >= 0, z[np.clip(hh, 0, len(z) - 1)], 0); dr, ds = g(up1), g(sl1)     # 第 i 根收盘时,最近收完的那个小时
    f, sw = ma(p, 5), ma(p, 20); s_ = np.sign(f - sw); x = np.where((s_ > 0) & (lag(s_, 1) <= 0), 1, np.where((s_ < 0) & (lag(s_, 1) >= 0), -1, 0)); at, adx = ind(h, l, p); G = {}; T = lambda z, k=2., xx=x, cost=COST[c]: trade(o, h, l, p, np.flatnonzero(z), z[np.flatnonzero(z)], at, xx, k, cost)
    A = x*(dr == x)*(adx > 20); G['原版(ATR×2)'] = T(A); G['ATR×1.5'] = T(A, 1.5); G['ATR×3'] = T(A, 3.); G['不设止损'] = T(A, None); G['去掉ADX'] = T(x*(dr == x)); G['去掉1小时方向'] = T(x*(adx > 20)); G['只剩均线交叉'] = T(x); G['ADX>30'] = T(x*(dr == x)*(adx > 30)); G['1小时方向改看MA20斜率'] = T(x*(ds == x)*(adx > 20)); G['只做多'] = T(A*(A > 0)); G['只做空'] = T(A*(A < 0)); G['反着做'] = T(-A, 2., -x); G['挂单成交(单边0.018%,假设每次都成交)'] = T(A, 2., x, 3.6e-4)
    r = np.random.default_rng(3 + C.index(c)); n = int((A != 0).sum()); q = np.sort(r.choice(np.arange(300, len(o) - 300), n, replace=False)); B = np.zeros(len(o), int); B[q] = np.where(s_[q] == 0, 1, s_[q]); G['对照:随机时间,顺着均线方向'] = T(B)
    if c == 'BTC':
        for tf, nm in ((3, '15分钟'), (12, '1小时'), (48, '4小时')): m = len(o)//tf*tf; b = a[:m].reshape(-1, tf, 5); O, H, L, P = b[:, 0, 0], b[:, :, 1].max(1), b[:, :, 2].min(1), b[:, -1, 3]; F, S = ma(P, 5), ma(P, 20); z = np.sign(F - S); y = np.where((z > 0) & (lag(z, 1) <= 0), 1, np.where((z < 0) & (lag(z, 1) >= 0), -1, 0)); big = P[:len(P)//12*12].reshape(-1, 12)[:, 11]; b20 = ma(big, 20); w = np.where(np.isfinite(b20), np.sign(big - b20), 0); k = (np.arange(len(P)) + 1)//12 - 1; dd = np.where(k >= 0, w[np.clip(k, 0, len(w) - 1)], 0); at_, ax = ind(H, L, P); e = np.flatnonzero(y*(dd == y)*(ax > 20)); BIG[nm] = (trade(O, H, L, P, e, y[e], at_, y, 2., COST[c]), tf)
    return G
def st(X, gross=0):
    if len(X) < 20: return {'笔': len(X)}
    v = X[:, 1]; w = (X[:, 0]//2016).astype(int); u, iv = np.unique(w, return_inverse=True); s, n = np.bincount(iv, v), np.bincount(iv); g = np.random.default_rng(0).integers(0, len(u), (2000, len(u))); b = s[g].sum(1)/n[g].sum(1); return {'笔': len(X), '胜率%': r_((v > 0).mean()*100, 1), '毛利bp': r_((v.mean() + gross)*1e4, 1), '净bp': r_(v.mean()*1e4, 1), '净bp95%区间': [r_(q*1e4, 1) for q in np.percentile(b, [2.5, 97.5])], '赚亏比': r_(v[v > 0].mean()/-v[v <= 0].mean()), '止损%': r_(X[:, 2].mean()*100, 0), '持有中位分钟': r_(np.median(X[:, 3])*5, 0), '累计%(每笔满仓1倍,单利)': r_(v.sum()*100, 0)}
BIG = {}; ALL = {}
with ThreadPoolExecutor(3) as pp:
    for c, a in zip(C, pp.map(load, C)):
        for k, X in one(c, a).items(): ALL.setdefault(k, {})[c] = X
        print(c, len(ALL['原版(ATR×2)'][c]), flush=True)
two = lambda X, g, q=1: {'22-24': st(X[X[:, 0]*q < P1], g), '25-26': st(X[X[:, 0]*q >= P1], g)}
out['BTC'] = {k: two(G['BTC'], 3.6e-4 if '挂单' in k else COST['BTC']) for k, G in ALL.items()}; out['BTC 换大周期(方向周期=12倍)'] = {k: two(X, COST['BTC'], tf) for k, (X, tf) in BIG.items()}
def pool(G, k): Z = []; [Z.append(np.c_[X[:, 0], X[:, 1] + (3.6e-4 if '挂单' in k else COST[c]), X[:, 2:]]) for c, X in G.items()]; return np.concatenate(Z)
out['11个币合计 [笔,毛利bp,净bp] 22-24/25-26'] = {k: [[int(m.sum()), r_(Z[m, 1].mean()*1e4, 1), r_(N_[m, 1].mean()*1e4, 1)] for m in (Z[:, 0] < P1, Z[:, 0] >= P1)] for k, G in ALL.items() for Z, N_ in [(pool(G, k), np.concatenate(list(G.values())))]}
out['原版 分币净bp 22-24/25-26'] = {c: [r_(X[X[:, 0] < P1, 1].mean()*1e4, 1), r_(X[X[:, 0] >= P1, 1].mean()*1e4, 1)] for c, X in ALL['原版(ATR×2)'].items() if len(X)}
X = ALL['原版(ATR×2)']['BTC']; e = np.cumprod(1 + X[X[:, 0] >= P1, 1]); out['BTC 原版 2025年起 100变成'] = {f'{q}倍': r_(100*float(np.prod(np.maximum(1 + q*X[X[:, 0] >= P1, 1], 0))), 2) for q in (1, 5, 10)}
json.dump(out, open('/tmp/mac.json' if SYN else 'data/mac.json', 'w'), ensure_ascii=False, indent=1)
for k, v in out.items():
    if isinstance(v, dict): print('##', k); [print('  ', a, json.dumps(b, ensure_ascii=False)) for a, b in v.items()]
