"""币间费率:用 Coinbase/Deribit 合约自己的资金费率重测(信号和持仓成本都用它),和币安费率的结果对比。写 data/carry.json,不下单。"""
import sys, os, json, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'guide.py')).read(); s = s[:s.index("# ---- 加密顺势+目标波动")]; h = {'__name__': 'x', '__file__': os.path.join(H_, 'guide.py')}; exec(s, h)
np, ts, C, K, N, t, di, nd, dd_, F, W0, BASE, kv, SIDE, yy, rank, xs, roll, SYN, sc = [h[k] for k in ('np', 'ts', 'C', 'K', 'N', 't', 'di', 'nd', 'dd_', 'F', 'W0', 'BASE', 'kv', 'SIDE', 'yy', 'rank', 'xs', 'roll', 'SYN', 'sc_')]; out = {}
V = np.full((N, K), np.nan)
if SYN: V = h['fr']/8 + np.random.default_rng(1).normal(0, 1e-6, (N, K))
else:
    def pull(j):
        e = int(t[-1] + 3600)*1000; miss = 0
        while e > ts(2021)*1000 and miss < 2:
            a = e - 30*86400000; r = None
            for n in range(5):
                try: r = json.loads(urllib.request.urlopen(urllib.request.Request('https://www.deribit.com/api/v2/public/get_funding_rate_history?' + urllib.parse.urlencode({'instrument_name': f'{C[j]}_USDC-PERPETUAL', 'start_timestamp': a, 'end_timestamp': e}), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read())['result']; break
                except Exception: time.sleep(1.5*(n + 1))
            if r is None: out.setdefault('失败', []).append([C[j], a]); r = []
            miss = 0 if r else miss + 1
            for x in r:
                i = (round(x['timestamp']/1000) - int(t[0]))//3600 - 1          # 结算在整点:记到刚走完的那根小时线
                if 0 <= i < N: V[i, j] = x['interest_1h']
            e = a; time.sleep(.1)
    with ThreadPoolExecutor(4) as p: list(p.map(pull, range(K)))
ok7 = roll(np.isfinite(V)*1., 168)[di] > .9; f7v = np.where(ok7, roll(np.nan_to_num(V), 168)[di], np.nan); f7b = roll(h['fr'], 168)[di]
out['合约费率从何时有'] = {C[j]: str(np.datetime64(int(t[np.flatnonzero(np.isfinite(V[:, j]))[0]]), 's'))[:10] if np.isfinite(V[:, j]).any() else None for j in range(K)}
Fv = np.cumsum(np.vstack([np.zeros((1, K)), np.nan_to_num(V)]), 0); fdv = Fv[di + 25] - Fv[di + 1]; fdb = F[di + 25] - F[di + 1]
def pnl(w, fd): w = np.nan_to_num(w); return (w*(yy - fd)).sum(1) - (np.abs(np.diff(np.vstack([np.zeros(K), w]), axis=0))*SIDE).sum(1)
full = ok7.sum(1) >= 9; a0 = int(dd_[np.flatnonzero(full)[0]]); end = ts(2026, 12); out['合约费率可比区间'] = [str(np.datetime64(a0, 's'))[:10], '2026-11-30']
def per(z, a, b): x = z[(dd_ >= a) & (dd_ < b)]; e = np.r_[0, np.cumsum(x)]; return {'夏普': round(float(x.mean()/(x.std() + 1e-12)*365**.5), 2), '年化%': round(float(x.mean()*36500), 1), '回撤%': round(float((np.maximum.accumulate(e) - e).max()*100), 1)} if len(x) > 60 else None
def rows(z): q = {'前半段': per(z, a0, ts(2025)) if a0 < ts(2025) else None, '25-26': per(z, max(a0, ts(2025)), end)}; q['逐年%'] = {y: round(float(z[(dd_ >= max(a0, ts(y))) & (dd_ < min(end, ts(y + 1)))].sum()*100), 1) for y in range(2021, 2027) if ts(y + 1) > a0}; return q
cv, cb = xs(-np.nan_to_num(rank(f7v))), xs(-rank(f7b)); tr = BASE*kv[:, None]; g = (dd_ >= a0) & (dd_ < end)
out['两家信号重合'] = {'方向相同%': round(float((np.sign(cv[g]) == np.sign(cb[g])).mean()*100)), '方向相反%': round(float((cv[g]*cb[g] < 0).mean()*100))}
S = {'币安费率做信号+币安成本': pnl(cb*W0, fdb), '合约费率做信号+合约成本': pnl(cv*W0, fdv), '币安费率做信号+合约成本': pnl(cb*W0, fdv), '顺势+目标波动(合约成本)': pnl(tr, fdv), '顺势+目标波动+币间费率(合约,合并下单)': pnl(tr + cv*W0, fdv)}
out['结果'] = {k: rows(z) for k, z in S.items()}; c_ = S['合约费率做信号+合约成本']; out['收益来源 年化%'] = {'价差': round(float((np.nan_to_num(cv*W0)*yy).sum(1)[g].mean()*36500), 1), '收到的资金费': round(float(-(np.nan_to_num(cv*W0)*fdv).sum(1)[g].mean()*36500), 1), '手续费滑点': round(float(((np.nan_to_num(cv*W0)*(yy - fdv)).sum(1) - c_)[g].mean()*-36500), 1)}
# 自身是否显著为正,以及叠加后夏普提升:20天块自助法
rng = np.random.default_rng(3); x, y = c_[g], S['顺势+目标波动(合约成本)'][g]; z = S['顺势+目标波动+币间费率(合约,合并下单)'][g]; n = len(x); sh = lambda q: q.mean()/q.std()*365**.5; bs = []
for _ in range(3000): st = rng.integers(0, n - 20, n//20 + 1); ix = (st[:, None] + np.arange(20)).ravel()[:n]; bs.append((sh(x[ix]), sh(z[ix]) - sh(y[ix])))
bs = np.array(bs); out['自助法'] = {'单独夏普 90%区间': [round(float(np.quantile(bs[:, 0], q)), 2) for q in (.05, .95)], '单独≤0的概率': round(float((bs[:, 0] <= 0).mean()), 3), '叠加后夏普提升 90%区间': [round(float(np.quantile(bs[:, 1], q)), 2) for q in (.05, .95)], '没有提升的概率': round(float((bs[:, 1] <= 0).mean()), 3)}
VAR = {}
for w_ in (72, 168, 336, 720): f_ = np.where(roll(np.isfinite(V)*1., w_)[di] > .9, roll(np.nan_to_num(V), w_)[di], np.nan); VAR[f'{w_//24}天平均'] = rows(pnl(xs(-np.nan_to_num(rank(f_)))*W0, fdv))
sm = np.zeros_like(W0); q0 = np.nan_to_num(cv*W0)
for i in range(1, nd): sm[i] = sm[i-1]*.7 + q0[i]*.3
VAR['7天平均,每天只换三成'] = rows(pnl(sm, fdv)); out['参数变化(合约费率)'] = VAR; ex = np.abs(np.nan_to_num(tr + cv*W0)).sum(1); out['总敞口倍数'] = {'平均': round(float(ex[g].mean()), 2), '最大': round(float(ex[g].max()), 2)}
out['最近信号'] = {str(np.datetime64(int(dd_[i]), 's'))[:10]: {C[j]: [int(cv[i, j]), round(float(f7v[i, j]*8760*100), 1)] for j in range(K)} for i in (nd - 1, nd - 2, nd - 8)}
json.dump(out, open('/tmp/carry.json' if SYN else 'data/carry.json', 'w'), ensure_ascii=False, indent=1, default=float); print(json.dumps(out, ensure_ascii=False, default=float)[:3000])
