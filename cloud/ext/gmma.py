"""顾比均线(EMA 3 5 8 10 12 15 / 30 35 40 45 50 60):快组全在慢组上方→次日开盘买,全在下方→次日开盘卖,只做多。核对帖子例子,并在大名单上和一直持有、简单均线比较。写 data/gmma.json。"""
import os, sys, json; H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'luk.py')).read(); s = s[:s.index("def sma(c, n)")]; exec(s)
r_ = lambda x, n=2: round(float(x), n); FA, SL_ = (3, 5, 8, 10, 12, 15), (30, 35, 40, 45, 50, 60)
def e0(c, n):                                                     # 常见软件的EMA:从第一根开始递推
    a = 2/(n + 1); r = np.empty(len(c)); r[0] = c[0]
    for i in range(1, len(c)): r[i] = a*c[i] + (1 - a)*r[i - 1]
    return r
def st_g(c): f, s = np.stack([e0(c, n) for n in FA]), np.stack([e0(c, n) for n in SL_]); return f.min(0) > s.max(0), f.max(0) < s.min(0)
def st_x(a_, b_): return lambda c: (lambda x, y: (x > y, x < y))(e0(c, a_), e0(c, b_))
def st_200(c): m = np.convolve(c, np.ones(200)/200)[:len(c)]; k = np.arange(len(c)) >= 199; return (c > m) & k, (c < m) & k
def run(a, f, cost, warm=60):
    """返回 逐笔[进日,出日,进价,出价,净收益], 逐日持仓收益"""
    o, c = a[:, 1], a[:, 4]; up, dn = f(c); up[:warm] = False; n = len(c); T = []; pos = None; p = np.zeros(n, bool)
    for i in range(n - 1):
        if pos is None and up[i]: pos = i + 1
        elif pos is not None and dn[i]: T.append((a[pos, 0], a[i + 1, 0], o[pos], o[i + 1], o[i + 1]/o[pos]*(1 - cost)**2 - 1, 0)); p[pos:i + 1] = True; pos = None
    if pos is not None: T.append((a[pos, 0], a[-1, 0], o[pos], c[-1], c[-1]/o[pos]*(1 - cost) - 1, 1)); p[pos:] = True
    T = np.array(T).reshape(-1, 6); r = np.zeros(n); r[1:] = np.where(p[1:] & p[:-1], c[1:]/c[:-1] - 1, 0); en = p & ~np.r_[False, p[:-1]]; r[en] = c[en]/o[en] - 1 - cost
    for x in T[T[:, 5] == 0]: i = int(np.searchsorted(a[:, 0], x[1])); r[i] = o[i]/c[i - 1] - 1 - cost
    return T, r
def show(a, cost, since=None):
    if since: a = a[a[:, 0] >= day(since)]
    T, r = run(a, st_g, cost); hold = a[-1, 4]/a[0, 1]; return {'起': ds(a[0, 0]), '笔': len(T), '赢': int((T[:, 4] > 0).sum()), '策略倍数': r_(np.prod(1 + T[:, 4])), '持有倍数': r_(hold), '现在': '持有' if len(T) and T[-1, 5] else '空仓', '最近几笔': [[ds(x[0]), ds(x[1]), r_(x[2]), r_(x[3]), f'{x[4]*100:.0f}%'] for x in T[-4:]]}
PU = {'2012-2019': ('2012-01-01', '2020-01-01'), '2020-2024': ('2020-01-01', '2025-01-01'), '2025-2026': ('2025-01-01', '2027-01-01')}; PC = {'2019-2022': ('2019-01-01', '2023-01-01'), '2023-2024': ('2023-01-01', '2025-01-01'), '2025-2026': ('2025-01-01', '2027-01-01')}; ME = {'顾比12条': st_g, '一条快线一条慢线(EMA 8/45)': st_x(8, 45), '价格对200日线': st_200}
def study(D, P, cost, ann):
    O = {}
    for nm, f in ME.items():
        G = {k: run(a, f, cost) for k, a in D.items()}; e = {}
        for p, (x, y) in P.items():
            x, y = day(x), day(y); tr, sm, hm, sd, hd, days, eqs, eqh = [], [], [], [], [], [], {}, {}
            for k, a in D.items():
                T, r = G[k]; m = (a[:, 0] >= x) & (a[:, 0] < y)
                if m.sum() < 200: continue
                h = np.r_[0, a[1:, 4]/a[:-1, 4] - 1][m]; q = r[m]; tr += [t[4] for t in T if x <= t[0] < y]; g = lambda z: np.cumprod(1 + np.maximum(z, -.999)); a1, b1 = g(q), g(h); sm.append(a1[-1]); hm.append(b1[-1]); dd = lambda v: (1 - v/np.maximum.accumulate(np.r_[1, v])[1:]).max(); sd.append(dd(a1)); hd.append(dd(b1)); days.append((q != 0).mean())
                for t, u, v in zip(a[m, 0], q, h): eqs.setdefault(t, []).append(u); eqh.setdefault(t, []).append(v)
            tr, sm, hm = map(np.array, (tr, sm, hm)); pf = lambda E: (lambda v: r_(v.mean()/v.std()*ann**.5))(np.array([np.mean(E[t]) for t in sorted(E)])); w = tr[tr > 0].sum(); L_ = np.sort(tr)[::-1]; lg = np.log(np.maximum(1 + tr, 1e-6))
            e[p] = {'品种': len(sm), '笔': len(tr), '胜率%': r_((tr > 0).mean()*100, 0), '每笔平均%': r_(tr.mean()*100, 1), '每笔中位%': r_(np.median(tr)*100, 1), '去掉最好5%后每笔%': r_(L_[len(L_)//20:].mean()*100, 1), '单个品种:策略/持有倍数中位': [r_(np.median(sm)), r_(np.median(hm))], '跑赢持有的%': r_((sm > hm).mean()*100, 0), '赚钱的品种%': r_((sm > 1).mean()*100, 0), '最大回撤中位 策略/持有%': [r_(np.median(sd)*100, 0), r_(np.median(hd)*100, 0)], '持仓时间%': r_(np.mean(days)*100, 0), '等权组合夏普 策略/持有': [pf(eqs), pf(eqh)]}
        O[nm] = e
    return O
if SYN: D = syn(3000, 40, 3); print(json.dumps(study(D, PU, 0, 252), ensure_ascii=False)); sys.exit()
D = us(US + ETF + ['SNDK']); out['帖子例子'] = {k: show(D[k], .0005) for k in ('SNDK', 'MRNA', 'INTC', 'NVDA') if k in D}; out['INTC 不同起点'] = {y: {q: v for q, v in show(D['INTC'], .0005, f'{y}-01-01').items() if q in ('笔', '赢', '策略倍数', '持有倍数')} for y in (2015, 2017, 2018, 2019, 2020, 2021)}; a = D['SNDK']; k = a[:, 0] >= day('2026-06-01'); out['SNDK 6月后最高收盘/日期,卖出后最低'] = [r_(a[k, 4].max()), ds(a[k][a[k, 4].argmax(), 0]), r_(a[k, 4][a[k, 4].argmax():].min()), ds(a[k][a[k, 4].argmax():][a[k, 4][a[k, 4].argmax():].argmin(), 0]), r_(a[-1, 4])]
import yfinance as yf; b = yf.download('BTC-USD', start='2014-09-01', auto_adjust=True, progress=False); b.columns = [x[0] if isinstance(x, tuple) else x for x in b.columns]; B = np.c_[[(x.date() - dt.date(1970, 1, 1)).days for x in b.index], b[['Open', 'High', 'Low', 'Close']].values].astype(float); out['BTC'] = {y: show(B, .001, f'{y}-01-01') for y in (2015, 2017, 2018, 2019, 2020, 2021, 2022)}; json.dump(out, open('data/gmma.json', 'w'), ensure_ascii=False, indent=1)
out['美股'] = study({k: v for k, v in D.items() if k != 'SNDK'}, PU, .0005, 252); C = cr(); out['加密'] = study(C, PC, .001, 365); L = {}
for lab, Q, cst in (('美股', D, .0005), ('加密', C, .001)):         # 快慢缠在一起时不碰 vs 分开时:之后20天收益
    z = {'快在上': [], '缠绕': [], '快在下': []}
    for k, a in Q.items(): u, d_ = st_g(a[:, 4]); f = np.full(len(a), np.nan); f[:-21] = a[21:, 4]/a[1:-20, 1] - 1; j = (np.arange(len(a)) >= 120) & np.isfinite(f) & (a[:, 0] >= day('2020-01-01')); z['快在上'] += list(f[j & u]); z['快在下'] += list(f[j & d_]); z['缠绕'] += list(f[j & ~u & ~d_])
    L[lab] = {k: {'占比%': r_(len(v)/sum(map(len, z.values()))*100, 0), '之后20天平均%': r_(np.mean(v)*100), '上涨%': r_((np.array(v) > 0).mean()*100, 0)} for k, v in z.items()}
out['三种状态之后20天(2020年起)'] = L; json.dump(out, open('data/gmma.json', 'w'), ensure_ascii=False, indent=1)
for k, v in out.items():
    if isinstance(v, dict): print('##', k); [print('  ', a, json.dumps(b, ensure_ascii=False)) for a, b in v.items()]
    else: print(k, json.dumps(v, ensure_ascii=False))
