"""三层清算引力规则评估:①级联清算 ②CVD吸收 ③盈亏比;另测“清算引力”能不能预测价格。只读,写 data/liq.json。
清算代理=同一个5分钟里价格急动且持仓量(USDT合约)骤降;用币本位真实清算(2023-06~2024-10)校准。--synthetic 用随机行情自检。"""
import sys, json, io, zipfile, time, urllib.request as U, traceback, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
SYN = '--synthetic' in sys.argv; OUT = {}; FEE = .0009; C = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'DOGE'] if not SYN else ['BTC', 'ETH']; B0 = 'https://data.binance.vision/data/futures/'
r_ = lambda x, k=3: None if x is None or not np.isfinite(x) else round(float(x), k)
def save(): json.dump(OUT, open('data/liq.json' if not SYN else '/tmp/liq-syn.json', 'w'), ensure_ascii=False, indent=1, default=float)
def sec(n, f):
    t = time.time()
    try: OUT[n] = f()
    except Exception as e: traceback.print_exc(); OUT[n] = '失败 ' + repr(e)[:300]
    print('##', n, round(time.time() - t), '秒', json.dumps(OUT[n], ensure_ascii=False, default=float)[:2500], flush=True); save()
def get(u, t=60):
    for i in range(3):
        try: return U.urlopen(U.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=t).read()
        except Exception as e:
            if '404' in str(e) or i == 2: return None
            time.sleep(2)
def csvz(u):
    b = get(u)
    if not b: return None
    z = zipfile.ZipFile(io.BytesIO(b)); return pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False)
def load(c):
    if SYN:
        rng = np.random.default_rng(len(c) + ord(c[0])); n = 1440*900; idx = pd.date_range('2022-01-01', periods=n, freq='1min'); v = .0006*np.exp(.5*np.repeat(rng.standard_normal(n//60), 60)); l = np.cumsum(rng.standard_normal(n)*v); p = 30000*np.exp(l); o = np.r_[p[0], p[:-1]]; w = np.abs(rng.standard_normal(n))*v*.5; q = 1e7*np.exp(.4*rng.standard_normal(n)); tb = q*(.5 + .1*np.tanh(rng.standard_normal(n)))
        k = pd.DataFrame({'o': o, 'h': np.maximum(o, p)*(1 + w), 'l': np.minimum(o, p)*(1 - w), 'c': p, 'q': q, 'tb': tb}, index=idx); i5 = idx[4::5] + pd.Timedelta(minutes=1); m = len(i5); oi = 1e5*np.exp(np.cumsum(rng.standard_t(3, m)*.0015 - .00002)); return k, pd.Series(oi, index=i5)
    ms = [str(x)[:7] for x in pd.period_range('2021-12' if c != 'BTC' else '2020-09', '2026-12', freq='M')]; ds = [f'{x:%Y-%m-%d}' for x in pd.date_range('2021-12-01' if c != 'BTC' else '2020-09-01', '2027-01-01')]; s = c + 'USDT'
    with ThreadPoolExecutor(40) as ex:
        K = list(ex.map(lambda m: csvz(f'{B0}um/monthly/klines/{s}/1m/{s}-1m-{m}.zip'), ms)) + list(ex.map(lambda d: csvz(f'{B0}um/daily/klines/{s}/1m/{s}-1m-{d}.zip'), ['2027-01-01'])); O = list(ex.map(lambda d: csvz(f'{B0}um/daily/metrics/{s}/{s}-metrics-{d}.zip'), ds))
    k = pd.concat([x for x in K if x is not None]); k = k[pd.to_numeric(k[0], errors='coerce').notna()].astype(float); t = k[0].values; t = np.where(t > 1e14, t/1000, t); k = pd.DataFrame({'o': k[1].values, 'h': k[2].values, 'l': k[3].values, 'c': k[4].values, 'q': k[7].values, 'tb': k[10].values}, index=pd.to_datetime(t, unit='ms')); k = k[~k.index.duplicated()].sort_index(); k = k.reindex(pd.date_range(k.index[0], k.index[-1], freq='1min')); k['c'] = k.c.ffill(); [k.__setitem__(a, k[a].fillna(k.c)) for a in 'ohl']; k[['q', 'tb']] = k[['q', 'tb']].fillna(0)
    o = pd.concat([x[[0, 2]] for x in O if x is not None]); o = o[o[0] != 'create_time']; z = pd.Series(pd.to_numeric(o[2], errors='coerce').values, index=pd.to_datetime(o[0].values)).dropna(); z = z[z > 0]; z.index = z.index.round('5min'); return k, z[~z.index.duplicated()].sort_index()
D = {}
def prep():
    o = {}
    for c in C:
        k, oi = load(c); g = k.resample('5min'); b = pd.DataFrame({'o': g.o.first(), 'h': g.h.max(), 'l': g.l.min(), 'c': g.c.last(), 'q': g.q.sum(), 'cvd': g.tb.sum()*2 - g.q.sum()}); b.index += pd.Timedelta(minutes=5)       # 时间=收完的时刻
        b['oi'] = oi.reindex(b.index); b['doi'] = b.oi.diff(); b['r'] = b.c/b.o - 1; b['usd'] = -b.doi*b.c; tr = (b.h - b.l).rolling(288).mean(); b['atr'] = tr.shift(1); D[c] = (k, b); o[c] = [str(k.index[0])[:10], str(k.index[-1])[:16], len(oi), '持仓缺口%', r_(b.oi.isna().mean()*100, 1)]
    return o
sec('数据', prep)
wkid = lambda T: (T.values.astype('datetime64[D]').astype(int)//7)
def st(v, T):
    v = np.asarray(v, float); ok = np.isfinite(v); v = v[ok]; w = wkid(pd.DatetimeIndex(T)[ok])
    if len(v) < 8: return [len(v), r_(v.mean()) if len(v) else None]
    m = v.mean(); u = pd.Series(v - m).groupby(w).sum(); return [len(v), r_(m), r_((v > 0).mean()*100, 0), r_(m/(np.sqrt((u**2).sum())/len(v)), 2)]
# 事件:5分钟里跌(涨)≥k倍ATR 且持仓名义金额减少≥门槛。d=+1 多头被清(之后做多),-1 空头被清(之后做空)
def events(c, usd, k=1.5, cool=12, noliq=False, rel=None):
    k1, b = D[c]; big = (b.r.abs()*b.o > k*b.atr); drop = b.usd/(b.oi*b.c); m = big & ((b.usd >= usd) if rel is None else (drop >= rel)) if not noliq else big & (b.doi > 0); i = np.flatnonzero(m.values); o = []; last = -99
    for x in i:
        if x - last >= cool and 300 < x < len(b) - 300: o.append((x, 1 if b.r.iloc[x] < 0 else -1)); last = x
    return o
def sim(k1, t, d, entry, stop, tgt, hrs=24):                     # 从 t 开始逐分钟;同一分钟先算止损
    i = k1.index.get_loc(t) if t in k1.index else None
    if i is None: return None
    s = slice(i, i + hrs*60); H, L, c_ = k1.h.values[s], k1.l.values[s], k1.c.values[s]; R = abs(entry - stop)
    if not len(H): return None
    a = np.flatnonzero(L <= stop if d > 0 else H >= stop); z = np.flatnonzero(H >= tgt if d > 0 else L <= tgt); a = a[0] if len(a) else 10**9; z = z[0] if len(z) else 10**9
    x = stop if a <= z and a < 10**9 else tgt if z < 10**9 else c_[-1]; return (d*(x - entry) - FEE*entry)/R
def absorb(b, x, d, kind, maxw=12):                # 级联后1小时内,最近3根5分钟:①价不再走、主动盘仍在打(被动接住)②主动盘反过来了且价格站住
    cv, cl, lo, hi = b.cvd.values, b.c.values, b.l.values, b.h.values; ext = lo[x] if d > 0 else hi[x]
    for j in range(x + 1, x + 1 + maxw):
        ext = min(ext, lo[j]) if d > 0 else max(ext, hi[j])
        if j < x + 3: continue
        dc = cv[j - 2:j + 1].sum()*d; dp = (cl[j] - cl[j - 3])*d
        if dp >= 0 and ((kind == '被动接住' and dc < 0) or (kind == '主动转向' and dc > 0) or kind == '任一'): return j, ext
    return None
def trades(c, ev, kind, mode):
    k1, b = D[c]; T, V, S = [], [], []
    for x, d in ev:
        if kind is None: j, ext = x, (b.l.iloc[x] if d > 0 else b.h.iloc[x])
        else:
            a = absorb(b, x, d, kind)
            if a is None: continue
            j, ext = a
        e = b.c.iloc[j]; A = b.atr.iloc[j]; stop = ext - d*.25*A
        if (e - stop)*d < .5*A: stop = e - d*.5*A
        R = abs(e - stop)
        if mode == '目标2.5R': tg = e + d*2.5*R
        elif mode == '回到级联起点且≥2.5R':
            tg = b.o.iloc[x]
            if (tg - e)*d < 2.5*R: continue
        elif mode == '目标1R': tg = e + d*R
        v = sim(k1, b.index[j], d, e, stop, tg)
        if v is not None and np.isfinite(v): T.append(b.index[j]); V.append(v); S.append(R/e)
    return T, V, S
def pool(usd, kind, mode, coins=None, side=0, **kw):
    T, V, S = [], [], []
    for c in coins or C:
        ev = [(x, d) for x, d in events(c, usd, **kw) if side == 0 or d == side]; a = trades(c, ev, kind, mode); T += a[0]; V += a[1]; S += a[2]
    return pd.DatetimeIndex(T), np.array(V), np.array(S)
def show(T, V, S):
    o = {'[笔数,每笔R(扣费),赢%,t]': st(V, T)}
    if len(V) > 20: y = T.year.values; o.update({'2020-24': st(V[y < 2025], T[y < 2025]), '2025-26': st(V[y >= 2025], T[y >= 2025]), '止损距离中位%': r_(np.median(S)*100, 2), '手续费占R': r_(FEE/np.median(S), 2), '每笔亏44U口径 总盈亏U': r_(V.sum()*44, 0)})
    return o
def gates():
    o = {}
    for coins, nm in ((['BTC'], 'BTC'), (C, '6个币')):
        for usd in (8e6, 3e7, 1e8):
            if nm != 'BTC' and usd == 1e8: continue
            o[f'{nm} 只过关1(>{usd/1e6:.0f}百万)'] = show(*pool(usd, None, '目标2.5R', coins))
            for kind in ('被动接住', '主动转向'): o[f'{nm} 关1+关2 {kind}(>{usd/1e6:.0f}百万),目标2.5R'] = show(*pool(usd, kind, '目标2.5R', coins))
            o[f'{nm} 三关全过 被动接住(>{usd/1e6:.0f}百万),回起点且≥2.5R'] = show(*pool(usd, '被动接住', '回到级联起点且≥2.5R', coins)); o[f'{nm} 三关全过 主动转向(>{usd/1e6:.0f}百万),回起点且≥2.5R'] = show(*pool(usd, '主动转向', '回到级联起点且≥2.5R', coins))
        for kind in ('被动接住', '主动转向'): o[f'{nm} 对照:同样急动但持仓没减,{kind},2.5R'] = show(*pool(0, kind, '目标2.5R', coins, noliq=True))
        for rel in (.01, .02, .03): o[f'{nm} 关1改成持仓减≥{rel*100:.0f}% + 被动接住,2.5R'] = show(*pool(0, '被动接住', '目标2.5R', coins, rel=rel)); o[f'{nm} 关1改成持仓减≥{rel*100:.0f}% + 主动转向,2.5R'] = show(*pool(0, '主动转向', '目标2.5R', coins, rel=rel))
        for sd, l in ((1, '只做多'), (-1, '只做空')): o[f'{nm} {l} 关1+被动接住(>8百万)2.5R'] = show(*pool(8e6, '被动接住', '目标2.5R', coins, side=sd))
    return o
sec('1 逐关回测', gates)
def fwd():                                       # 不设止损止盈,看级联后价格往回走多少(bp)
    o = {}
    for nm, kw in (('持仓减>8百万', {'usd': 8e6}), ('持仓减>3千万', {'usd': 3e7}), ('持仓减≥2%', {'usd': 0, 'rel': .02}), ('持仓减≥3%', {'usd': 0, 'rel': .03}), ('急动但持仓没减', {'usd': 0, 'noliq': True})):
        for cs, l in ((['BTC'], 'BTC'), (C, '6币')):
            T, R = [], {h: [] for h in (3, 12, 48, 288)}
            for c in cs:
                b = D[c][1]; cl = b.c.values
                for x, d in events(c, **kw): T.append(b.index[x]); [R[h].append((cl[x + h]/cl[x] - 1)*d*1e4) for h in R]
            T = pd.DatetimeIndex(T); o[f'{l} {nm}'] = {n: st(R[h], T) for h, n in ((3, '15分'), (12, '1时'), (48, '4时'), (288, '24时'))}
    return o
sec('2 级联后反弹(bp,没扣费)', fwd)
def freq():
    o = {}
    for c in C:
        b = D[c][1]; y = b.index.year; o[c] = {str(u): {'>8百万/天': r_(len([1 for x, d in events(c, 8e6) if b.index[x].year == u])/max((y == u).sum()/288, 1), 2), '5分钟持仓减>8百万(不看价格)/天': r_(((b.usd > 8e6) & (y == u)).sum()/max((y == u).sum()/288, 1), 1)} for u in sorted(set(y)) if (y == u).sum() > 288*20}
    return o
sec('3 门槛多常见', freq)
def grav():                                       # 用持仓增加+常见杠杆推算清算地图,检验引力公式
    o = {}; L = [(10, .3), (25, .3), (50, .25), (100, .15)]
    for c in (['BTC', 'ETH', 'SOL'] if not SYN else ['BTC']):
        b = D[c][1]; b = b[b.oi.notna().cummax()]; lp = np.log(b.c.values); hi, lo = np.log(b.h.values), np.log(b.l.values); d = np.nan_to_num(b.doi.values*b.c.values); S = .001; z0 = lp.min() - .3; n = int((lp.max() + .3 - z0)/S) + 2; G = np.zeros(n); f = 1.; gr = 2**(1/(7*288)); off = [(int(round(np.log(1 - 1/l + .004)/S)), int(round(np.log(1 + 1/l - .004)/S)), w) for l, w in L]; ix = ((lp - z0)/S).astype(int); ih = ((hi - z0)/S).astype(int); il = ((lo - z0)/S).astype(int); W = 100; dist = np.arange(1, W + 1)*S; rows = []; mag = []; N = len(lp)
        for i in range(N):
            f *= gr; G[il[i]:ih[i] + 1] = 0
            if f > 1e80: G /= f; f = 1.
            if d[i] > 0:
                v = d[i]*f/2
                for a, u, w in off: G[ix[i] + a] += v*w; G[ix[i] + u] += v*w
            if i % 12 == 0 and i > 288*30 and i + 288 < N:
                p = ix[i]; up = G[p + 1:p + W + 1]; dn = G[p - W:p][::-1]; A, B = (up/dist).sum(), (dn/dist).sum()
                if A + B > 0: rows.append((i, (A - B)/(A + B)))
                if i % 288 == 0:                      # 最大的一堆 vs 对面同样距离,先碰到哪个
                    q = np.r_[dn[9:50], up[9:50]]; k = q.argmax()
                    if q[k] > 0:
                        sd = 1 if k >= 41 else -1; ds = (k % 41 + 10)*S; e = min(N, i + 1 + 288*14); h = np.flatnonzero(hi[i + 1:e] >= lp[i] + ds); l = np.flatnonzero(lo[i + 1:e] <= lp[i] - ds); h = h[0] if len(h) else 10**9; l = l[0] if len(l) else 10**9
                        if h != l: mag.append((i, 1 if (h < l) == (sd > 0) else 0, ds))
        I = np.array([r[0] for r in rows]); g = np.array([r[1] for r in rows]); T = b.index[I]; q = {}
        for h, nm in ((12, '1时'), (48, '4时'), (288, '24时')):
            f_ = (lp[I + h] - lp[I])*1e4; u = f_ - f_.mean(); x = (g - g.mean())*u; hiq, loq = g >= np.quantile(g, .9), g <= np.quantile(g, .1); q[nm] = {'相关': r_(np.corrcoef(g, f_)[0, 1]), '相关t(按周)': st(x, T)[-1], '跟着引力方向做 bp[次,均,赢%,t]': st(np.sign(g)*f_, T), '引力最强向上10% bp': st(f_[hiq], T[hiq]), '引力最强向下10% bp': st(f_[loq], T[loq]), '平时均值bp': r_(f_.mean(), 1)}
        m = np.array([x[1] for x in mag], float); tm = b.index[[x[0] for x in mag]]; y = st(m - .5, tm); o[c] = {'引力预测': q, '先碰到最大清算堆(对照=对面同样距离,应为50%)': [len(m), r_(m.mean()*100, 1), 't', y[-1], '距离中位%', r_(np.median([x[2] for x in mag])*100, 1)]}
    return o
sec('4 清算引力', grav)
def real():                                      # 真实清算:币安币本位 BTC,2023-06-25~2024-10-14
    ds = [f'{x:%Y-%m-%d}' for x in pd.date_range('2023-06-25', '2024-10-14')]
    with ThreadPoolExecutor(30) as ex: L = [x for x in ex.map(lambda d: csvz(f'{B0}cm/daily/liquidationSnapshot/BTCUSD_PERP/BTCUSD_PERP-liquidationSnapshot-{d}.zip'), ds) if x is not None]
    q = pd.concat(L); q = q[q[0] != 'time']; q = q.drop_duplicates(); t = pd.to_datetime(q[0].astype(float), unit='ms'); u = pd.to_numeric(q[9]).values*100; s = pd.Series(np.where(q[1].values == 'SELL', u, 0), index=t).resample('5min').sum(); z = pd.Series(np.where(q[1].values == 'BUY', u, 0), index=t).resample('5min').sum(); s.index += pd.Timedelta(minutes=5); z.index += pd.Timedelta(minutes=5); k1, b0 = D['BTC']; b = b0[s.index[0]:s.index[-1]].copy(); b['ll'] = s.reindex(b.index).fillna(0); b['sl'] = z.reindex(b.index).fillna(0); pos = {t: i for i, t in enumerate(b0.index)}; o = {'5分钟真实清算分位(万U,只币本位)': {str(p): r_((b.ll + b.sl).quantile(p)/1e4, 1) for p in (.9, .99, .999, .9999)}, '和持仓减少的秩相关(跌时多头清算)': r_(b.ll[b.r < 0].corr(b.usd[b.r < 0], method='spearman'))}
    for th in (2.5e5, 1e6, 3e6):
        ev = []; last = None
        for t, a, c_ in zip(b.index, b.ll.values, b.sl.values):
            if max(a, c_) >= th and (last is None or (t - last).total_seconds() >= 3600): ev.append((pos[t], 1 if a > c_ else -1)); last = t
        pr = {x for x, d in events('BTC', 8e6)}; cl = b0.c.values; T = b0.index[[x for x, d in ev]]; w = {n: st([(cl[x + h]/cl[x] - 1)*d*1e4 for x, d in ev], T) for h, n in ((3, '15分'), (12, '1时'), (48, '4时'), (288, '24时'))}; x1 = {}
        for kind in ('被动接住', '主动转向'):
            for mode in ('目标2.5R', '回到级联起点且≥2.5R'): a = trades('BTC', ev, kind, mode); x1[f'{kind} {mode}'] = st(a[1], a[0])
        o[f'真实清算≥{th/1e4:.0f}万U'] = {'次数': len(ev), '代理也抓到%': r_(np.mean([any((x + j) in pr for j in (-1, 0, 1)) for x, d in ev])*100, 0) if ev else None, '之后反弹bp[次,均,赢%,t]': w, '加吸收后每笔R': x1}
    return o
if not SYN: sec('5 真实清算校验', real)
def recent():
    k1, b = D['BTC']; o = []
    for x, d in events('BTC', 8e6):
        if str(b.index[x]) < '2026-12-28': continue
        q = {'时间(北京)': str(b.index[x] + pd.Timedelta(hours=8))[5:16], '方向': '跌' if d > 0 else '涨', '5分钟%': r_(b.r.iloc[x]*100, 2), '持仓减(百万U)': r_(b.usd.iloc[x]/1e6, 0), '价': b.c.iloc[x]}
        for kind in ('被动接住', '主动转向'): a = trades('BTC', [(x, d)], kind, '目标2.5R'); q[kind] = [str(a[0][0] + pd.Timedelta(hours=8))[5:16], r_(a[1][0], 2)] if a[1] else '没出现'
        o.append(q)
    return o[-25:]
sec('6 最近几天BTC', recent)
def need():
    o = {}; 
    for T in (2.5, 3, 5, 10): o[f'目标{T}R'] = {'期望≥2.5R 需要胜率%': r_(3.5/(T + 1)*100, 0), '纯随机胜率%': r_(1/(T + 1)*100, 0)}
    return o
sec('7 期望值公式', need)
def okx():                                        # 真实清算明细(OKX BTC-USDT 永续,1张=0.01BTC),最近几天
    a = ''; L = []; t0 = time.time()
    while time.time() - t0 < 240:
        b = get(f'https://www.okx.com/api/v5/public/liquidation-orders?instType=SWAP&uly=BTC-USDT&state=filled&limit=100{a}')
        if not b: break
        j = json.loads(b)['data']; d = [x for z in j for x in z['details']]
        if not d: break
        L += d; m = min(int(x['ts']) for x in d)
        if a == f'&after={m}' or m/1000 < time.time() - 6*86400: break
        a = f'&after={m}'; time.sleep(.06)
    q = pd.DataFrame({'t': pd.to_datetime([int(x['ts']) for x in L], unit='ms') + pd.Timedelta(hours=8), 'u': [float(x['sz'])*.01*float(x['bkPx']) for x in L], 'long': [x['posSide'] == 'long' or (x['posSide'] not in ('long', 'short') and x['side'] == 'sell') for x in L], 'p': [float(x['bkPx']) for x in L]}).drop_duplicates(); g = q.groupby([q.t.dt.floor('15min'), 'long']).u.sum().sort_values(ascending=False)
    return {'范围': [str(q.t.min())[5:16], str(q.t.max())[5:16], len(q)], '合计百万U': r_(q.u.sum()/1e6, 1), '最大的15分钟': [[str(k[0])[5:16], '多头被清' if k[1] else '空头被清', r_(v/1e6, 2), r_(q.p[(q.t.dt.floor('15min') == k[0])].median(), 0)] for k, v in g.head(12).items()]}
if not SYN: sec('8 OKX 真实清算 最近', okx)
