"""评估"6个量化公式":①订单流不平衡OFI(币安合约逐笔最优报价,完整定义对简化公式);②③4小时模型的概率校准、预期收益扣成本后做不做;⑥按凯利比例定大小;④信号长时间不出的历史频率。
校准只用当年以前的样本外结果。写 data/six.json,不改模型,不下单。"""
import os, sys, io, json, math, zipfile, urllib.request, urllib.error, datetime as dt, warnings
import numpy as np
warnings.filterwarnings('ignore'); H_ = os.path.dirname(os.path.abspath(__file__)); U = dt.timezone.utc; SYN = '--synthetic' in sys.argv; FN = '/tmp/six.json' if SYN else 'data/six.json'; out = {'time': dt.datetime.now(U).isoformat()}
def save(): json.dump(out, open(FN, 'w'), ensure_ascii=False, indent=1, default=float)
r_ = lambda x, n=2: round(float(x), n)
# ---------- 一、OFI
def ofi(pb, qb, pa, qa):
    e = np.zeros(len(pb)); s = np.zeros(len(pb)); b1, b0, a1, a0 = pb[1:], pb[:-1], pa[1:], pa[:-1]
    e[1:] = (b1 >= b0)*qb[1:] - (b1 <= b0)*qb[:-1] - (a1 <= a0)*qa[1:] + (a1 >= a0)*qa[:-1]; s[1:] = np.diff(qb) - np.diff(qa); return e, s, np.r_[False, (b1 != b0) | (a1 != a0)]
def bins(t, pb, qb, pa, qa, w):
    """w 毫秒一格 → 每格 OFI、简化OFI、格内涨跌bp、下一格涨跌bp(晚1秒进场)"""
    e, s, _ = ofi(pb, qb, pa, qa); t0 = t[0]//w*w + w; n = int((t[-1] - t0)//w) - 1; ed = t0 + np.arange(n + 1)*w; i = np.searchsorted(t, ed, 'right') - 1; j = np.searchsorted(t, ed + 1000, 'right') - 1; m = (pb + pa)/2; E = np.cumsum(e); S = np.cumsum(s)
    if n < 20: return None
    return np.diff(E[i])[:-1], np.diff(S[i])[:-1], (np.diff(np.log(m[i]))*1e4)[:-1], (np.log(m[i[2:]]/m[j[1:-1]])*1e4)
def part1():
    import polars as pl; R = {}; D = ['2023-06-15', '2023-08-17', '2023-10-23', '2023-12-05', '2024-01-10', '2024-02-07', '2024-02-28', '2024-03-20']; RAW = {}
    for c in ('BTC', 'ETH', 'SOL'):
        for d in (D if not SYN else D[:3]):
            if SYN:
                g = np.random.default_rng(hash((c, d)) % 2**32); n = 400000; t = np.sort(g.integers(0, 86400000, n)); mv = g.choice([-1, 0, 1], n, p=[.03, .94, .03]); pb = 30000 + np.cumsum(mv)*.1; pa = pb + .1; qb, qa = g.exponential(5, n), g.exponential(5, n)
            else:
                u = f'https://data.binance.vision/data/futures/um/daily/bookTicker/{c}USDT/{c}USDT-bookTicker-{d}.zip'
                try: b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=600).read()
                except Exception as e: R.setdefault('没取到', []).append([c, d, str(e)[:60]]); continue
                z = zipfile.ZipFile(io.BytesIO(b)); q = pl.read_csv(z.read(z.namelist()[0]), columns=['best_bid_price', 'best_bid_qty', 'best_ask_price', 'best_ask_qty', 'transaction_time'], schema_overrides={k: pl.Float64 for k in ('best_bid_price', 'best_bid_qty', 'best_ask_price', 'best_ask_qty')}); t = q['transaction_time'].to_numpy(); k = np.argsort(t, kind='stable'); t = t[k]; pb, qb, pa, qa = [q[x].to_numpy()[k] for x in ('best_bid_price', 'best_bid_qty', 'best_ask_price', 'best_ask_qty')]; del q, b, z
            _, _, ch = ofi(pb, qb, pa, qa); R.setdefault('报价变动占更新%', {}).setdefault(c, []).append(r_(ch.mean()*100, 1)); R.setdefault('更新条数(万)', {}).setdefault(c, []).append(int(len(t)//10000))
            for w, nm in ((10000, '10秒'), (60000, '1分钟'), (300000, '5分钟')):
                x = bins(t, pb, qb, pa, qa, w)
                if x is None: continue
                E, S, r0, r1 = x; th = np.quantile(np.abs(E), .9); q = np.abs(E) >= th; RAW.setdefault((c, nm), []).append([np.corrcoef(E, r0)[0, 1], np.corrcoef(S, r0)[0, 1], np.corrcoef(E, r1)[0, 1], np.corrcoef(S, r1)[0, 1], (np.sign(E)*r1)[q].mean(), (np.sign(E) != np.sign(S))[q].mean(), (np.sign(E)*r1)[np.abs(E) >= np.quantile(np.abs(E), .99)].mean()])
            print(c, d, len(t), flush=True)
    for (c, nm), v in RAW.items(): v = np.array(v); a = v.mean(0); R.setdefault('结果', {})[f'{c} {nm}'] = {'天数': len(v), '和同一时段涨跌相关(完整)': r_(a[0]), '同(简化公式)': r_(a[1]), '和下一时段涨跌相关(完整)': r_(a[2], 3), '同(简化)': r_(a[3], 3), '最强10%跟着做每笔毛bp': r_(a[4]), '最强1%毛bp': r_(a[6]), '几天为正': int((v[:, 4] > 0).sum()), '简化公式方向错%': r_(a[5]*100, 0)}
    out['OFI'] = R; out['OFI说明'] = '来回吃单成本约9bp手续费加滑点;进场晚1秒'; save()
try: part1()
except Exception as e: out['OFI错误'] = repr(e)[:300]; print(repr(e)); save()
# ---------- 二、4小时模型
src = open(os.path.join(H_, '..', 'swing', 'swing.py')).read()
def rep(a, b):
    global src
    assert src.count(a) == 1, a[:60]; src = src.replace(a, b)
rep("            for lab, q in (('全部'", "            if k == '平均': PP.append((y, a0, a1, sel, P.copy(), th[k]))\n            for lab, q in (('全部'"); rep("    g, th, M = fit(int(t[-1]) + 10**9)", "    globals()['L'] = dict(locals()); return\n    g, th, M = fit(int(t[-1]) + 10**9)"); rep("NOW = int(time.time())//86400*86400", "NOW = int(time.time())//3600*3600")
S = {'__name__': 'swing', 'PP': []}; exec(compile(src, 'swing', 'exec'), S); S['live'](); L = S['L']; Y, G, t, N, sg, ok = [L[k] for k in ('Y', 'G', 't', 'N', 'sg', 'ok')]; SIDE = S['SIDE']; C = S['C']; K = len(C); weekly = S['weekly']; ts = S['ts']; Hh = 4
P = np.full(Y.shape, np.nan); TH = np.full(N, np.nan); YR = np.zeros(N, int)
for y, a0, a1, sel, p, th in S['PP']: m = (t >= a0) & (t < a1); P[m] = np.where(sel[m], p[m], np.nan); TH[m] = th; YR[m] = y
vol = sg*2; gd = ok & np.isfinite(P); E = np.full(P.shape, np.nan); PU = np.full(P.shape, np.nan); info = {}
from sklearn.linear_model import LogisticRegression
for y in sorted(set(YR[YR > 0]))[1:]:
    tr = gd & ((YR > 0) & (YR < y))[:, None]; x, z = P[tr], np.clip((Y/vol)[tr], -5, 5); b = (x*z).sum()/(x*x).sum(); lr = LogisticRegression(C=1e6).fit(x[:, None], Y[tr] > 0); te = (YR == y)[:, None] & gd; E[te] = b*P[te]*np.broadcast_to(vol, P.shape)[te]; PU[te] = lr.predict_proba(P[te][:, None])[:, 1]; x, z = P[te], np.clip((Y/vol)[te], -5, 5); info[int(y)] = {'以前数据估的斜率': r_(b, 4), '当年实际斜率': r_((x*z).sum()/(x*x).sum(), 4)}
out['模型斜率(实际/预估=1才算准)'] = info; T2 = np.broadcast_to(t[:, None], P.shape); C2 = 2*np.broadcast_to(SIDE, P.shape); net = lambda d: d*(Y - G) - C2
def ci(v, tt): u, iv = np.unique(tt//604800, return_inverse=True); s, n = np.bincount(iv, v), np.bincount(iv); g = np.random.default_rng(0).integers(0, len(u), (1500, len(u))); return [r_(q) for q in np.percentile(s[g].sum(1)/n[g].sum(1), [2.5, 97.5])]
q = np.isfinite(E); con = np.maximum(PU, 1 - PU); hit = np.where(PU > .5, Y > 0, Y <= 0); cal = []
for a, b in ((.5, .51), (.51, .52), (.52, .53), (.53, .55), (.55, .6), (.6, 1.)):
    m = q & (con >= a) & (con < b)
    if m.sum() > 200: cal.append({'模型说的概率%': r_(con[m].mean()*100, 1), '实际%': r_(hit[m].mean()*100, 1), '实际95%区间': ci(hit[m]*100., T2[m]), '次数': int(m.sum())})
out['概率校准'] = cal; ed = []; nE = np.abs(E) - C2
for a, b in ((-1, -5e-4), (-5e-4, 0), (0, 5e-4), (5e-4, 1e-3), (1e-3, 2e-3), (2e-3, 1)):
    m = q & (nE >= a) & (nE < b)
    if m.sum() > 100: v = net(np.sign(E))[m]*1e4; ed.append({'预期净bp': r_(nE[m].mean()*1e4, 1), '实际净bp': r_(v.mean(), 1), '95%区间': ci(v, T2[m]), '次数': int(m.sum())})
out['预期净收益对实际'] = ed
def run(mask, w):
    R = []; d = np.sign(P); n = net(d)
    for j in range(K):
        f = -1
        for i in np.flatnonzero(mask[:, j]):
            if i >= f: R.append((t[i] + 3600*(Hh + 1), n[i, j]*w[i, j]/K, n[i, j], w[i, j])); f = i + Hh
    return np.array(R)
def per(R):
    o = {}
    for nm, a, b in (('23-24', ts(2023), ts(2025)), ('25-26', ts(2025), int(t[-1]))): r = R[(R[:, 0] >= a) & (R[:, 0] < b)] if len(R) else R; o[nm] = {'笔': len(r), '每笔净bp': r_(r[:, 2].mean()*1e4, 1), '平均仓位': r_(r[:, 3].mean()), **{k: v for k, v in weekly(r[:, 0], r[:, 1], a, b).items() if k != '最差周%'}} if len(r) > 5 else {'笔': len(r)}
    return o
one = np.ones(P.shape); var = vol**2*1.2; kel = np.clip(.25*np.where(q, nE, 0)/var, 0, 1); base = q & (np.abs(P) > TH[:, None]); inv = np.clip(np.nanmedian(vol)/vol, .2, 1); W = {'现在的做法(最强2%,固定大小)': (base, one), '预期扣成本后为正就做': (q & (nE > 0), one), '最强2%且预期为正': (base & (nE > 0), one), '预期超过成本两倍': (q & (nE > C2), one), '最强2%,四分之一凯利': (base & (kel > 0), kel), '预期为正就做,四分之一凯利': (q & (nE > 0), kel), '最强2%,只按波动缩放': (base, inv)}; out['做法对比'] = {k: per(run(*v)) for k, v in W.items()}; save()
# 信号长时间不出:历史上任意142小时窗口里 |P|>门槛 一次都没有的比例
any_ = (np.where(np.isfinite(P), np.abs(P), 0) > np.nan_to_num(TH, nan=9e9)[:, None]).any(1); m = YR > 0; a = any_[m]; c = np.cumsum(np.r_[0, a]); w = 142; z = c[w:] - c[:-w]; mx = np.where(np.isfinite(P), np.abs(P), 0).max(1)[m]/TH[m]; out['142小时没有信号'] = {'历史占比%': r_((z == 0).mean()*100, 1), '分年%': {int(y): r_(((z == 0)[YR[m][w - 1:] == y]).mean()*100, 1) for y in sorted(set(YR[m]))}, '最近一次有信号': dt.datetime.fromtimestamp(int(t[m][np.flatnonzero(a)[-1]]) + 3600 + 28800, U).strftime('%m-%d %H:%M'), '最近142小时最强/门槛': r_(mx[-142:].max()), '最近142小时中位波动/历史中位': r_(np.nanmedian(sg[-142:])/np.nanmedian(sg[m]))}
save(); print(json.dumps(out, ensure_ascii=False, default=float))
