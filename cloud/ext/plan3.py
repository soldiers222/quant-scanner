"""评估"特征周期层+标签预测层+策略组合层"方案:①BTC→其他币波动率溢出;②信号衰减、马尔可夫定持仓上限;③三重屏障标签 × HGB/LightGBM/CatBoost × 是否加费率、持仓量、溢出特征;④汤普森采样 对 波动率平价。
逐年滚动样本外,训练和检验之间隔开一个持仓期。写 data/plan3.json,不改模型,不下单。"""
import sys, os, json, math, io, csv, zipfile, warnings
from concurrent.futures import ThreadPoolExecutor
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'guide.py')).read(); s = s[:s.index("# ---- 加密顺势+目标波动")]; g_ = {'__name__': 'x', '__file__': os.path.join(H_, 'guide.py')}; exec(s, g_)
np, ts, C, K, N, t, o, h, l, c, lc, r1, X, fine, ok, Y, G, Z, F, sg, di, nd, dd_, SIDE, SYN, roll, lag, fr, PP, BASE, kv, pnl, car, W0 = [g_[k] for k in ('np', 'ts', 'C', 'K', 'N', 't', 'o', 'h', 'l', 'c', 'lc', 'r1', 'X', 'fine', 'ok', 'Y', 'G', 'Z', 'F', 'sg', 'di', 'nd', 'dd_', 'SIDE', 'SYN', 'roll', 'lag', 'fr')] + [g_['S']['PP']] + [g_[k] for k in ('BASE', 'kv', 'pnl', 'car', 'W0')]
desc, get = g_['S']['desc'], g_['S']['get']; warnings.filterwarnings('ignore'); out = {}; FN = '/tmp/plan3.json' if SYN else 'data/plan3.json'; r_ = lambda x, n=2: round(float(x), n); YS = list(range(2022, 2027)); END = int(t[-1]); ii_ = np.arange(N); P1 = ts(2025)
def save(): json.dump(out, open(FN, 'w'), ensure_ascii=False, indent=1, default=float)
# ---- ① 波动率溢出:预测未来1/4/24小时波动,自己的历史波动 对 再加BTC的历史波动
pk = np.log(h/l)**2/(4*math.log(2)) + 1e-9; m1, m24, m168 = [np.log(roll(pk, n))/2 for n in (1, 24, 168)]; sp = {}
def oos(j, k, hh):
    y = np.full(N, np.nan); q = np.log(roll(pk[:, [j]], hh)[:, 0])/2; y[:N - hh] = q[hh:]; A0 = np.c_[np.ones(N), m1[:, j], m24[:, j], m168[:, j]]; A1 = np.c_[A0, m1[:, k], m24[:, k], m168[:, k]]; good = np.isfinite(A1).all(1) & np.isfinite(y); R = {}
    for y0 in YS:
        a, b = ts(y0), min(ts(y0 + 1), END); tr = good & (t < a - (hh + 1)*3600); te = good & (t >= a) & (t < b)
        if tr.sum() < 3000 or te.sum() < 500: continue
        e = [((y[te] - A[te]@np.linalg.lstsq(A[tr], y[tr], rcond=None)[0])**2).sum() for A in (A0, A1)]; v = ((y[te] - y[tr].mean())**2).sum(); R[y0] = [1 - e[0]/v, 1 - e[1]/v]
    return R
for hh in (1, 4, 24):
    q = {}
    for j in range(1, K): R = oos(j, 0, hh); q[C[j]] = [r_(np.mean([x[0] for x in R.values()]), 3), r_(np.mean([x[1] for x in R.values()]), 3), sum(x[1] > x[0] for x in R.values()), len(R)]
    R = oos(0, 2, hh); sp[f'未来{hh}小时 列=[只用自己,加BTC,变好的年数,年数]'] = {**q, '对照:BTC加SOL': [r_(np.mean([x[0] for x in R.values()]), 3), r_(np.mean([x[1] for x in R.values()]), 3), sum(x[1] > x[0] for x in R.values()), len(R)]}
out['①波动率溢出 解释力'] = sp; save()
# ---- ② 衰减
P0 = np.zeros(lc.shape); TH = np.full(N, np.inf)
for y0, a0, a1, sel, p, th in PP: P0[sel] = p[sel]; TH[(t >= a0) & (t < a1)] = th
st = np.abs(P0) > TH[:, None]; dec = {}
for hh in (1, 2, 4, 8, 12, 24, 48, 72):
    y = np.full(lc.shape, np.nan); y[:N - hh - 1] = np.log(o[hh + 1:]/o[1:N - hh]); v = np.where(st & np.isfinite(y), np.sign(P0)*y*1e4, np.nan); w = t//604800; e = {}
    for nm, m in (('22-24', t < P1), ('25-26', t >= P1)): z = v[m]; f = np.isfinite(z); x = z[f]; W = np.broadcast_to(w[m][:, None], z.shape)[f]; u, iv = np.unique(W, return_inverse=True); se = math.sqrt((np.bincount(iv, x - x.mean())**2).sum())/len(x) if len(x) else 1; e[nm] = [r_(x.mean(), 1), r_(x.mean()/(se + 1e-9))] if len(x) > 30 else None
    dec[f'{hh}小时'] = e
out['②4小时信号 按持有时间的毛利bp和t(成本约11bp)'] = dec; mk = {}
def lam(sx): T_ = np.zeros((5, 5)); a, b = sx[:-1].ravel(), sx[1:].ravel(); q = (a >= 0) & (b >= 0); np.add.at(T_, (a[q], b[q]), 1); T_ /= T_.sum(1, keepdims=True); ev = np.sort(np.abs(np.linalg.eigvals(T_)))[::-1]; return float(ev[1])
for hh in (1, 4, 24):
    ix = np.arange(720, N - 1, hh); rr = (lc[ix] - lc[ix - hh])/sg[ix]/math.sqrt(hh); vv = np.log(roll(pk, hh)[ix])/2 - m168[ix]; f = lambda z, q: np.where(np.isfinite(z), np.digitize(np.nan_to_num(z), q), -1); a = lam(f(rr, [-1.5, -.5, .5, 1.5])); b = lam(f(vv, np.nanquantile(vv, [.2, .4, .6, .8]))); T5 = lambda x: r_(math.log(.05)/math.log(max(min(x, .9999), 1e-6))*hh, 1); mk[f'{hh}小时一格'] = {'涨跌状态第二特征值': r_(a, 3), '涨跌记忆降到5%要几小时': T5(a), '波动状态第二特征值': r_(b, 3), '波动记忆降到5%要几小时': T5(b)}
out['②马尔可夫衰减'] = mk; save()
# ---- ④ 分配(先做,快)
def nonov(P, th, RL, RS, tau, sel):
    i_, j_ = np.nonzero((np.abs(P) > th) & sel); fc = [-1]*K; W = []
    for i, j in zip(i_, j_):
        if i >= fc[j]: d = 1. if P[i, j] > 0 else -1.; tt = tau[0 if d > 0 else 1][i, j]; e = i + 1 + tt; W.append((t[i] + 3600, t[i] + 3600*(1 + tt), j, (RL if d > 0 else RS)[i, j] - d*(F[min(e, N), j] - F[i + 1, j]) - 2*SIDE[j], d)); fc[j] = i + tt
    return np.array(W).reshape(-1, 5)
fix = (Y, -Y, (np.full(lc.shape, 4), np.full(lc.shape, 4))); T4 = np.concatenate([nonov(np.where(sel, p, 0), th, *fix[:2], fix[2], sel) for y0, a0, a1, sel, p, th in PP]); day0 = (dd_//86400).astype(int); bk = lambda R: np.bincount(np.clip(np.searchsorted(dd_, R[:, 1], 'right') - 1, 0, nd - 1), R[:, 3]/K, nd)
A = {'顺势+目标波动': pnl(BASE*kv[:, None]), '4小时信号': bk(T4), '币间费率': pnl(car*W0)}
try:
    J = json.load(open('/tmp/stocks.json' if SYN else 'data/stocks.json'))['日收益']; q = np.zeros(nd)
    for s_ in J: b_ = {int(x[0]): x[1] for x in J[s_]}; q += np.array([b_.get(int(x), 0.) for x in day0])/len(J)
    A['美股ETF反弹'] = q
except Exception as e: out['ETF错误'] = str(e)[:100]
nmA = list(A); D = np.stack([A[k] for k in nmA], 1); a0 = int(np.searchsorted(dd_, ts(2022))); vol = np.full(D.shape, np.nan)
for i in range(120, nd): vol[i] = np.maximum(D[i - 120:i].std(0)*365**.5, .02)
out['④四个策略'] = {'相关': np.round(np.corrcoef(D[a0:].T), 2).tolist(), '单独': {k: {'22-24': None, '25-26': None} for k in nmA}}
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; v = x.std()*365**.5 + 1e-12; return {'夏普': r_(x.mean()*365/v), '年化%': r_(x.mean()*36500, 1), '回撤÷波动': r_((np.maximum.accumulate(e) - e).max()/v)}
two = lambda z: {'22-24': per(z, ts(2022), P1), '25-26': per(z, P1, END)}
for k in nmA: out['④四个策略']['单独'][k] = two(A[k])
def alloc(kind, gam=1., seed=0, M=400):
    g = np.random.default_rng(seed); n = D.shape[1]; W = np.zeros(D.shape); w = np.zeros(n); S1 = np.zeros(n); S0 = np.zeros(n); wk = None
    for i in range(121, nd):
        if (dd_[i]//86400) % 7 == 0 or i == 121:
            if wk is not None: r = D[wk:i].sum(0)/(vol[wk]/52**.5); S1 = gam*S1 + r; S0 = gam*S0 + 1
            wk = i; iv = 1/vol[i]
            if kind == '等权': w = np.ones(n)/n*.1
            elif kind == '波动率平价': w = iv/n*.1
            else:
                mu = S1/(S0 + 4); sd = 1/np.sqrt(S0 + 4); q = g.normal(mu, sd, (M if kind == '按概率' else 1, n)); q = np.where(q.max(1, keepdims=True) > 0, q == q.max(1, keepdims=True), 0).mean(0); w = q*iv*.1
        W[i] = w
    return (W*D).sum(1) - np.abs(np.diff(np.vstack([np.zeros(n), W]), axis=0)).sum(1)*8e-4*.5
B0 = alloc('波动率平价'); L4 = {'等权': alloc('等权'), '波动率平价': B0}
for gm in (.9, .95, .98, 1.): L4[f'汤普森 每周按胜出概率分配 遗忘{gm}'] = alloc('按概率', gm)
def bdiff(x, y, B=2000, bl=20): x, y = x[a0:], y[a0:]; n = len(x); g = np.random.default_rng(2); i = ((g.integers(0, n, (B, n//bl + 1))[:, :, None] + np.arange(bl)) % n).reshape(B, -1)[:, :n]; sh = lambda q: q.mean(1)/q.std(1)*365**.5; q = sh(x[i]) - sh(y[i]); return [r_(v) for v in np.percentile(q, [5, 50, 95])]
R4 = {k: {**two(z), **({} if k == '波动率平价' else {'对平价夏普差[5%,中位,95%]': bdiff(z, B0)})} for k, z in L4.items()}
for gm in (.95, .98): q = [alloc('单选', gm, sd) for sd in range(40)]; sh = np.array([[per(z, ts(2022), P1)['夏普'], per(z, P1, END)['夏普']] for z in q]); R4[f'汤普森 每周只选一个 遗忘{gm}(40次)'] = {'22-24夏普 中位[最差,最好]': [r_(np.median(sh[:, 0])), r_(sh[:, 0].min()), r_(sh[:, 0].max())], '25-26': [r_(np.median(sh[:, 1])), r_(sh[:, 1].min()), r_(sh[:, 1].max())]}
TVs = A['顺势+目标波动']; R4['波动率平价']['对只做顺势+目标波动 夏普差[5%,中位,95%]'] = bdiff(B0, TVs); D_, vol_ = D, vol
for j, k in enumerate(nmA): q = [i for i in range(len(nmA)) if i != j]; D, vol = D_[:, q], vol_[:, q]; z = alloc('波动率平价'); R4[f'平价 去掉{k}'] = {**two(z), '对全部四个夏普差[5%,中位,95%]': bdiff(z, B0)}
D, vol = D_, vol_
out['④分配方法(每周调一次)'] = R4; save()
# ---- ③ 特征
OI = np.full((N, K), np.nan)
if not SYN:
    import datetime as dt; d0 = dt.date(2020, 9, 1); days = [d0 + dt.timedelta(i) for i in range((dt.datetime.fromtimestamp(END, dt.timezone.utc).date() - d0).days)]
    def one(a):
        j, d = a; b = get(f'https://data.binance.vision/data/futures/um/daily/metrics/{C[j]}USDT/{C[j]}USDT-metrics-{d}.zip'); R = {}
        if b:
            z = zipfile.ZipFile(io.BytesIO(b))
            for x in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                try: e = int(dt.datetime.strptime(x['create_time'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=dt.timezone.utc).timestamp()); i = (e - int(t[0]))//3600; R[i] = float(x['sum_open_interest'])      # 每小时取最后一次
                except Exception: pass
        return j, R
    with ThreadPoolExecutor(48) as p:
        for j, R in p.map(one, [(j, d) for j in range(K) for d in days]):
            for i, x in R.items():
                if 0 <= i < N and x > 0: OI[i, j] = x
else: OI = np.exp(np.cumsum(np.random.default_rng(4).normal(0, .01, (N, K)), 0))
out['持仓量覆盖%'] = {C[j]: r_(np.isfinite(OI[t >= ts(2022), j]).mean()*100, 0) for j in range(K)}; lo = np.log(OI); bt = lambda x: np.repeat(x[:, :1], K, 1); mv = np.log(roll(g_['L']['v'], 24)) if 'v' in g_['L'] else lc*0
E = [roll(fr, 24)*1.2e5, roll(fr, 168)*1.2e5] + [(lo - lag(lo, n))*10 for n in (4, 24, 168)] + [(lo - lag(lo, 24))*10*np.sign(lc - lag(lc, 24)), lo - mv - roll(lo - mv, 720)] + [bt(m1 - m168), bt(np.log(roll(pk, 4))/2 - m168), bt(m24 - m168), bt((lc - lag(lc, 1))/sg), m168 - bt(m168), m1 - bt(m1)]
XP = np.concatenate([X, np.clip(np.stack(E, 2), -8, 8).astype('f4')], 2)
def barrier(T, k):
    b = k*sg*math.sqrt(T); e = np.full(lc.shape, np.nan); e[:-1] = o[1:]; up, dn = np.full(lc.shape, 999), np.full(lc.shape, 999)
    for q in range(T, 0, -1): hi, lw = [np.vstack([x[q:], np.full((q, K), np.nan)]) for x in (h, l)]; up = np.where(np.log(hi/e) >= b, q, up); dn = np.where(np.log(lw/e) <= -b, q, dn)
    ex = np.full(lc.shape, np.nan); ex[:N - T - 1] = np.log(o[T + 1:]/o[1:N - T]); sl = 5e-4; RL = np.where((dn <= up) & (dn < 999), -b - sl, np.where(up < 999, b, ex)); RS = np.where((up <= dn) & (up < 999), -b - sl, np.where(dn < 999, b, -ex)); tau = np.minimum(np.minimum(up, dn), T); lab = np.where(up < dn, 1, np.where(dn < up, -1, 0)); bad = ~np.isfinite(ex); RL[bad] = np.nan; RS[bad] = np.nan; return RL, RS, (tau, tau), lab
import lightgbm as lgb, catboost as cb
from sklearn.ensemble import HistGradientBoostingRegressor as HR, HistGradientBoostingClassifier as HC
def model(nm, cls, Xt, yt):
    if nm == 'HGB': m = (HC if cls else HR)(max_iter=80, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=1500, l2_regularization=30, random_state=0).fit(Xt, yt)
    elif nm == 'LightGBM': m = (lgb.LGBMClassifier if cls else lgb.LGBMRegressor)(n_estimators=80, learning_rate=.04, num_leaves=12, min_child_samples=1500, reg_lambda=30, subsample=.7, subsample_freq=1, colsample_bytree=.7, random_state=0, verbose=-1, n_jobs=-1).fit(Xt, yt)
    else: m = (cb.CatBoostClassifier if cls else cb.CatBoostRegressor)(iterations=150, learning_rate=.05, depth=4, l2_leaf_reg=30, random_seed=0, verbose=False, thread_count=-1, allow_writing_files=False).fit(Xt, yt)
    if not cls: return lambda q: np.asarray(m.predict(q)).ravel()
    k = list(m.classes_); return lambda q: (lambda p: p[:, k.index(1)] - p[:, k.index(-1)])(m.predict_proba(q))
LB = {'固定4小时涨跌': (4, None), '三重屏障 4小时±1倍': (4, 1.), '三重屏障 24小时±1倍': (24, 1.), '三重屏障 24小时±2倍': (24, 2.)}; TR = {'现在的做法(线性+树,固定4小时)': T4}; BR = {}
for nm, (T, k) in LB.items():
    if k is None: RL, RS, tau, lab = Y, -Y, fix[2], None
    else: RL, RS, tau, lab = barrier(T, k); BR[nm] = {'止盈%': r_((lab[fine & np.isfinite(RL)] == 1).mean()*100, 1), '止损%': r_((lab[fine & np.isfinite(RL)] == -1).mean()*100, 1), '超时%': r_((lab[fine & np.isfinite(RL)] == 0).mean()*100, 1)}
    gd = fine & np.isfinite(RL) & np.isfinite(RS)
    if k is not None: BR[nm]['自检:不看方向时多空平均bp(应接近0略负)'] = r_(((RL + RS)/2)[gd].mean()*1e4)
    if k is not None: TR[f'现在的信号,改用屏障离场({nm[5:]})'] = np.concatenate([nonov(np.where(sel & gd, p, 0), th, RL, RS, tau, sel & gd) for y0, a0_, a1, sel, p, th in PP])
    for fs, XX in (('原特征', X), ('加费率/持仓量/溢出', XP)):
        for md in ('HGB', 'LightGBM', 'CatBoost'):
            W = []
            for y0 in YS:
                a, b = ts(y0), min(ts(y0 + 1), END); tr = gd & ((t < a - (T + 1)*3600) & (ii_ % 3 == 0))[:, None]; te = gd & ((t >= a) & (t < b))[:, None]; f = model(md, k is not None, XX[tr], Z[tr] if k is None else lab[tr]); th = np.quantile(np.abs(f(XX[tr])), .98); P = np.zeros(lc.shape); P[te] = f(XX[te]); W.append(nonov(P, th, RL, RS, tau, te))
            TR[f'{nm} | {md} | {fs}'] = np.concatenate(W); print(nm, md, fs, len(TR[f'{nm} | {md} | {fs}']), flush=True)
out['③屏障触发比例'] = BR; nw = int((END - ts(2022))//604800) + 1; wk = lambda R: np.bincount(np.clip(((R[:, 1] - ts(2022))//604800).astype(int), 0, nw - 1), R[:, 3]/K, nw); base = wk(T4); nmT = [k for k in TR if len(TR[k]) > 50 and k != '现在的做法(线性+树,固定4小时)']; S0 = base/base.std(); DD = np.stack([wk(TR[k])/wk(TR[k]).std() - S0 for k in nmT], 1); g = np.random.default_rng(5); bl = 4; nb = nw//bl + 1; se = DD.std(0)/math.sqrt(nw); tt = DD.mean(0)/se; mx = np.zeros(4000); on = np.zeros((4000, len(nmT)))
for r in range(4000): sgn = np.repeat(g.choice([-1., 1.], nb), bl)[:nw, None]; q = (DD*sgn).mean(0)/se; on[r] = q; mx[r] = q.max()
R3 = {}
for k, R in TR.items():
    a, b = R[R[:, 0] < P1], R[R[:, 0] >= P1]; f = lambda R, x, y: {q: v for q, v in desc(R, x, y, 1/K).items() if q in ('n', 'bp', 't', '胜率', '夏普', '回撤%')}; R3[k] = {'22-24': f(a, ts(2022), P1), '25-26': f(b, P1, END), '两段每笔都为正': bool(len(a) > 10 and len(b) > 10 and a[:, 3].mean() > 0 and b[:, 3].mean() > 0)}
    if k in nmT: z = nmT.index(k); R3[k]['比现在好的t'] = r_(tt[z]); R3[k]['校正后p'] = r_((mx >= tt[z]).mean(), 3)
out['③标签×模型×特征'] = R3; save(); print(json.dumps(out, ensure_ascii=False, default=float))
