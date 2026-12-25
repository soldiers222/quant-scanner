"""4小时信号的门槛是否过高:逐年样本外,比较只做最强的 0.5%~20%,以及按最近90天自动调整的门槛。写 data/threshold.json,不改模型。"""
import os, sys, json, math, datetime as dt
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H_, '..', 'swing', 'swing.py')).read()
def rep(a, b):
    global src
    assert src.count(a) == 1, a[:60]; src = src.replace(a, b)
rep("return g, {k: float(np.quantile(np.abs(f(Xt)), .98)) for k, f in g.items()}", "QT.append(np.quantile(np.abs(g['平均'](Xt)), LV)); return g, {k: float(np.quantile(np.abs(f(Xt)), .98)) for k, f in g.items()}")
rep("            for lab, q in (('全部'", "            if k == '平均': PP.append((y, a0, a1, sel, P.copy()))\n            for lab, q in (('全部'")
rep("    g, th, M = fit(int(t[-1]) + 10**9)", "    g, th, M = fit(int(t[-1]) + 10**9); globals()['D'] = dict(t=t, Y=Y, G=G, N=N, sel=ok); return")
LV = [.80, .90, .95, .97, .98, .99, .995]; S = {'__name__': 'swing', 'QT': [], 'PP': [], 'LV': LV}; exec(compile(src, 'swing', 'exec'), S); sys.argv = ['x', '--live']; S['live']()
D, C, SIDE, desc, ts = S['D'], S['C'], S['SIDE'], S['desc'], S['ts']; t, Y, G, N, H = D['t'], D['Y'], D['G'], D['N'], 4; ys = [p[0] for p in S['PP']]; end = int(t[-1]); shp = Y.shape
P = np.zeros(shp); SEL = np.zeros(shp, bool)
for y, a0, a1, sel, p in S['PP']: P[sel] = p[sel]; SEL |= sel
A = np.abs(P)
def run(TH):                                              # TH: 每小时一个门槛
    fc = [-1]*len(C); R = []; I, Jj = np.nonzero(SEL & (A > TH[:, None]))
    for i, j in zip(I, Jj):
        if i >= fc[j]: d = np.sign(P[i, j]); R.append((t[i] + 3600, t[i] + 3600*5, j, d*(Y[i, j] - G[i, j]) - 2*SIDE[j], d)); fc[j] = i + H
    R = np.array(R).reshape(-1, 5); f = lambda a, b: R[(R[:, 0] >= a) & (R[:, 0] < b)]; w = 1/len(C); yr = {}
    for y in ys: q = f(ts(y), ts(y + 1)); yr[y] = [len(q), round(float(q[:, 3].mean()*1e4), 1) if len(q) else None, round(float(q[:, 3].sum()*w*100), 1)]
    dd = np.unique(R[:, 0]//86400); return {'22-24': desc(f(ts(2022), ts(2025)), ts(2022), ts(2025), w), '25-26': desc(f(ts(2025), end), ts(2025), end, w), '逐年[笔,bp,年收益%]': yr, '有信号的天占比': round(len(dd)/((end - ts(2022))/86400), 2), '最长空档天': int(np.diff(dd).max()), '最近90天笔数': int((R[:, 0] > end - 90*86400).sum())}
out = {'time': dt.datetime.now(dt.timezone.utc).isoformat(), '固定门槛': {}, '实际超过比例%': {}, '自适应': {}}
for k, q in enumerate(LV):
    TH = np.full(N, 9e9)
    for (y, a0, a1, _, _), qt in zip(S['PP'], S['QT']): TH[(t >= a0) & (t < a1)] = qt[k]
    out['固定门槛'][f'前{round((1-q)*100,1)}%'] = run(TH); m = SEL & (A > TH[:, None]); out['实际超过比例%'][f'前{round((1-q)*100,1)}%'] = {y: round(float(m[(t >= ts(y)) & (t < ts(y+1))].sum()/max(1, SEL[(t >= ts(y)) & (t < ts(y+1))].sum())*100), 2) for y in ys} | {'最近90天': round(float(m[t > end - 90*86400].sum()/max(1, SEL[t > end - 90*86400].sum())*100), 2)}
for days in (30, 90):                                     # 自适应:每天用之前N天的预测强度重定门槛
    for q in (.95, .98):
        TH = np.full(N, 9e9)
        for i in range(0, N, 24):
            a = max(0, i - days*24); z = A[a:i][SEL[a:i]]
            if len(z) > 2000: TH[i:i+24] = np.quantile(z, q)
        out['自适应'][f'{days}天,前{round((1-q)*100)}%'] = run(TH)
# 预测强度分段:每一段单独赚不赚钱(门槛降低后新增的那部分)
E = {y: qt for (y, *_), qt in zip(S['PP'], S['QT'])}; B = {}; yi = np.array([dt.datetime.fromtimestamp(int(x), dt.timezone.utc).year for x in t])
for a in range(len(LV)):
    lo = np.array([E[y][a] if y in E else 9e9 for y in yi]); hi = np.array([E[y][a+1] if y in E and a + 1 < len(LV) else 9e9 for y in yi]); m = SEL & (A > lo[:, None]) & (A <= hi[:, None]); g = np.sign(P)*(Y - G)
    B[f'{LV[a]}~{LV[a+1] if a+1<len(LV) else 1}'] = {lab: {'个数': int((m & z).sum()), '扣费前bp': round(float(g[m & z].mean()*1e4), 1), '成本bp': round(float((np.broadcast_to(2*SIDE, shp)[m & z]).mean()*1e4), 1)} for lab, z in (('22-24', ((t >= ts(2022)) & (t < ts(2025)))[:, None]), ('25-26', (t >= ts(2025))[:, None]))}
r_ = json.load(open('data/season-replay.json')); idx = {int(x): i for i, x in enumerate(t)}; th26 = S['QT'][-1][4]; W = {}; pa, pb = [], []
for x in r_['rows']:
    i = idx.get(int(x['t']))
    if i is None or not SEL[i].all(): continue
    w = dt.datetime.fromtimestamp((x['t'] - 345600)//604800*604800 + 345600, dt.timezone.utc).strftime('%Y-%m-%d'); z = W.setdefault(w, [0, 0, 0]); z[0] += 11; z[1] += int((A[i] > th26).sum()); z[2] += sum(abs(k or 0) > 1 for k in x['k']); pa += (P[i]/th26).tolist(); pb += [k or 0 for k in x['k']]
pa, pb = np.array(pa), np.array(pb); out['线上模型对比'] = {'每周[币时,回测模型超门槛,线上模型超门槛]': W, '两者预测相关': round(float(np.corrcoef(pa, pb)[0, 1]), 3), '预测强度中位(相对各自门槛)': [round(float(np.median(np.abs(pa))), 3), round(float(np.median(np.abs(pb))), 3)], '98分位': [round(float(np.quantile(np.abs(pa), .98)), 3), round(float(np.quantile(np.abs(pb), .98)), 3)]}
out['分段'] = B; json.dump(out, open('data/threshold.json', 'w'), ensure_ascii=False, indent=1); print('ok')
