"""插针研究:1分钟K线上,急跌(急涨)后的短线反弹能不能赚钱。只输出统计到 data/wick.json,不保存行情。
方法A 确认后进:5分钟内急跌超过 k 倍波动,并已从最低点收回一部分,下一分钟市价进。
方法B 提前挂单:在近15分钟中位价下方 k 倍波动处一直挂限价单,被针扎到就成交。
设计段 = 2026年以前;检验段 = 2026年。用法: python wick.py [--synthetic]"""
import csv, io, json, math, sys, time, zipfile, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
COINS = ['BTC','ETH','SOL','XRP','DOGE','BNB','ADA','LINK','AVAX','LTC','SUI']
START = (2023, 1); SPLIT = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp()
MAKER, TAKER = .00018, .00045
SLIP = lambda c: .0002 if c in ('BTC', 'ETH') else .0005     # 急跌时市价单滑点(单边)
MIN = .004                                                    # 至少0.4%才算
def get(url):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
    return None
def parse(b):
    if not b: return None
    z = zipfile.ZipFile(io.BytesIO(b)); r = [x[:6] for x in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if x and x[0].isdigit()]
    a = np.array(r, float); a[:, 0] /= 1000 if a[0, 0] < 1e14 else 1e6; return a
def load(c):
    now = dt.datetime.now(dt.timezone.utc); base = 'https://data.binance.vision/data/futures/um'; s = c + 'USDT'; u = []; y, m = START
    while (y, m) < (now.year, now.month): u.append(f'{base}/monthly/klines/{s}/1m/{s}-1m-{y}-{m:02d}.zip'); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    u += [f'{base}/daily/klines/{s}/1m/{s}-1m-{now.year}-{now.month:02d}-{d:02d}.zip' for d in range(1, now.day)]
    with ThreadPoolExecutor(8) as p: a = [x for x in p.map(lambda q: parse(get(q)), u) if x is not None]
    if not a: return None
    a = np.vstack(a); _, i = np.unique(a[:, 0], return_index=True); return a[i]
def synth(seed, n=600000):
    g = np.random.default_rng(seed); v = .0006*np.exp(np.convolve(g.normal(0, 1, n), np.ones(600)/600**.5, 'same')*.5); r = g.standard_t(3.5, n)*v/1.5
    c = 100*np.exp(np.cumsum(r - r.mean())); o = np.r_[100, c[:-1]]; w = np.abs(g.normal(0, .6, (2, n)))*v
    return np.c_[1.735e9 + np.arange(n)*60 + (0 if seed % 2 else 0), o, np.maximum(o, c)*(1 + w[0]), np.minimum(o, c)*(1 - w[1]), c, np.ones(n)]
def walk(o, h, l, c, i, d, e, tp, sl, H, fee_tp, fee_mkt, first):
    """从第 i 根起持仓。同一根两边都碰到算止损;成交当根(first)只认止损不认止盈"""
    for j in range(i, min(i + H, len(c))):
        bad, good = (l[j], h[j]) if d > 0 else (h[j], l[j])
        if (bad - sl)*d <= 0:
            x = sl if j == i and first else (o[j] if (o[j] - sl)*d < 0 else sl); return (x/e - 1)*d - fee_mkt, j, -1
        if not (first and j == i) and (good - tp)*d >= 0: return (tp/e - 1)*d - fee_tp, j, 1
    j = min(i + H, len(c)) - 1; return (c[j]/e - 1)*d - fee_mkt, j, 0
def study(c, a, rec, desc, btc, deep, cand):
    t, o, h, l, cl = a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4]; n = len(t); lc = np.log(cl); r = np.r_[0, np.diff(lc)]
    cs, c2 = np.cumsum(r), np.cumsum(r*r); W = 1440; sg = np.full(n, np.nan); sg[W+5:] = np.sqrt(np.maximum((c2[W:-5] - c2[:-W-5])/W - ((cs[W:-5] - cs[:-W-5])/W)**2, 1e-12))*5**.5   # 截至5分钟前的24小时波动
    sl_ = SLIP(c); gap = np.r_[True, np.diff(t) != 60]; bad = np.convolve(gap, np.ones(20), 'full')[:n] > 0
    vol = a[:, 5]; vm = np.full(n, np.nan); cv = np.cumsum(vol); vm[W:] = (cv[W:] - cv[:-W])/W
    SW = np.lib.stride_tricks.sliding_window_view
    med = np.full(n, np.nan); med[14:] = np.median(SW(cl, 15), axis=1)
    for d in (1, -1):
        X = l if d > 0 else h; Y = h if d > 0 else l
        ext = np.full(n, np.nan); pre = np.full(n, np.nan)
        ext[4:] = SW(X, 5).min(1) if d > 0 else SW(X, 5).max(1)          # 近5分钟极值
        pre[9:] = SW(cl, 5)[:n-9].mean(1)   # 5~9分钟前的均价
        drop = np.abs(ext/pre - 1)*(((pre - ext)*d) > 0); z = drop/sg
        back = np.where(drop > 0, (cl - ext)*d/np.maximum(np.abs(pre - ext), 1e-12), 0)
        for k in (5, 8, 12):
            # 描述:针出现后(最低点那一刻起)自然会反弹多少
            hit = np.where((z >= k) & (drop >= MIN) & ~bad & (ext == X))[0]; last = -10**9
            for i in hit:
                if i - last < 60 or i + 61 >= n: continue
                last = i; D = pre[i] - ext[i]; desc.append((k, d, t[i], drop[i], *[(cl[i + q] - cl[i])*1.0/cl[i]*d for q in (5, 15, 60)], ((X[i+1:i+61].min() if d > 0 else X[i+1:i+61].max()) - ext[i])*d/abs(D)))
            for ret in (.2, .4):
                sig = np.where((z >= k) & (drop >= MIN) & (back >= ret) & (back < .6) & ~bad)[0]
                for H in (15, 60):
                    free = -1
                    for i in sig:
                        if i <= free or i + 2 >= n: continue
                        e = o[i+1]*(1 + d*sl_); D = abs(pre[i] - ext[i]); tp = ext[i] + d*.8*D; sl = ext[i] - d*.2*D
                        if (tp - e)*d <= 0 or (e - sl)*d <= 0: continue
                        p, j, w = walk(o, h, l, cl, i+1, d, e, tp, sl, H, TAKER + MAKER, 2*TAKER + sl_, False); free = j
                        rec.append((f'A k{k} 收回{int(ret*100)}% {H}分', c, d, t[i], p, w, drop[i], vol[i-4:i+1].mean()/vm[i] if vm[i] > 0 else 0, btc(t[i], d)))
        if d > 0:                      # 互斥检验用:每个信号分钟都单独算一次结果,后面再按"全市场只持一个"挑
            for th in (.05, .06):
                for i in np.where((drop >= th) & (back >= .2) & (back < .6) & ~bad)[0]:
                    for dl in (1, 2):
                        if i + dl + 1 >= n: continue
                        e = o[i+dl]*(1 + sl_); D = abs(pre[i] - ext[i]); tp = ext[i] + .8*D; sl = ext[i] - .5*D
                        if tp <= e or e <= sl: continue
                        q, j, w = walk(o, h, l, cl, i+dl, 1, e, tp, sl, 240, TAKER + MAKER, 2*TAKER + sl_, False)
                        cand.append((th, dl, t[i], t[j], q, c, drop[i], back[i]))
        # 方法C 深针:5分钟内跌幅超过固定百分比,收回20%后进。tp/sl 以针长D计;X=出场方案
        for th in (.03, .04, .05, .06, .08):
            sig = np.where((drop >= th) & (back >= .2) & (back < .6) & ~bad)[0]
            for nm, tpf, slf, H in (('快出', .8, .2, 60), ('宽损', .8, .5, 240), ('持有', 9, .5, 240)):
                for var, sx, dl in (('', sl_, 1), ('·滑点0.2%', .002, 1), ('·晚1分钟', sl_, 2)):
                    free = -1
                    for i in sig:
                        if i <= free or i + dl + 1 >= n: continue
                        e = o[i+dl]*(1 + d*sx); D = abs(pre[i] - ext[i]); tp = ext[i] + d*tpf*D; sl = ext[i] - d*slf*D
                        if (tp - e)*d <= 0 or (e - sl)*d <= 0: continue
                        q, j, w = walk(o, h, l, cl, i+dl, d, e, tp, sl, H, TAKER + MAKER, 2*TAKER + sx, False); free = j
                        deep.append((th, nm, var, c, d, t[i], q, w, drop[i], btc(t[i], d), (sl/e - 1)*d))
        for k in (4, 6, 8, 12):
            dep = np.maximum(k*sg, MIN); lim = med*(1 - d*dep)
            f = np.zeros(n, bool); f[1:] = ((X[1:] - lim[:-1]*(1 - d*.0002))*d < 0) & ((cl[:-1] - lim[:-1])*d > 0) & ~bad[:-1]; idx = np.where(f)[0]
            for H in (15, 60):
                free = -1
                for i in idx:
                    if i <= free or i + 2 >= n: continue
                    e, D = lim[i-1], dep[i-1]*med[i-1]; e = o[i] if (o[i] - e)*d < 0 else e
                    p, j, w = walk(o, h, l, cl, i, d, e, e + d*.5*D, e - d*D, H, 2*MAKER, MAKER + TAKER + sl_, True); free = j
                    rec.append((f'B k{k} 挂单 {H}分', c, d, t[i], p, w, D/med[i-1], 0, btc(t[i], d)))
def summ(v, t):
    v, t = np.asarray(v), np.asarray(t); n = len(v)
    if n < 5: return {'n': n}
    u, inv = np.unique((t//86400).astype(int), return_inverse=True); e = np.bincount(inv, v - v.mean()); eq = np.cumsum(v[np.argsort(t)])
    return {'n': n, 'days': len(u), 'bp': round(float(v.mean()*1e4), 1), 't': round(float(v.mean()/(math.sqrt((e**2).sum())/n + 1e-12)), 2), 'win': round(float((v > 0).mean()), 3), 'worst%': round(float(v.min()*100), 2), 'sum%': round(float(v.sum()*100), 1), 'dd%': round(float((np.maximum.accumulate(eq) - eq).max()*100), 1)}
def main():
    syn = '--synthetic' in sys.argv; rec, desc, info, deep, cand = [], [], {}, [], []; bt = {}
    for q, c in enumerate(COINS[:4] if syn else COINS):
        t0 = time.time(); a = synth(q) if syn else load(c)
        if a is None or len(a) < 5000: print('无数据', c); continue
        if c == 'BTC': bt = dict(zip((a[5:, 0]//60).astype(int), a[5:, 4]/a[:-5, 4] - 1))
        btc = lambda x, d: float(bt.get(int(x//60), 0))*d
        study(c, a, rec, desc, btc, deep, cand); info[c] = [len(a), dt.datetime.fromtimestamp(a[0, 0], dt.timezone.utc).strftime('%Y-%m-%d'), dt.datetime.fromtimestamp(a[-1, 0], dt.timezone.utc).strftime('%Y-%m-%d')]; print(c, info[c], round(time.time() - t0), 's', flush=True)
    C = {}; [C.setdefault((r[0], r[2]), []).append(r) for r in rec]; split = SPLIT if not syn else 1.735e9 + 300000*60
    out = {'time': dt.datetime.now(dt.timezone.utc).isoformat(), 'synthetic': syn, 'data': info, 'tests': len(C), 'table': []}
    for (n, d), rs in sorted(C.items()):
        A = [r for r in rs if r[3] < split]; B = [r for r in rs if r[3] >= split]
        out['table'].append({'m': n, 'dir': '抄底做多' if d > 0 else '摸顶做空', 'design': summ([r[4] for r in A], [r[3] for r in A]), '_d': d})
    good = [x for x in out['table'] if x['design'].get('n', 0) >= 100]; good.sort(key=lambda x: -x['design']['t'])
    out['picked'] = []                                         # 只按设计段的 t 值选前3个,再开检验段
    for x in good[:3]:
        rs = C[(x['m'], x['_d'])]; B = [r for r in rs if r[3] >= split]; A = [r for r in rs if r[3] < split]
        by = lambda R, f: {str(k): summ([r[4] for r in R if f(r) == k], [r[3] for r in R if f(r) == k]) for k in sorted(set(map(f, R)))}
        out['picked'].append({'m': x['m'], 'dir': x['dir'], 'design': x['design'], 'holdout': summ([r[4] for r in B], [r[3] for r in B]), 'byYear': by(rs, lambda r: dt.datetime.fromtimestamp(r[3], dt.timezone.utc).year), 'byCoin': by(rs, lambda r: r[1]),
            'byDepth': by(rs, lambda r: '1:<1%' if r[6] < .01 else '2:1-2%' if r[6] < .02 else '3:2-4%' if r[6] < .04 else '4:>4%'), 'btcMove': by(rs, lambda r: 'BTC同步急动' if r[8] < -.004 else '只有该币动')})
    for x in out['table']:                                     # 选定之后才补上检验段,仅供查看
        rs = [r for r in C[(x['m'], x['_d'])] if r[3] >= split]; x['holdout'] = summ([r[4] for r in rs], [r[3] for r in rs]); del x['_d']
    LIQ = {c: i for i, c in enumerate(['BTC','ETH','SOL','XRP','ADA','AVAX','BNB','LTC','DOGE','SUI','LINK'])}
    RULE = {'跌最深优先': lambda x: -x[6], '跌最浅优先': lambda x: x[6], '流动性优先': lambda x: LIQ.get(x[5], 99), '反弹最少优先': lambda x: x[7], '反弹最多优先': lambda x: -x[7]}
    out['mutex'] = []
    for th in (.05, .06):
        for dl in (1, 2):
            for nm, key in RULE.items():
                for skip, S0 in (('全部', ()), ('不含BTC/ETH', ('BTC','ETH'))):
                    by = {}; [by.setdefault(x[2], []).append(x) for x in cand if x[0] == th and x[1] == dl and x[5] not in S0]
                    free, R = -1, []
                    for tt in sorted(by):
                        if tt <= free: continue
                        x = min(by[tt], key=key); R.append(x); free = x[3]
                    f = lambda Q: summ([x[4] for x in Q], [x[2] for x in Q])
                    run = mx = 0
                    for x in R: run = run + 1 if x[4] < 0 else 0; mx = max(mx, run)
                    e = {'th': th, 'late': dl - 1, 'rule': nm, 'coins': skip, 'design': f([x for x in R if x[2] < split]), 'holdout': f([x for x in R if x[2] >= split]), 'maxLoseRun': mx}
                    if dl == 1 and not S0: e['byYear'] = {str(y): f([x for x in R if dt.datetime.fromtimestamp(x[2], dt.timezone.utc).year == y]) for y in range(2023, 2027)}; e['coin'] = {c: sum(x[5] == c for x in R) for c in COINS}; e['last'] = [[dt.datetime.fromtimestamp(x[2] + 28800, dt.timezone.utc).strftime('%m-%d %H:%M'), x[5], round(x[4]*100, 2)] for x in R if x[2] >= split][-30:]
                    if dl == 1 and not S0 and nm == '跌最深优先': e['trades'] = [[int(x[2]), x[5], round(x[4]*100, 3), round(x[6]*100, 2), int(x[3])] for x in R]   # 逐笔:时间、币、收益%、跌幅%、离场时间
                    out['mutex'].append(e)
    out['indep'] = {}                                          # 各币独立持仓:同一币持仓期间不重复开,币与币互不影响
    for th in (.05, .06):
        fc, R = {}, []
        for x in sorted((x for x in cand if x[0] == th and x[1] == 1), key=lambda x: x[2]):
            if x[2] > fc.get(x[5], -1): R.append([int(x[2]), x[5], round(x[4]*100, 3), round(x[6]*100, 2), int(x[3])]); fc[x[5]] = x[3]
        out['indep'][str(th)] = R
    out['deep'] = []; G = {}; [G.setdefault((r[0], r[1], r[2], r[4]), []).append(r) for r in deep]
    yr = lambda r: dt.datetime.fromtimestamp(r[5], dt.timezone.utc).year; S = lambda R: summ([r[6] for r in R], [r[5] for r in R])
    def drop3(R):
        dd = {}; [dd.setdefault(int(r[5]//86400), []).append(r[6]) for r in R]; top = sorted(dd, key=lambda k: -sum(dd[k]))[:3]
        return S([r for r in R if int(r[5]//86400) not in top]), [[dt.datetime.fromtimestamp(k*86400, dt.timezone.utc).strftime('%Y-%m-%d'), round(sum(dd[k])*100, 1), len(dd[k])] for k in top]
    for (th, nm, var, d), R in sorted(G.items()):
        e = {'th': th, 'exit': nm, 'var': var, 'dir': '多' if d > 0 else '空', 'design': S([r for r in R if r[5] < split]), 'holdout': S([r for r in R if r[5] >= split])}
        if not var and d > 0: e['no3'], e['top3'] = drop3(R); e['byYear'] = {str(y): S([r for r in R if yr(r) == y]) for y in sorted(set(map(yr, R)))}; e['byCoin'] = {c: S([r for r in R if r[3] == c]) for c in COINS}; e['btc'] = {'同步': S([r for r in R if r[9] < -.004]), '单独': S([r for r in R if r[9] >= -.004])}; e['stopMed%'] = round(float(np.median([r[10] for r in R])*100), 2)
        out['deep'].append(e)
    D = np.array(desc, float); out['rebound'] = []
    for k in (5, 8, 12):
        for d in (1, -1):
            m = (D[:, 0] == k) & (D[:, 1] == d); q = D[m]
            if len(q) > 5: out['rebound'].append({'k': k, 'dir': '下插' if d > 0 else '上插', 'n': int(m.sum()), 'drop%': round(float(np.median(q[:, 3])*100), 2), **{f'{s}分%': round(float(q[:, 4+i].mean()*100), 3) for i, s in enumerate((5, 15, 60))}, '60分上涨占比': round(float((q[:, 6] > 0).mean()), 3), '1小时内再创新低占比': round(float((q[:, 7] < 0).mean()), 3)})
    json.dump(out, open('wick-selftest.json' if syn else 'data/wick.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps({'picked': [{k: x[k] for k in ('m','dir','design','holdout')} for x in out['picked']]}, ensure_ascii=False))
if __name__ == '__main__': main()
