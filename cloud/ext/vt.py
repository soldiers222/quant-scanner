"""把外部仓库里的方法放到现有策略上实测:arch(波动预测、多重检验)、Riskfolio(分配)、freqtrade(保护规则、前视检查)、alphalens(IC衰减)、optuna(调参)、yfinance(美股数据)。
逐年样本外。只写 data/ext-vt.json,不改模型,不下单。"""
import os, sys, json, math, datetime as dt, warnings
import numpy as np
warnings.filterwarnings('ignore'); H_ = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H_, '..', 'swing', 'swing.py')).read(); U = dt.timezone.utc
def rep(a, b):
    global src
    assert src.count(a) == 1, a[:60]; src = src.replace(a, b)
rep("            for lab, q in (('全部'", "            if k == '平均': PP.append((y, a0, a1, sel, P.copy(), th[k]))\n            for lab, q in (('全部'")
rep("    g, th, M = fit(int(t[-1]) + 10**9)", "    globals()['L'] = dict(locals()); return\n    g, th, M = fit(int(t[-1]) + 10**9)")
S = {'__name__': 'swing', 'PP': []}; exec(compile(src, 'swing', 'exec'), S); av = sys.argv; SYN = S['SYN']; S['live'](); L = S['L']; globals().update({k: L[k] for k in ('X', 'ok', 'Z', 'Y', 'G', 't', 'N', 'o', 'h', 'l', 'c', 'lc', 'r1', 'tr3', 'fine', 'size', 'di', 'yy', 'dd_', 'F', 'R', 'sg')}); C, SIDE, ts = S['C'], S['SIDE'], S['ts']; K = len(C); H = 4
out = {'time': dt.datetime.now(U).isoformat()}; ST = (ts(2021), ts(2025), int(t[-1])); YS = [p[0] for p in S['PP']]
def save(): json.dump(out, open('/tmp/ext-vt.json' if SYN else 'data/ext-vt.json', 'w'), ensure_ascii=False, indent=1, default=str)
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)}
two = lambda z: {'21-24': per(z, ST[0], ST[1]), '25-26': per(z, ST[1], 9e9)}
fd = F[di + 25] - F[di + 1]
def pnl(s): s = np.nan_to_num(s); return (s*(yy - fd)).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), s]), axis=0))*SIDE).sum(1)
T3 = np.where(fine, tr3, 0)[di]; BASE = T3*np.nan_to_num(size[di])/K; Zb = pnl(BASE); out['基准顺势'] = two(Zb)

yr = lambda z: {y: round(float(z[(dd_ >= ts(y)) & (dd_ < ts(y+1))].sum()*100), 1) for y in range(2021, 2027)}; nd = len(di); gross = np.abs(BASE).sum(1); m = dd_ >= ts(2021)
def mult(win, tg, lo, hi): pv = np.array([np.std(Zb[max(0, i-win):i])*365**.5 if i > win else tg for i in range(nd)]); return np.clip(tg/np.maximum(pv, .02), lo, hi)
def show(k): z = pnl(BASE*k[:, None]); g = (gross*k)[m]; return {**two(z), '逐年%': yr(z), '平均倍数': round(float(k[m].mean()), 2), '总敞口占本金% 平均/最大': [round(float(g.mean()*100)), round(float(g.max()*100))]}, z
out['现在'] = {**two(Zb), '逐年%': yr(Zb), '总敞口占本金% 平均/最大': [round(float(gross[m].mean()*100)), round(float(gross[m].max()*100))]}; A = {}
for win in (20, 40, 60, 90, 120):
    for tg in (.10, .15, .20):
        for hi in (1., 2.): n = f'{win}天 目标{int(tg*100)}% 上限{hi:g}倍'; out[n], A[n] = show(mult(win, tg, .25, hi))
# 随机对照:把倍数序列整体平移,看"时机"是不是真有用
k0 = mult(60, .15, .25, 2); ii = np.flatnonzero(m); sh = lambda z: float(z[m].mean()/z[m].std()*365**.5); R_ = []
for s_ in range(60, len(ii) - 60, 7): q = k0.copy(); q[ii] = np.roll(k0[ii], s_); R_.append(sh(pnl(BASE*q[:, None])))
out['随机平移'] = {'真实夏普': round(sh(A['60天 目标15% 上限2倍']), 2), '不调整': round(sh(Zb), 2), '随机中位': round(float(np.median(R_)), 2), '随机超过真实比例': round(float((np.array(R_) >= sh(A['60天 目标15% 上限2倍'])).mean()), 3)}
from arch.bootstrap import SPA
sc_ = lambda z: z[m]/z[m].std()*Zb[m].std()
for n in ('60天 目标15% 上限2倍', '60天 目标15% 上限1倍'): p_ = SPA(-Zb[m], -sc_(A[n])[:, None], block_size=20, reps=3000, seed=1); p_.compute(); out['p值 ' + n] = round(float(p_.pvalues['consistent']), 3)
P_ = SPA(-Zb[m], -np.stack([sc_(z) for z in A.values()], 1), block_size=20, reps=3000, seed=1); P_.compute(); out['p值 全部30种一起'] = round(float(P_.pvalues['consistent']), 3)
out['现在的倍数'] = {n: round(float(mult(w, .15, .25, h_)[-1]), 2) for n, w, h_ in (('60天上限2', 60, 2.), ('60天上限1', 60, 1.))}; out['最近60天年化波动%'] = round(float(np.std(Zb[-60:])*365**.5*100), 1); save(); print('完成')
