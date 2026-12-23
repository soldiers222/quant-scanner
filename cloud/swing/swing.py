"""几小时到几天的持仓:扣掉手续费、滑点、资金费率后还剩多少;并比较"全系统只持一仓"和"各币独立持仓"。
只输出统计到 data/swing.json,不保存行情,不下单。逐年滚动样本外。用法: python swing.py [--synthetic]
python swing.py --live [--synthetic]:用现货K线(实时能拿到)重测顺势+4小时信号,并导出模型 data/swing-model.json"""
import csv, io, json, math, sys, time, zipfile, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
SYN = '--synthetic' in sys.argv; C = ['BTC','ETH','SOL','XRP','DOGE','BNB','ADA','LINK','AVAX','LTC','SUI']; U = dt.timezone.utc
FEE = 4.5; SL = np.array([{'BTC': .1, 'ETH': .2, 'SOL': .5, 'XRP': 1, 'BNB': 1}.get(c, 2.5) for c in C]); SIDE = (FEE + SL)/1e4      # 单边成本
ts = lambda y, m=1, d=1: int(dt.datetime(y, m, d, tzinfo=U).timestamp()); T0 = ts(2020); NOW = int(time.time())//86400*86400
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
def rows(b): z = zipfile.ZipFile(io.BytesIO(b)); return [r for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
def load(c, spot=False):
    b = 'https://data.binance.vision/data/futures/um'; kb = 'https://data.binance.vision/data/spot' if spot else b; s = c + 'USDT'; n = dt.datetime.now(U); M = [(y, m) for y in range(2020, n.year + 1) for m in range(1, 13) if (y, m) < (n.year, n.month)]
    k = [f'{kb}/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip' for y, m in M] + [f'{kb}/daily/klines/{s}/1h/{s}-1h-{n.year}-{n.month:02d}-{d:02d}.zip' for d in range(1, n.day)]; f = [f'{b}/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip' for y, m in M]
    with ThreadPoolExecutor(12) as p: K, F = list(p.map(get, k)), list(p.map(get, f))
    N = (NOW - T0)//3600; a = np.full((N, 6), np.nan); fr = np.zeros(N); has = np.zeros(N, bool)
    for r in (r for x in K if x for r in rows(x)):
        t = int(r[0]); t //= 1000 if t < 1e14 else 10**6; i = (t - T0)//3600
        if 0 <= i < N: a[i] = [float(r[j]) for j in (1, 2, 3, 4, 5, 9)]
    for r in (r for x in F if x for r in rows(x)):
        i = (round(int(r[0])/1000) - T0 + 60)//3600
        if 0 <= i < N: fr[i] += float(r[2]); has[i] = True
    return a, fr, int(has.sum())
def synth(q, N=58000):
    g = np.random.default_rng(q); m = np.random.default_rng(99).standard_t(4, N)*.004; r = m + g.standard_t(4, N)*.004; c = 100*np.exp(np.cumsum(r - r.mean())); o = np.r_[100, c[:-1]]; w = np.abs(g.normal(0, .004, (2, N))); v = g.lognormal(0, .5, N)
    return np.stack([o, np.maximum(o, c)*(1 + w[0]), np.minimum(o, c)*(1 - w[1]), c, v, v*g.random(N)], 1), np.where(np.arange(N) % 8 == 0, 1e-4, 0), N//8
def roll(x, n):
    ok = np.isfinite(x); s = np.cumsum(np.vstack([np.zeros(x.shape[1]), np.where(ok, x, 0)]), 0); k = np.cumsum(np.vstack([np.zeros(x.shape[1]), ok]), 0); r = np.full(x.shape, np.nan); z = k[n:] - k[:-n]; r[n-1:] = np.where(z == n, (s[n:] - s[:-n])/n, np.nan); return r
def lag(x, n): r = np.full(x.shape, np.nan); r[n:] = x[:-n]; return r
def ext(x, n, f): r = np.full(x.shape, np.nan); w = np.lib.stride_tricks.sliding_window_view(x, n, 0); r[n-1:] = f(w, -1); return r
def weekly(t, p, a0, a1):                                  # 每周盈亏 → 年化夏普、回撤
    n = max(1, int((a1 - a0)//604800)); w = np.bincount(np.clip(((np.asarray(t) - a0)//604800).astype(int), 0, n - 1), p, n) if len(p) else np.zeros(n); q = np.cumsum(w); return {'夏普': round(float(w.mean()/(w.std() + 1e-12)*52**.5), 2), '年化%': round(float(w.mean()*52*100), 1), '回撤%': round(float((np.maximum.accumulate(np.r_[0, q]) - np.r_[0, q]).max()*100), 1), '最差周%': round(float(w.min()*100), 1)}
def tstat(v, t): u, i = np.unique(np.asarray(t)//604800, return_inverse=True); e = np.bincount(i, v - v.mean()); return round(float(v.mean()/(math.sqrt((e**2).sum())/len(v) + 1e-12)), 2)
def desc(R, a0, a1, wgt):                                   # R: [进场时刻, 离场时刻, 币, 净收益, 方向]
    if len(R) < 10: return {'n': len(R)}
    v = R[:, 3]; ev = sorted([(x, 1) for x in R[:, 0]] + [(x, -1) for x in R[:, 1]], key=lambda z: (z[0], z[1])); k = mx = 0
    for _, d in ev: k += d; mx = max(mx, k)
    return {'n': len(R), 'bp': round(float(v.mean()*1e4), 1), 't': tstat(v, R[:, 0]), '胜率': round(float((v > 0).mean()), 3), '最多同时': mx, '多头bp': round(float(v[R[:, 4] > 0].mean()*1e4), 1) if (R[:, 4] > 0).any() else None, '空头bp': round(float(v[R[:, 4] < 0].mean()*1e4), 1) if (R[:, 4] < 0).any() else None, **weekly(R[:, 1], v*wgt, a0, a1)}
def main():
    L = [synth(q) if SYN else load(c) for q, c in enumerate(C)]; A = np.stack([x[0] for x in L], 1); fr = np.stack([x[1] for x in L], 1); N = len(A); t = T0 + np.arange(N)*3600
    print({c: [int(np.isfinite(A[:, i, 3]).sum()), L[i][2]] for i, c in enumerate(C)}, flush=True)
    o, h, l, c, v, tb = [A[:, :, i] for i in range(6)]; lc = np.log(c); r1 = lc - lag(lc, 1); sg = np.sqrt(roll(np.log(h/l)**2/(4*math.log(2)), 168)) + 1e-4; F = np.cumsum(np.vstack([np.zeros(len(C)), fr]), 0)       # F[j]-F[i]: 期间多头要付的资金费
    R = {n: lc - lag(lc, n) for n in (1, 4, 12, 24, 72, 168, 336, 672)}; X = [R[n]/sg/math.sqrt(n) for n in R]
    for n in (24, 168): m = roll(lc, n); X.append((lc - m)/np.sqrt(np.maximum(roll(lc**2, n) - m*m, 1e-10)))
    for n in (4, 24, 168): X.append((2*roll(tb, n) - roll(v, n))/(roll(v, n) + 1e-9))
    X += [np.log(roll(v, 24)/(roll(v, 720) + 1e-9) + 1e-9), np.log(np.sqrt(roll(r1**2, 24))/sg + 1e-9), np.log(np.sqrt(roll(r1**2, 720))/sg + 1e-9), (np.log(ext(h, 480, np.max)) - lc)/sg/20, (lc - np.log(ext(l, 480, np.min)))/sg/20, roll(fr, 24)*2.4e5/2, roll(fr, 168)*2.4e5/2]
    X += [np.repeat((R[n]/sg/math.sqrt(n))[:, :1], len(C), 1) for n in (4, 24, 168)]
    for n in (24, 168): z = R[n]; X.append((np.argsort(np.argsort(np.where(np.isfinite(z), z, -9), 1), 1)/(len(C) - 1) - .5)*2)
    hr = t % 86400/86400*2*math.pi; X += [np.repeat(np.sin(hr)[:, None], len(C), 1), np.repeat(np.cos(hr)[:, None], len(C), 1)]; X = np.clip(np.stack(X, 2), -8, 8).astype('f4'); fine = np.isfinite(X).all(2)
    ys = list(range(2022, 2027)); cut = lambda y: (ts(y), min(ts(y + 1), int(t[-1]))); out = {'time': dt.datetime.now(U).isoformat(), 'synthetic': SYN, 'coins': {k: [int(np.isfinite(A[:, i, 3]).sum()), L[i][2]] for i, k in enumerate(C)}, 'ml': [], 'rules': [], 'note': '独立:每币1/11本金;只持一仓:每次全部本金。回撤和年化都按这个口径,不加杠杆'}
    for H in (4, 8, 24, 48, 72):
        Y = np.full(lc.shape, np.nan); Y[:N-H-1] = np.log(o[H+1:]/o[1:N-H]); G = np.full(lc.shape, 0.); G[:N-H-1] = F[H+1:N] - F[1:N-H]; ok = fine & np.isfinite(Y); Z = np.clip(Y/sg/math.sqrt(H), -5, 5)
        for name in ('线性', '树模型'):
            S = {}
            for y in ys:
                a0, a1 = cut(y); tr = ok & ((t < a0 - (H + 1)*3600) & (np.arange(N) % 3 == 0))[:, None]; Xt, yt = X[tr], Z[tr]
                if name == '线性': mu, sd = Xt.mean(0), Xt.std(0) + 1e-6; Q = np.c_[(Xt - mu)/sd, np.ones(len(Xt))].astype('f8'); b = np.linalg.solve(Q.T@Q + np.eye(Q.shape[1])*len(Q)*3e-3, Q.T@yt); f = lambda q: np.c_[(q - mu)/sd, np.ones(len(q))]@b
                else: f = HGB(max_iter=80, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=1500, l2_regularization=30, random_state=0).fit(Xt, yt).predict
                pt = np.abs(f(Xt)); sel = ok & ((t >= a0) & (t < a1))[:, None]; P = np.zeros(lc.shape); P[sel] = f(X[sel]); E = np.abs(P)*sg*math.sqrt(H); K = {'前10%': np.abs(P) > np.quantile(pt, .9), '前2%': np.abs(P) > np.quantile(pt, .98), '预期>2倍成本': E > 4*SIDE}
                for k, q in K.items():
                    ii, jj = np.nonzero(q & sel); d = np.sign(P[ii, jj]); net = d*(Y[ii, jj] - G[ii, jj]) - 2*SIDE[jj]; od = np.lexsort((-np.abs(P[ii, jj]), ii)); f1 = -1; fc = [-1]*len(C); one, ind = [], []
                    for z in od:
                        i, j = ii[z], jj[z]; row = (t[i] + 3600, t[i] + 3600*(H + 1), j, net[z], d[z])
                        if i >= f1: one.append(row); f1 = i + H
                        if i >= fc[j]: ind.append(row); fc[j] = i + H
                    S.setdefault((k, '只持一仓'), {})[y] = np.array(one).reshape(-1, 5); S.setdefault((k, '各币独立'), {})[y] = np.array(ind).reshape(-1, 5)
            for (k, mode), D in S.items():
                w = 1 if mode == '只持一仓' else 1/len(C); cat = lambda q: np.concatenate([D[y] for y in q])
                out['ml'].append({'H': H, '模型': name, '门槛': k, '持仓': mode, '设计22-24': desc(cat((2022, 2023, 2024)), ts(2022), ts(2025), w), '检验25-26': desc(cat((2025, 2026)), ts(2025), int(t[-1]), w), '逐年bp': {y: round(float(D[y][:, 3].mean()*1e4), 1) if len(D[y]) else None for y in ys}})
        print('H', H, round(time.process_time()), 's', flush=True)
    # 规则:每天0点(UTC)定一次仓位,只在仓位变化时付手续费;按波动率调大小(目标年化波动40%,单币最多1倍)
    di = np.flatnonzero(t % 86400 == 82800); di = di[di < N - 26]; ann = np.sqrt(roll(r1**2, 720))*math.sqrt(8760); size = np.clip(.4/ann, 0, 1)
    def port(sig):                                          # sig: 天×币,-1..1(已含大小),返回每天每币净收益
        s = np.where(np.isfinite(sig), sig, 0); y = np.nan_to_num(np.exp(np.log(o[di + 25]/o[di + 1])) - 1); g = F[di + 25] - F[di + 1]; dp = np.abs(np.diff(np.vstack([np.zeros(len(C)), s]), axis=0)); return s*(y - g) - dp*SIDE, dp
    sc = lambda n: (R[n]/sg/math.sqrt(n))[di]; Sg = {}
    for n in (24, 72, 168, 336, 672): Sg[f'顺势{n//24}天'] = np.sign(sc(n)); Sg[f'顺势{n//24}天_只做多'] = (sc(n) > 0)*1.
    Sg['顺势综合7+14+28天'] = (np.sign(sc(168)) + np.sign(sc(336)) + np.sign(sc(672)))/3; Sg['顺势综合_只做多'] = np.maximum(Sg['顺势综合7+14+28天'], 0)
    for n in (24, 72): Sg[f'反转{n//24}天_超2倍波动'] = -np.sign(sc(n))*(np.abs(sc(n)) > 2)
    for n in (24, 168, 672):
        z = np.where(np.isfinite(sc(n)), R[n][di], np.nan); rk = np.argsort(np.argsort(np.where(np.isnan(z), 0, z), 1), 1); Sg[f'强弱{n//24}天_多3空3'] = np.where(np.isnan(z), 0, (rk >= len(C) - 3)*1. - (rk < 3)*1.)
    Sg['一直持有'] = np.ones((len(di), len(C)))
    dt_ = t[di] + 3600; sz = size[di]
    def per(p, a0, a1):
        m = (dt_ >= a0) & (dt_ < a1); x = p[m]; q = np.cumsum(x); dd = float((np.maximum.accumulate(np.r_[0, q]) - np.r_[0, q]).max()); return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(dd*100, 1), '最差日%': round(float(x.min()*100), 1), 't': round(float(x.mean()/(x.std() + 1e-12)*math.sqrt(len(x))), 2)}
    for k, s in Sg.items():
        s = np.where(np.isfinite(sc(672)), s, 0)*np.nan_to_num(sz)
        str_ = {n: np.abs(sc(n)) for n in (24, 72, 168, 336, 672)}; key = next((str_[n] for n in (24, 72, 168, 336, 672) if f'{n//24}天' in k), str_[168]); best = np.where(np.abs(s) > 0, np.nan_to_num(key), -1); one = np.where((np.arange(len(C)) == best.argmax(1)[:, None]) & (best.max(1)[:, None] > 0), s, 0)
        for mode, q in (('各币独立', s/len(C)), ('只持一仓', one)):
            p, dp = port(q); p = p.sum(1); out['rules'].append({'规则': k, '持仓': mode, '设计21-24': per(p, ts(2021), ts(2025)), '检验25-26': per(p, ts(2025), int(t[-1])), '逐年%': {y: round(float(p[(dt_ >= ts(y)) & (dt_ < ts(y + 1))].sum()*100), 1) for y in range(2021, 2027)}, '年换手倍': round(float(dp.sum()/len(di)*365), 1)})
    # 多头/空头持有哪种更集中:各币日收益相关
    y = np.nan_to_num(np.log(o[di + 25]/o[di + 1]))[-720:]; out['corr'] = round(float((np.corrcoef(y.T).sum() - len(C))/(len(C)*(len(C) - 1))), 3)
    if SYN: print(json.dumps({'ml': out['ml'][:6], 'rules': out['rules'][:8]}, ensure_ascii=False)); return
    json.dump(out, open('data/swing.json', 'w'), ensure_ascii=False, indent=1)
def live():
    H, N0 = 4, 0; L = [synth(q) if SYN else load(c, True) for q, c in enumerate(C)]; A = np.stack([x[0] for x in L], 1); fr = np.stack([x[1] for x in L], 1); N = len(A); t = T0 + np.arange(N)*3600; ii_ = np.arange(N)
    o, h, l, c, v, tb = [A[:, :, i] for i in range(6)]; lc = np.log(c); r1 = lc - lag(lc, 1); sg = np.sqrt(roll(np.log(h/l)**2/(4*math.log(2)), 168)) + 1e-4; F = np.cumsum(np.vstack([np.zeros(len(C)), fr]), 0); R = {n: lc - lag(lc, n) for n in (1, 4, 12, 24, 72, 168, 336, 672)}; base = lc[0:1]*0
    X = [R[n]/sg/math.sqrt(n) for n in R]                 # 特征顺序必须和 cloud/monitor/swing.mjs 一致
    for n in (24, 168): m = roll(lc, n); X.append((lc - m)/np.sqrt(np.maximum(roll(lc**2, n) - m*m, 1e-10)))
    for n in (4, 24, 168): X.append((2*roll(tb, n) - roll(v, n))/(roll(v, n) + 1e-9))
    X += [np.log(roll(v, 24)/(roll(v, 720) + 1e-9) + 1e-9), np.log(np.sqrt(roll(r1**2, 24))/sg + 1e-9), np.log(np.sqrt(roll(r1**2, 720))/sg + 1e-9), (np.log(ext(h, 480, np.max)) - lc)/sg/20, (lc - np.log(ext(l, 480, np.min)))/sg/20]
    X += [np.repeat((R[n]/sg/math.sqrt(n))[:, :1], len(C), 1) for n in (4, 24, 168)]
    for n in (24, 168): X.append((np.argsort(np.argsort(np.where(np.isfinite(R[n]), R[n], -9), 1), 1)/(len(C) - 1) - .5)*2)
    hr = t % 86400/86400*2*math.pi; X += [np.repeat(np.sin(hr)[:, None], len(C), 1), np.repeat(np.cos(hr)[:, None], len(C), 1)]; X = np.clip(np.stack(X, 2), -8, 8).astype('f4'); fine = np.isfinite(X).all(2)
    tr3 = (np.sign(R[168]) + np.sign(R[336]) + np.sign(R[672]))/3; ann = np.sqrt(roll(r1**2, 720))*math.sqrt(8760); size = np.clip(.4/ann, 0, 1); tgt = np.where(fine, tr3*size, 0)
    Y = np.full(lc.shape, np.nan); Y[:N-H-1] = np.log(o[H+1:]/o[1:N-H]); G = np.zeros(lc.shape); G[:N-H-1] = F[H+1:N] - F[1:N-H]; ok = fine & np.isfinite(Y); Z = np.clip(Y/sg/math.sqrt(H), -5, 5)
    def fit(end):
        tr = ok & ((t < end - (H + 1)*3600) & (ii_ % 3 == 0))[:, None]; Xt, yt = X[tr], Z[tr]; mu, sd = Xt.mean(0).astype('f8'), Xt.std(0).astype('f8') + 1e-6; Q = np.c_[(Xt - mu)/sd, np.ones(len(Xt))]; b = np.linalg.solve(Q.T@Q + np.eye(Q.shape[1])*len(Q)*3e-3, Q.T@yt)
        m = HGB(max_iter=80, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=1500, l2_regularization=30, random_state=0).fit(Xt, yt); fl = lambda q: np.c_[(q - mu)/sd, np.ones(len(q))]@b; pl, pt = fl(Xt), m.predict(Xt); al, at = 1/pl.std(), 1/pt.std()
        g = {'线性': fl, '树模型': m.predict, '平均': lambda q: (fl(q)*al + m.predict(q)*at)/2}; return g, {k: float(np.quantile(np.abs(f(Xt)), .98)) for k, f in g.items()}, dict(mu=mu, sd=sd, b=b, al=float(al), at=float(at), m=m)
    ys = range(2022, 2027); S = {}
    for y in ys:
        a0, a1 = ts(y), min(ts(y + 1), int(t[-1])); g, th, _ = fit(a0); sel = ok & ((t >= a0) & (t < a1))[:, None]
        for k, f in g.items():
            P = np.zeros(lc.shape); P[sel] = f(X[sel])
            for lab, q in (('全部', np.abs(P) > th[k]), ('与顺势同向', (np.abs(P) > th[k]) & (np.sign(P)*tr3 > 0)), ('与顺势反向', (np.abs(P) > th[k]) & (np.sign(P)*tr3 < 0))):
                i_, j_ = np.nonzero(q & sel); fc = [-1]*len(C); W_ = []
                for i, j in zip(i_, j_):
                    if i >= fc[j]: d = np.sign(P[i, j]); W_.append((t[i] + 3600, t[i] + 3600*(H + 1), j, d*(Y[i, j] - G[i, j]) - 2*SIDE[j], d)); fc[j] = i + H
                S.setdefault((k, lab), {})[y] = np.array(W_).reshape(-1, 5)
    out = {'time': dt.datetime.now(U).isoformat(), 'sig4': [], 'trend': {}}
    for (k, lab), D in S.items():
        cat = lambda q: np.concatenate([D[y] for y in q]); out['sig4'].append({'模型': k, '方向': lab, '设计22-24': desc(cat((2022, 2023, 2024)), ts(2022), ts(2025), 1/len(C)), '检验25-26': desc(cat((2025, 2026)), ts(2025), int(t[-1]), 1/len(C)), '逐年bp': {y: round(float(D[y][:, 3].mean()*1e4), 1) if len(D[y]) else None for y in ys}, '逐年笔数': {y: len(D[y]) for y in ys}})
    di = np.flatnonzero(t % 86400 == 82800); di = di[di < N - 26]; s = tgt[di]/len(C); yy = np.nan_to_num(np.exp(np.log(o[di + 25]/o[di + 1])) - 1); p = (s*(yy - (F[di + 25] - F[di + 1])) - np.abs(np.diff(np.vstack([np.zeros(len(C)), s]), axis=0))*SIDE).sum(1); dd_ = t[di] + 3600
    # 合并:4小时信号(平均模型)+顺势,各占一半
    q4 = np.concatenate([S[('平均', '全部')][y] for y in ys]); dq = np.bincount(np.searchsorted(dd_, q4[:, 1], 'right').clip(0, len(dd_) - 1), q4[:, 3]/len(C), len(dd_))
    def per(p, a0, a1): x = p[(dd_ >= a0) & (dd_ < a1)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1), '最差日%': round(float(x.min()*100), 1)}
    for nm, z in (('顺势', p), ('4小时信号', dq), ('两者各半', (p + dq)/2)): out['trend'][nm] = {'22-24': per(z, ts(2022), ts(2025)), '25-26': per(z, ts(2025), int(t[-1])), '逐年%': {y: round(float(z[(dd_ >= ts(y)) & (dd_ < ts(y + 1))].sum()*100), 1) for y in ys}}
    k_ = (dd_ >= ts(2022)); out['相关'] = round(float(np.corrcoef(p[k_], dq[k_])[0, 1]), 2)
    g, th, M = fit(int(t[-1]) + 10**9); T = [[[int(z['feature_idx']), float(z['num_threshold']), int(z['left']), int(z['right'])] if not z['is_leaf'] else [round(float(z['value']), 7)] for z in P[0].nodes] for P in M['m']._predictors]
    mod = {'H': H, 'th': th['平均'], 'mu': M['mu'].tolist(), 'sd': M['sd'].tolist(), 'b': M['b'].tolist(), 'al': M['al'], 'at': M['at'], 'base': float(np.ravel(M['m']._baseline_prediction)[0]), 'trees': T, 'coins': C, 'trainedTo': dt.datetime.fromtimestamp(int(t[-1]), U).isoformat()}
    if SYN:
        i = N - 1; json.dump({'t': int(t[i]), 'bars': {k: [[int(t[x])] + A[x, j].tolist() for x in range(N - 760, N)] for j, k in enumerate(C)}, 'X': X[i].tolist(), 'P': g['平均'](X[i]).tolist(), 'tgt': tgt[i].tolist()}, open('/tmp/swing-fixture.json', 'w')); json.dump(mod, open('/tmp/swing-model.json', 'w')); print(json.dumps(out, ensure_ascii=False)[:1500]); return
    json.dump(mod, open('data/swing-model.json', 'w'), separators=(',', ':')); json.dump(out, open('data/swing-live.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
if __name__ == '__main__': live() if '--live' in sys.argv else main()
