"""短线底层研究:分钟级信号扣掉手续费后还剩多少。只输出统计到 data/short.json,不保存行情,不下单。
滚动样本外:预测某一年时,只用这一年以前的数据训练。特征含 Z分数、主动买卖不平衡、Parkinson 波动、BTC 领先涨跌。
A 吃单:信号后下一分钟开盘进,持有 H 分钟出。B 挂单:在现价挂买/卖单,1分钟内被打穿才算成交。
用法: python short.py [--synthetic];python short.py --live 用现货K线(实时能拿到同样的数据)重测5分钟树模型,并导出给盯盘程序用的模型。"""
import sys, os, io, csv, json, math, time, zipfile, datetime as dt
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'wick')); import wick as W
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
SYN = '--synthetic' in sys.argv; HS = (5, 15, 60, 240); COST = 2*W.TAKER*1e4
SPREAD = {'BTC': .1, 'ETH': .2, 'SOL': .5, 'XRP': 1, 'BNB': 1}      # 吃单时的单边滑点(bp),其余按2.5
def parse(b):
    if not b: return None
    z = zipfile.ZipFile(io.BytesIO(b)); r = [x[:6] + [x[9]] for x in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if x and x[0].isdigit()]
    a = np.array(r, float); a[:, 0] /= 1000 if a[0, 0] < 1e14 else 1e6; return a
W.parse = parse
def roll(x, n): c = np.cumsum(np.r_[0., x]); r = np.full(len(x), np.nan); r[n-1:] = (c[n:] - c[:-n])/n; return r
def lag(x, n): r = np.full(len(x), np.nan); r[n:] = x[:-n]; return r
def feats(a, btc):
    t, o, h, l, c, v, tb = a.T; lc = np.log(c); pk = np.log(h/l)**2/(4*math.log(2)); s60 = np.sqrt(roll(pk, 60)) + 1e-5; s1d = np.sqrt(roll(pk, 1440)) + 1e-5
    R = {n: lc - lag(lc, n) for n in (1, 3, 5, 15, 60, 240)}; X = [R[n]/s60/math.sqrt(n) for n in R]
    for n in (60, 240): m = roll(lc - lc[0], n); sd = np.sqrt(np.maximum(roll((lc - lc[0])**2, n) - m*m, 1e-12)); X.append((lc - lc[0] - m)/sd)
    for n in (1, 5, 15, 60): X.append((2*roll(tb, n) - roll(v, n))/(roll(v, n) + 1e-9))
    X += [np.log((roll(v, 5) + 1e-9)/(roll(v, 1440) + 1e-9)), np.log(np.sqrt(roll(pk, 15) + 1e-12)/s1d), np.log(s60/s1d)]
    if btc is None: B = [R[n] for n in (1, 5, 15)]
    else:
        j = np.searchsorted(btc[0], t); j = np.minimum(j, len(btc[0]) - 1); ok = btc[0][j] == t; B = [np.where(ok, btc[1][n][j], np.nan) for n in (1, 5, 15)]
    X += [b/s60/math.sqrt(n) for b, n in zip(B, (1, 5, 15))] + [(R[15] - B[2])/s60/4]
    hr = t % 86400/86400*2*math.pi; X += [np.sin(hr), np.cos(hr)]
    drop = np.log(np.maximum.reduce([lag(h, i) for i in range(1, 11)])/l); pump = np.log(h/np.minimum.reduce([lag(l, i) for i in range(1, 11)]))
    return np.clip(np.stack(X, 1), -8, 8).astype('f4'), s60, np.maximum(roll(drop > .04, 5), roll(pump > .04, 5)) > 0, (t, R)
def summ(v, t, days):
    n = len(v)
    if n < 20: return {'n': n}
    d, inv = np.unique(t//86400, return_inverse=True); e = np.bincount(inv, v - v.mean()); q = np.cumsum(v[np.argsort(t)])
    return {'n': n, '每天': round(n/days, 2), 'bp': round(float(v.mean()), 2), 't': round(float(v.mean()/(math.sqrt((e**2).sum())/n + 1e-9)), 2), '胜率': round(float((v > 0).mean()), 3), '回撤bp': int((np.maximum.accumulate(q) - q).max())}
def pick(idx, t, H):                                      # 同一币持仓期间不重复开
    out, free = [], -1
    for i in idx:
        if t[i] >= free: out.append(i); free = t[i] + (H + 1)*60
    return np.array(out, int)
def main():
    D, btc = {}, None
    for q, c in enumerate(W.COINS[:3] if SYN else W.COINS):
        t0 = time.time()
        if SYN: a = W.synth(q, 700000); g = np.random.default_rng(q); a = np.c_[a, a[:, 5]*g.random(len(a))]
        else: a = W.load(c)
        if a is None: print('无数据', c); continue
        X, s, wk, (t, R) = feats(a, btc)
        if btc is None: btc = (t, R)
        D[c] = dict(X=X, s=s, wk=wk, t=t, o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4]); print(c, len(a), round(time.time() - t0), 's', flush=True)
    yr = lambda y: dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp(); tm = [x['t'][-1] for x in D.values()]
    cuts = [(y, yr(y), min(yr(y + 1), max(tm))) for y in (2024, 2025, 2026)] if not SYN else [(2, 1.735e9 + 350000*60, 1.735e9 + 700000*60)]
    out = {'time': dt.datetime.now(dt.timezone.utc).isoformat(), 'synthetic': SYN, 'coins': {c: len(x['t']) for c, x in D.items()}, 'costTakerBp': COST, 'taker': [], 'maker': []}
    for H in HS:
        for x in D.values():
            t, o, n = x['t'], x['o'], len(x['t']); y = np.full(n, np.nan); y[:n-H-1] = np.log(o[H+1:]/o[1:n-H]); good = np.zeros(n, bool); good[1440:n-H-1] = (t[1440+H+1:] - t[1440:n-H-1] == (H + 1)*60) & (t[1440:n-H-1] - t[:n-H-1-1440] == 1440*60)
            x['y'] = y; x['ok'] = good & np.isfinite(x['X']).all(1)
        for name in ('线性', '树模型'):
            T = {}
            for Y, a0, a1 in cuts:
                Xs, ys = [], []
                for x in D.values():
                    i = np.flatnonzero(x['ok'] & (x['t'] < a0 - (H + 1)*60)); i = i[::5]; Xs.append(x['X'][i]); ys.append(np.clip(x['y'][i]/x['s'][i]/math.sqrt(H), -6, 6))
                if not sum(map(len, ys)): continue
                Xt, yt = np.concatenate(Xs), np.concatenate(ys).astype('f4')
                if name == '线性': mu, sd = Xt.mean(0), Xt.std(0) + 1e-6; Z = np.c_[(Xt - mu)/sd, np.ones(len(Xt), 'f4')].astype('f8'); b = np.linalg.solve(Z.T@Z + np.eye(Z.shape[1])*len(Z)*1e-4, Z.T@yt); f = lambda Q: np.c_[(Q - mu)/sd, np.ones(len(Q), 'f4')]@b
                else: m = HGB(max_iter=120, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10, random_state=0).fit(Xt, yt); f = m.predict
                tr = np.concatenate([np.abs(f(X_)*0 + f(X_)) for X_ in [Xt[::7]]]); ss = np.concatenate([x['s'][np.flatnonzero(x['ok'] & (x['t'] < a0 - (H + 1)*60))[::5]] for x in D.values()])[::7]; pb = tr*ss*math.sqrt(H)*1e4
                TH = {'前1%': np.quantile(pb, .99), '前0.1%': np.quantile(pb, .999), '预期>手续费': COST + 3}
                for c, x in D.items():
                    i = np.flatnonzero(x['ok'] & (x['t'] >= a0) & (x['t'] < a1)); 
                    if not len(i): continue
                    p = np.concatenate([f(z) for z in np.array_split(x['X'][i], max(1, len(i)//200000))])*x['s'][i]*math.sqrt(H)*1e4
                    for k, th in TH.items():
                        g = pick(i[np.abs(p) > th], x['t'], H)
                        if len(g): j = np.searchsorted(i, g); T.setdefault((k, Y), []).append(np.c_[x['t'][g], np.sign(p[j])*x['y'][g]*1e4, np.full(len(g), 2*SPREAD.get(c, 2.5)), x['wk'][g], np.sign(p[j]), np.abs(p[j])])
                    if H <= 15 and name == '树模型':       # B 挂单:每5分钟看一次,方向按模型,只在预测最强的10%挂
                        e = i[::5]; pe = p[::5]
                        for lab, sel in (('不挑', np.ones(len(e), bool)), ('预测前10%', np.abs(pe) > np.quantile(pb, .9))):
                            q = e[sel & (e < len(x['t']) - H - 3)]; d = np.sign(pe[sel & (e < len(x['t']) - H - 3)]); px = x['c'][q]; lo, hi = x['l'][q+1], x['h'][q+1]
                            fill = np.where(d > 0, lo < px*(1 - 5e-5), hi > px*(1 + 5e-5)); q, d, px = q[fill], d[fill], px[fill]; tg = np.maximum(4, x['s'][q]*math.sqrt(H)*1e4*.5)/1e4
                            r = np.full(len(q), np.nan)
                            for m_ in range(2, H + 2):
                                hit = np.isnan(r) & np.where(d > 0, x['h'][q+m_] > px*(1 + tg)*(1 + 5e-5), x['l'][q+m_] < px*(1 - tg)*(1 - 5e-5)); r[hit] = tg[hit]*1e4 - 2*W.MAKER*1e4
                            z = np.isnan(r); r[z] = (d[z]*np.log(x['c'][q[z]+H+1]/px[z]))*1e4 - (W.MAKER + W.TAKER)*1e4 - SPREAD.get(c, 2.5)
                            T.setdefault(('挂单' + lab, Y), []).append(np.c_[x['t'][q], r, np.full(len(q), sel.sum()), x['wk'][q]])
            for k in ('前1%', '前0.1%', '预期>手续费'):
                row = {'H': H, '模型': name, '门槛': k}
                for Y, a0, a1 in cuts:
                    if (k, Y) not in T: row[str(Y)] = {'n': 0}; continue
                    v = np.concatenate(T[(k, Y)]); dd = (a1 - a0)/86400; net = v[:, 1] - COST - v[:, 2]; nw = v[:, 3] == 0
                    row[str(Y)] = {'毛bp': round(float(v[:, 1].mean()), 2), '净': summ(net, v[:, 0], dd), '净_不含插针': summ(net[nw], v[nw, 0], dd), '净_做多': summ(net[v[:, 4] > 0], v[v[:, 4] > 0, 0], dd), '预测bp': round(float(v[:, 5].mean()), 1)}
                out['taker'].append(row)
            for lab in ('不挑', '预测前10%'):
                if ('挂单' + lab, cuts[0][0]) in T:
                    out['maker'].append({'H': H, '挑选': lab, **{str(Y): {'净': summ(np.concatenate(T[('挂单' + lab, Y)])[:, 1], np.concatenate(T[('挂单' + lab, Y)])[:, 0], (a1 - a0)/86400)} for Y, a0, a1 in cuts if ('挂单' + lab, Y) in T}})
            print('H', H, name, round(time.process_time()), 's', flush=True)
    if SYN: print(json.dumps(out, ensure_ascii=False)); return
    json.dump(out, open('data/short.json', 'w'), ensure_ascii=False, separators=(',', ':'))
def live():
    """现货K线,5分钟树模型,逐年样本外;加上'全系统同时只持一仓';最后用全部数据训练并导出 data/short-model.json"""
    H, TH = 5, COST + 3; get0 = W.get; W.get = lambda u: get0(u.replace('/futures/um/', '/spot/')); D, btc = {}, None
    for q, c in enumerate(W.COINS[:3] if SYN else W.COINS):
        if SYN: a = W.synth(q, 700000); g = np.random.default_rng(q); a = np.c_[a, a[:, 5]*g.random(len(a))]
        else: a = W.load(c)
        X, s, wk, (t, R) = feats(a, btc); btc = btc or (t, R); o, n = a[:, 1], len(t); y = np.full(n, np.nan); y[:n-H-1] = np.log(o[H+1:]/o[1:n-H])
        ok = np.zeros(n, bool); ok[1440:n-H-1] = (t[1440+H+1:] - t[1440:n-H-1] == (H+1)*60) & (t[1440:n-H-1] - t[:n-H-1-1440] == 1440*60); ok &= np.isfinite(X).all(1)
        lo = np.min([np.r_[a[k:, 3], np.full(k, np.nan)] for k in range(1, H+1)], 0); hi = np.max([np.r_[a[k:, 2], np.full(k, np.nan)] for k in range(1, H+1)], 0); D[c] = dict(X=X, s=s, wk=wk, t=t, y=y, ok=ok, o1=np.r_[o[1:], np.nan], lo=lo, hi=hi, raw=a[-1700:]); print(c, n, flush=True)
    def fit(end):
        Xs, ys = [], []
        for x in D.values(): i = np.flatnonzero(x['ok'] & (x['t'] < end - (H+1)*60))[::5]; Xs.append(x['X'][i]); ys.append(np.clip(x['y'][i]/x['s'][i]/math.sqrt(H), -6, 6))
        return HGB(max_iter=120, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10, random_state=0).fit(np.concatenate(Xs), np.concatenate(ys).astype('f4'))
    yr = lambda y: dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp(); end = max(x['t'][-1] for x in D.values())
    cuts = [(y, yr(y), min(yr(y+1), end)) for y in (2024, 2025, 2026)] if not SYN else [(2, 1.735e9 + 350000*60, 1.735e9 + 700000*60)]
    out = {'time': dt.datetime.now(dt.timezone.utc).isoformat(), '门槛bp': TH, 'years': {}}
    for Y, a0, a1 in cuts:
        m = fit(a0); rows = []
        for ci, (c, x) in enumerate(D.items()):
            i = np.flatnonzero(x['ok'] & (x['t'] >= a0) & (x['t'] < a1)); p = np.concatenate([m.predict(z) for z in np.array_split(x['X'][i], 10)])*x['s'][i]*math.sqrt(H)*1e4; k = np.abs(p) > TH; i, p = i[k], p[k]; d = np.sign(p); e = x['o1'][i]
            r = d*x['y'][i]*1e4; adv = np.where(d > 0, x['lo'][i]/e - 1, 1 - x['hi'][i]/e); rs = np.where(adv < -.02, -200 - 5., r); c0 = COST + 2*SPREAD.get(c, 2.5)
            rows.append(np.c_[x['t'][i], np.full(len(i), ci), r - c0, x['wk'][i], np.abs(p), rs - c0, d])
        V = np.concatenate(rows); V = V[np.lexsort((-V[:, 4], V[:, 0]))]; free, fc, g1, gc = -1, {}, [], []
        for j, v in enumerate(V):
            if v[0] >= free: g1.append(j); free = v[0] + (H+1)*60
            if v[0] >= fc.get(v[1], -1): gc.append(j); fc[v[1]] = v[0] + (H+1)*60
        dd = (a1 - a0)/86400; S = lambda Q, k=2: summ(Q[:, k], Q[:, 0], dd); A, B = V[gc], V[g1]
        out['years'][str(Y)] = {'各币独立': S(A), '只持一仓': S(B), '只持一仓_不含插针': S(B[B[:, 3] == 0]), '只持一仓_2%止损': S(B, 5), '只持一仓_做多': S(B[B[:, 6] > 0]), '只持一仓_做空': S(B[B[:, 6] < 0])}; print(Y, json.dumps(out['years'][str(Y)], ensure_ascii=False), flush=True)
    m = fit(end + 1e9); T = []
    for P in m._predictors:
        N = P[0].nodes; T.append([[int(z['feature_idx']), float(z['num_threshold']), int(z['left']), int(z['right'])] if not z['is_leaf'] else [round(float(z['value']), 7)] for z in N])
    fx = []                                              # 校验样本:原始K线 + 应得的预测
    for c in list(D)[:3]:
        x = D[c]; i = len(x['t']) - 1; fx.append({'c': c, 'bars': [[float('%.8g' % v) for v in r] for r in x['raw'].tolist()], 'X': [round(float(v), 5) for v in x['X'][i]], 'bp': round(float(m.predict(x['X'][i:i+1])[0]*x['s'][i]*math.sqrt(H)*1e4), 4)})
    out['model'] = {'H': H, 'th': TH, 'base': float(np.ravel(m._baseline_prediction)[0]), 'trees': T, 'trainedTo': dt.datetime.fromtimestamp(end, dt.timezone.utc).isoformat()}
    d_ = '/tmp/' if SYN else ''; json.dump(out['model'], open(d_ + ('short-model.json' if SYN else 'data/short-model.json'), 'w'), separators=(',', ':')); json.dump(fx, open(d_ + ('short-fixture.json' if SYN else 'cloud/fixtures/short-fixture.json'), 'w'), separators=(',', ':')); del out['model']
    json.dump(out, open(d_ + ('short-live.json' if SYN else 'data/short-live.json'), 'w'), ensure_ascii=False, indent=1)
if __name__ == '__main__': live() if '--live' in sys.argv else main()
