"""汇总 Kronos 滚动预测。分两段:截止后(2024-07~2025-07,论文自己的测试期)、发布后(2025-08 起,最干净)。写 data/kronos.json"""
import sys, glob, json, os, datetime as dt, numpy as np
from scipy.stats import rankdata
U = dt.timezone.utc; ts = lambda y, m: int(dt.datetime(y, m, 1, tzinfo=U).timestamp()); PER = {'截止后到发布前': (ts(2024, 7), ts(2025, 8)), '发布后': (ts(2025, 8), ts(2030, 1))}; r_ = lambda x, n=3: round(float(x), n); COST = 11; out = {'time': dt.datetime.now(U).isoformat(), '成本bp': COST}
D = {}
for f in glob.glob(sys.argv[1] + '/**/out-*.npy', recursive=True): _, c, s = os.path.basename(f)[:-4].split('-'); D.setdefault(s, {})[c] = np.load(f, allow_pickle=False)
def boot(x, w, B=2000): u, i = np.unique(w, return_inverse=True); s, n = np.bincount(i, x), np.bincount(i); g = np.random.default_rng(0).integers(0, len(u), (B, len(u))); return [r_(q, 2) for q in np.percentile(s[g].sum(1)/n[g].sum(1), [2.5, 97.5])]
def two(x, y): X = np.c_[np.ones(len(x)), x]; return np.linalg.lstsq(X, y, rcond=None)[0]
for sz, G in sorted(D.items()):
    R = out[sz] = {'币': sorted(G)}; Z = np.vstack([np.c_[np.full(len(v), j), v] for j, (c, v) in enumerate(sorted(G.items()))]); t = Z[:, 1]
    for q, h in enumerate((1, 4, 24)):
        k = 2 + 6*q; mu, sd, pu, rg, y, yr = [Z[:, k + i] for i in range(6)]; o = R[f'{h}小时'] = {}; naive = 20
        for nm, (a, b) in PER.items():
            m = (t >= a) & (t < b); w = t[m]//604800; M, Y = mu[m], y[m]; ic = []
            for tt in np.unique(t[m]) if len(G) > 5 else ():
                g = m & (t == tt)
                if g.sum() >= 8: ic.append((tt, np.corrcoef(rankdata(mu[g]), rankdata(y[g]))[0, 1]))
            e = {'次数': int(m.sum()), '方向对%': r_((np.sign(M) == np.sign(Y)).mean()*100, 1), '方向对95%区间': boot((np.sign(M) == np.sign(Y))*100., w), '预测与实际相关': r_(np.corrcoef(M, Y)[0, 1]), '误差÷假设价格不变的误差': r_(np.abs(M - Y).mean()/np.abs(Y).mean()), '预测与过去4小时涨跌相关': r_(np.corrcoef(M, Z[m, 20])[0, 1]), '预测与过去24小时涨跌相关': r_(np.corrcoef(M, Z[m, 22])[0, 1]), '平均预测涨跌bp': r_(M.mean()*1e4, 1)}
            if ic: ic = np.array(ic); e['各币排序相关(RankIC)'] = r_(ic[:, 1].mean()); e['RankIC95%区间'] = [r_(v) for v in (lambda u, i: np.percentile([np.mean([np.mean(z) for z in [ic[i == j, 1] for j in gg]]) for gg in np.random.default_rng(0).integers(0, len(u), (500, len(u)))], [2.5, 97.5]))(*np.unique(ic[:, 0]//604800, return_inverse=True))]
            s = np.abs(M)/(sd[m] + 1e-9)
            for lab, z in (('每次都做', 0), ('最强10%', .9), ('最强2%', .98)): p = s >= np.quantile(s, z); g = (np.sign(M)*Y)[p]*1e4; e[lab] = {'笔': int(p.sum()), '毛bp': r_(g.mean(), 1), '净bp': r_(g.mean() - COST, 1), '毛bp95%区间': boot(g, w[p])}
            o[nm] = e
        # 波动:预测振幅对实际振幅,和"过去24小时、168小时平均振幅"比;系数只用前一段拟合,后一段检验
        a, b = PER['截止后到发布前']; tr, te = (t >= a) & (t < b), t >= b; L = lambda v: np.log(np.maximum(v, 1e-5)); b1, b2, K = L(Z[:, 23]), L(Z[:, 25]), L(rg); T = L(yr); f = {}
        for lab, X in (('只用过去振幅', np.c_[b1, b2]), ('只用Kronos', K[:, None]), ('两者一起', np.c_[b1, b2, K])): w = two(X[tr], T[tr]); p = np.c_[np.ones(te.sum()), X[te]]@w; f[lab] = r_(1 - ((T[te] - p)**2).sum()/((T[te] - T[tr].mean())**2).sum())
        o['振幅预测解释力(发布后)'] = f
json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else 'data/kronos.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
