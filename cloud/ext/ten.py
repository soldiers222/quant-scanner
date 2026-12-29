"""评估第二组10个公式。①三次真实暴跌(2020-03、2021-05、2022-11)里顺势系统是事前还是事后降风险;②LPPLS、波动聚集(Hawkes)、卡尔曼、马尔可夫叠加到顺势;③注意力式相似片段预测;④蒙特卡洛尾部。
每天0点(UTC)用已收完的数据决定,次日收益。写 data/ten.json,不改模型,不下单。"""
import os, sys, io, csv, json, math, time, zipfile, urllib.request, urllib.error, datetime as dt, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np
warnings.filterwarnings('ignore'); U = dt.timezone.utc; SYN = '--synthetic' in sys.argv; FN = '/tmp/ten.json' if SYN else 'data/ten.json'; out = {'time': dt.datetime.now(U).isoformat()}; r_ = lambda x, n=2: round(float(x), n)
save = lambda: json.dump(out, open(FN, 'w'), ensure_ascii=False, indent=1, default=float)
C = ['BTC', 'ETH', 'SOL', 'XRP', 'DOGE', 'BNB', 'ADA', 'LINK', 'AVAX', 'LTC', 'SUI']; K = 11; SIDE = np.array([4.6, 4.7, 5, 5.5, 7, 5.5, 7, 7, 7, 7, 7])/1e4; D0 = (dt.date(2018, 1, 1) - dt.date(1970, 1, 1)).days; now = dt.datetime.now(U); DN = (now.date() - dt.date(1970, 1, 1)).days - D0
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
def rows(b): z = zipfile.ZipFile(io.BytesIO(b)); return [x for x in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if x and x[0].isdigit()]
def kl(c, iv, step, y0):
    b = 'https://data.binance.vision/data/spot'; M = [(y, m) for y in range(y0, now.year + 1) for m in range(1, 13) if (y, m) < (now.year, now.month)]
    u = [f'{b}/monthly/klines/{c}USDT/{iv}/{c}USDT-{iv}-{y}-{m:02d}.zip' for y, m in M] + [f'{b}/daily/klines/{c}USDT/{iv}/{c}USDT-{iv}-{now.year}-{now.month:02d}-{d:02d}.zip' for d in range(1, now.day)]; n = DN*86400//step; a = np.full(n, np.nan)
    with ThreadPoolExecutor(12) as p:
        for x in p.map(get, u):
            for r in (rows(x) if x else ()):
                t = int(r[0]); t //= 1000 if t < 1e14 else 10**6; i = (t - D0*86400)//step
                if 0 <= i < n: a[i] = float(r[4])
    return a
if SYN:
    g = np.random.default_rng(5); n = DN*24; v = np.exp(np.repeat(np.cumsum(g.normal(0, .15, DN))*.0 + g.normal(0, .3, DN), 24)); m = g.standard_t(4, n)*.004*v; H = np.stack([np.exp(np.cumsum(m + g.standard_t(4, n)*.003*v - 5e-6))*100 for _ in C], 1); M5 = np.exp(np.cumsum(g.standard_t(4, 400000)*.0008))
else: H = np.stack([kl(c, '1h', 3600, 2018 if q < 6 else 2019) for q, c in enumerate(C)], 1); M5 = kl('BTC', '5m', 300, 2022); M5 = M5[(dt.date(2022, 1, 1) - dt.date(1970, 1, 1)).days*288 - D0*288:]
for j in range(K):                                                # 停牌缺口用前值补,上市前仍为空
    f = np.flatnonzero(np.isfinite(H[:, j]))
    if len(f): i = np.maximum.accumulate(np.where(np.isfinite(H[:, j]), np.arange(len(H)), -1)); H[f[0]:, j] = H[i[f[0]:], j]
lh = np.log(H); d = lh[23::24]; nd = len(d); day = D0 + np.arange(nd); r1 = np.vstack([np.full((1, K), np.nan), np.diff(lh, axis=0)]); cs = np.cumsum(np.vstack([np.zeros(K), np.nan_to_num(r1)**2]), 0); ds = lambda i: str(dt.date(1970, 1, 1) + dt.timedelta(int(day[i]))); D = lambda s: (dt.date.fromisoformat(s) - dt.date(1970, 1, 1)).days - D0
e = np.arange(nd)*24 + 24; ann = np.full((nd, K), np.nan); ann[30:] = np.sqrt((cs[e[30:]] - cs[e[30:] - 720])/720*8760); lagd = lambda n: np.vstack([np.full((n, K), np.nan), d[n:] - d[:-n]]); mom = [lagd(n) for n in (7, 14, 28)]; have = np.isfinite(mom[2]) & np.isfinite(lagd(31)); size = np.where(have, np.clip(.4/ann, 0, 1), 0)
ret = np.vstack([np.exp(np.diff(d, axis=0)) - 1, np.full((1, K), np.nan)]); ret = np.nan_to_num(ret)             # ret[i]=第i天收盘决定后,下一天的涨跌
nc = np.maximum(have.sum(1), 1)[:, None]; TR = np.where(have, sum(np.sign(np.nan_to_num(x)) for x in mom)/3*size, 0)/nc
def pnl(w): return (w*ret).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), w]), axis=0))*SIDE).sum(1)
def vt(w):
    p = pnl(w); k = np.ones(nd)
    for i in range(nd):
        x = p[max(0, i - 60):i]; x = x[x != 0]
        if len(x) >= 20: k[i] = min(1, max(.25, .15/max(x.std()*365**.5, .02)))
    return w*k[:, None], k
TV, kv = vt(TR); HOLD = np.where(have, 1., 0)/nc; P0, P1, CUT = D('2020-02-15'), D('2025-01-01'), nd - 1
def per(p, a, b): x = p[a:b]; q = np.r_[0, np.cumsum(x)]; return {'夏普': r_(x.mean()/(x.std() + 1e-12)*365**.5), '年化%': r_(x.mean()*36500, 1), '回撤%': r_((np.maximum.accumulate(q) - q).max()*100, 1), '最差日%': r_(x.min()*100, 1)}
two = lambda w: {'20-24': per(pnl(w), P0, P1), '25-26': per(pnl(w), P1, CUT)}
def boot(w, b=TV, B=3000, bl=20):
    x, y = pnl(w)[P0:CUT], pnl(b)[P0:CUT]; n = len(x); g = np.random.default_rng(1); s = lambda z: z.mean(1)/(z.std(1) + 1e-12)*365**.5; i = ((g.integers(0, n, (B, n//bl + 1))[:, :, None] + np.arange(bl)) % n).reshape(B, -1)[:, :n]; q = s(x[i]) - s(y[i]); return {'夏普差90%区间': [r_(v) for v in np.percentile(q, [5, 95])], '没有改善的概率%': r_((q <= 0).mean()*100, 0)}
out['基准'] = {'一直持有': two(HOLD), '顺势': two(TR), '顺势+目标波动': two(TV)}
# ---- LPPLS(BTC日线;线性化拟合,网格搜索 tc、m、ω;10个窗口里合格的占比=信心)
y = d[:, 0]; CONF = np.zeros(nd); NEG = np.zeros(nd); TCm = np.full(nd, np.nan); nw = 0
for Lw in range(60, 361, 30):
    i0 = np.arange(Lw - 1, nd); Yw = np.lib.stride_tricks.sliding_window_view(y, Lw).copy(); good = np.isfinite(Yw).all(1); Yw = np.nan_to_num(Yw); Yw -= Yw.mean(1, keepdims=True); best = np.full(len(Yw), np.inf); par = np.zeros((len(Yw), 4)); tt = np.arange(Lw)
    for tc in (2, 5, 10, 15, 25, 40, 60):
        x = Lw - 1 + tc - tt; lx = np.log(x)
        for m in (.1, .2, .35, .5, .65, .8, .9):
            f = x**m
            for w in (4, 6, 7, 8, 9.5, 11, 13, 15):
                X = np.stack([np.ones(Lw), f, f*np.cos(w*lx), f*np.sin(w*lx)], 1); sc = np.abs(X).max(0); Q, R = np.linalg.qr(X/sc); z = Yw@Q; rs = (Yw**2).sum(1) - (z**2).sum(1); q = rs < best
                if q.any():
                    be = np.linalg.solve(R, z[q].T).T/sc; Cc = np.hypot(be[:, 2], be[:, 3]); dmp = m*np.abs(be[:, 1])/(w*Cc + 1e-12); best[q] = rs[q]; par[q] = np.stack([np.sign(be[:, 1]), np.where((m > .1) & (m < .9) & (w >= 6) & (w <= 13) & (dmp >= .8), 1, 0), np.full(q.sum(), tc), 1 - rs[q]/((Yw[q]**2).sum(1) + 1e-12)], 1)
    ok = good & (par[:, 1] > 0) & (par[:, 3] > .8); CONF[i0] += ok & (par[:, 0] < 0); NEG[i0] += ok & (par[:, 0] > 0); nw += 1
CONF /= nw; NEG /= nw
fwd = lambda n: np.array([y[i + n] - y[i] if i + n < nd else np.nan for i in range(nd)]); dd = lambda n: np.array([y[i + 1:i + n + 1].min() - y[i] if i + n < nd else np.nan for i in range(nd)]); f30, d30 = fwd(30), dd(30); m0 = np.arange(nd) >= 400; m0 &= np.isfinite(f30)
def ev(sig): a = m0 & sig; i = np.flatnonzero(a); g = (np.diff(i) > 30).sum() + 1 if len(i) else 0; return {'天数': int(a.sum()), '独立段数': int(g), '之后30天平均%': r_(f30[a].mean()*100, 1) if a.any() else None, '30天内跌超20%的比例%': r_((d30[a] < math.log(.8)).mean()*100, 1) if a.any() else None}
out['LPPLS'] = {'平时': ev(np.ones(nd, bool)), '有泡沫迹象(信心≥0.1)': ev(CONF >= .1), '较强(≥0.3)': ev(CONF >= .3), '出现天数占比%': r_((CONF[400:] >= .1).mean()*100, 1), '现在': r_(CONF[-1])}
# ---- 波动聚集度(Hawkes 分枝比的方差估计):BTC 每小时涨跌超过1.5倍近期波动记一次事件,30天,每天一格
sg = np.sqrt(np.maximum((cs[720:, 0] - cs[:-720, 0])/720, 1e-12)); evn = np.zeros(len(lh)); evn[721:] = np.abs(r1[721:, 0]) > 1.5*sg[1:-1] if len(sg[1:-1]) == len(lh) - 721 else np.abs(r1[721:, 0]) > 1.5*sg[1:len(lh) - 720]; cn = evn[:nd*24].reshape(nd, 24).sum(1); HK = np.zeros(nd)
for i in range(60, nd): x = cn[i - 29:i + 1]; HK[i] = max(0, 1 - 1/math.sqrt(max(1, x.var()/max(x.mean(), 1e-9))))
def hot(z, q=.9): o = np.zeros(nd, bool); o[430:] = [z[i] > np.quantile(z[60:i], q) for i in range(430, nd)]; return o
hk = hot(HK); out['波动聚集'] = {'平时': ev(np.ones(nd, bool)), '最高10%时': ev(hk), '现在分枝比': r_(HK[-1])}
half = lambda b: np.where(b, .5, 1)[:, None]; lp = CONF >= .1; O = {'LPPLS提示时多头减半': np.where((TV > 0) & lp[:, None], TV*.5, TV), 'LPPLS提示时清空多头': np.where((TV > 0) & lp[:, None], 0, TV), '波动聚集最高10%时减半': TV*half(hk)}
# ---- 卡尔曼(局部线性趋势:价格水平+速度)代替 7/14/28 天方向
def kal(c, q):
    x = d[:, c]; o = np.zeros(nd); s = np.zeros(nd); F = np.array([[1, 1], [0, 1.]]); f = np.flatnonzero(np.isfinite(x))
    if len(f) < 60: return o
    a = np.array([x[f[0]], 0.]); P = np.eye(2)*1e-2; Rn = 4e-4
    for i in range(f[0] + 1, nd):
        sd2 = np.nan_to_num(ann[i - 1, c]**2/365, nan=2e-3) or 2e-3; Qn = np.array([[sd2, 0], [0, sd2*q]]); a = F@a; P = F@P@F.T + Qn; S = P[0, 0] + Rn; k = P[:, 0]/S; a = a + k*(x[i] - a[0]); P = P - np.outer(k, P[0]); o[i] = a[1]/math.sqrt(P[1, 1])
    return o
for q, nm in ((3e-3, '快'), (6e-4, '中'), (1e-4, '慢')): Z = np.stack([kal(c, q) for c in range(K)], 1); O[f'卡尔曼速度代替方向({nm})'] = vt(np.where(have, np.clip(Z, -1, 1)*size, 0)/nc)[0]
# ---- 马尔可夫:5种状态(日涨跌÷近30天日波动),只用以前各币的转移统计下一天平均涨跌
z = np.vstack([np.full((1, K), np.nan), np.diff(d, axis=0)])/(ann/365**.5); st = np.digitize(np.nan_to_num(z), [-1.5, -.5, .5, 1.5]); v = np.isfinite(z) & have; cnt = np.zeros((5, 5)); su = np.zeros(5); n_ = np.zeros(5); MK = np.zeros((nd, K)); pv = None
for i in range(1, nd):
    if pv is not None:
        for c in np.flatnonzero(v[i] & v[i - 1]): cnt[st[i - 1, c], st[i, c]] += 1; su[st[i - 1, c]] += np.clip(z[i, c], -4, 4); n_[st[i - 1, c]] += 1
    pv = 1
    if n_.min() > 100: mu = su/n_; MK[i] = np.where(v[i], np.clip(mu[st[i]]*5, -1, 1), 0)
out['马尔可夫'] = {'转移%(行=今天 急跌/跌/平/涨/大涨)': (cnt/cnt.sum(1, keepdims=True)*100).round(0).tolist(), '次数': cnt.sum(1).tolist()}; O['马尔可夫单独做'] = MK*size/nc; O['马尔可夫反向时顺势减半'] = np.where(MK*TV < 0, TV*.5, TV)
out['叠加到顺势+目标波动'] = {k: {**two(w), **boot(w)} for k, w in O.items()}; save()
# ---- 三次暴跌:事前还是事后降风险
EV = {'2020年3月': ('2020-03-07', '2020-03-12', '2020-03-16'), '2021年5月': ('2021-05-12', '2021-05-19', '2021-05-23'), '2022年11月': ('2022-11-05', '2022-11-08', '2022-11-10')}; X = {}
for nm, (a, b, c) in EV.items():
    a, b, c = D(a), D(b), D(c); w = lambda W, i: r_(W[i].sum()*100, 1)
    X[nm] = {'BTC 期间%': r_((math.exp(y[c] - y[a - 1]) - 1)*100, 1), 'BTC 最狠一天%': r_(ret[a - 1:c, 0].min()*100, 1), '净仓位%(前30天/前7天/前1天/当天收盘后/3天后)': {k: [w(W, b - 31), w(W, b - 8), w(W, b - 1), w(W, b), w(W, b + 3)] for k, W in (('顺势', TR), ('顺势+目标波动', TV))}, '期间盈亏%': {k: r_(pnl(W)[a - 1:c].sum()*100, 1) for k, W in (('一直持有', HOLD), ('顺势', TR), ('顺势+目标波动', TV), ('LPPLS清空多头', O['LPPLS提示时清空多头']), ('卡尔曼(中)', O['卡尔曼速度代替方向(中)']))}, 'LPPLS信心(前30天最高/前1天)': [r_(CONF[b - 30:b].max()), r_(CONF[b - 1])], '波动聚集报警(前30天有几天)': int(hk[b - 30:b].sum()), '参与币数': int(have[b].sum())}
out['三次暴跌'] = X; q = []; big = [i for i in range(P0, CUT) if ret[i, 0] < -.08]
for i in big: q.append([ds(i + 1), r_(ret[i, 0]*100, 1), r_(TV[i].sum()*100, 1), r_(pnl(TV)[i]*100, 1), r_(pnl(HOLD)[i]*100, 1)])
out['BTC单日跌超8%的日子'] = {'次数': len(q), '前一天已是净空或空仓的次数': sum(x[2] <= 0 for x in q), '顺势+目标波动平均%': r_(np.mean([x[3] for x in q])) if q else None, '持有平均%': r_(np.mean([x[4] for x in q])) if q else None, '列=[日期,BTC%,前一天净仓位%,本系统当天%,持有当天%]': q}
# ---- 蒙特卡洛:20天一段抽样,未来180天最大回撤;跳跃压力;误差
p = pnl(TV)[P0:CUT]; g = np.random.default_rng(3); n = len(p)
def mc(p, N, days=180, bl=20): i = ((g.integers(0, len(p), (N, days//bl))[:, :, None] + np.arange(bl)) % len(p)).reshape(N, -1); q = np.cumsum(p[i], 1); q = np.c_[np.zeros(N), q]; return (np.maximum.accumulate(q, 1) - q).max(1)*100, q[:, -1]*100
for nm, pp in (('顺势', pnl(TR)[P0:CUT]), ('顺势+目标波动', p)): a, b = mc(pp, 20000); out.setdefault('蒙特卡洛180天', {})[nm] = {'回撤中位%': r_(np.median(a), 1), '回撤95分位%': r_(np.quantile(a, .95), 1), '回撤99分位%': r_(np.quantile(a, .99), 1), '回撤超25%的概率%': r_((a > 25).mean()*100, 2), '180天后亏钱的概率%': r_((b < 0).mean()*100, 1)}
out['蒙特卡洛误差'] = {str(N): r_(np.std([np.quantile(mc(p, N)[0], .95) for _ in range(40)]), 3) for N in (600, 2400, 9600)}
try:
    J = json.load(open('data/monitor.json'))['sw']; now_ = {}
    for bk, nm in (('tr', '顺势'), ('trv', '顺势+目标波动')):
        s = np.array([J[bk]['pos'].get(c, {}).get('s', 0) for c in C]); now_[nm] = {'净仓位%': r_(s.sum()/K*100, 1), '总仓位%': r_(np.abs(s).sum()/K*100, 1)}
        for lab, dte in (('2020-03-12', '2020-03-12'), ('2021-05-19', '2021-05-19'), ('2022-11-09', '2022-11-09')): i = D(dte) - 1; x = np.where(np.isfinite(d[i]), ret[i], np.median(ret[i][np.isfinite(d[i])])); now_[nm][f'重演{lab}亏赚%'] = r_((s*x).sum()/K*100, 2)
        now_[nm]['所有币一天反向10%%亏'.replace('%%', '%')] = r_(-np.abs(s).sum()/K*10, 2)
    out['现在的模拟仓位压力'] = now_
except Exception as ex: out['现在的模拟仓位压力'] = repr(ex)[:100]
save()
# ---- 注意力式相似片段:用最近片段和所有以前片段(结果已出)的相似度做 softmax 加权
def att(x, w, h, step, start, lab, cost):
    r = np.diff(x); r = np.nan_to_num(r); idx = np.arange(w, len(x) - h - 1, step); W = np.stack([r[i - w:i] for i in idx]).astype('f4'); s = W.std(1, keepdims=True) + 1e-9; W /= np.linalg.norm(W, axis=1, keepdims=True) + 1e-9; Y = (x[idx + h] - x[idx]).astype('f4'); Z = np.clip(Y/(s[:, 0]*math.sqrt(h)), -4, 4); pr = np.full(len(idx), np.nan, 'f4'); gap = h//step + 1; st = int(len(idx)*start); B = 1500
    for a in range(st, len(idx), B):
        e_ = min(a + B, len(idx)); S = W[a:e_]@W[:e_].T; lim = np.arange(a, e_)[:, None] - gap; S[np.arange(e_)[None] > lim] = -9; tau = .06; m = S.max(1, keepdims=True); E = np.exp((S - m)/tau); pr[a:e_] = (E@Z[:e_])/E.sum(1)
    q = np.isfinite(pr) & np.isfinite(Y); P, Yq = pr[q], Y[q]; o = {'次数': int(q.sum()), '预测与实际相关': r_(np.corrcoef(P, Yq)[0, 1], 3), '方向对%': r_((np.sign(P) == np.sign(Yq)).mean()*100, 1)}
    hf = np.arange(len(P)) >= len(P)//2
    for nm, k in (('最强10%', .9), ('最强2%', .98)): t = np.abs(P) >= np.quantile(np.abs(P), k); g_ = np.sign(P)*Yq*1e4; o[nm + '毛bp(前半/后半)'] = [r_(g_[t & ~hf].mean(), 1), r_(g_[t & hf].mean(), 1)]
    o['来回成本bp'] = cost; return o
out['相似片段预测'] = {}
try:
    M = M5[np.isfinite(M5)]; out['相似片段预测']['BTC 未来20分钟'] = att(np.log(M), 24, 4, 4, .3, '', 9.2); save()
    for c, j in (('BTC', 0), ('ETH', 1), ('SOL', 2)): x = lh[:, j]; out['相似片段预测'][f'{c} 未来4小时'] = att(x[np.isfinite(x)], 48, 4, 1, .35, '', 10)
except Exception as ex: out['相似片段预测']['错误'] = repr(ex)[:200]
save(); print(json.dumps(out, ensure_ascii=False, default=float))
