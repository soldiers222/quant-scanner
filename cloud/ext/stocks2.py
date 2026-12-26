"""敏感性:美股超卖反弹在不同资金费率下的结果;币间费率和顺势合在一起。写 data/stocks2.json,不下单。"""
import sys, os, json
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'stocks.py')).read(); a, b = s.index("# ---- 一、合约本身"), s.index("# ---- 二、日线"); c = s.index("MR = {}; POS = {}"); g = {'__name__': 'x', '__file__': __file__}
exec(s[:a] + "FUND = {}\n" + s[b:c], g); R = {}; F0 = [0.]; g['fund'] = lambda s_: F0[0]
for f in (0., .05, .1, .2):
    F0[0] = f
    for s_ in ('SPY', 'QQQ'):
        E = g['sig'](s_)
        for k in ('Z20<-2 且在200均线上 → 破前高离场', 'Z20<-2 不加均线过滤', 'RSI2<10 且在200均线上 → 站上5日线离场', 'RSI2<10 不加均线过滤'): t, p = g['run'](s_, *E[k]); q = g['rep'](t, p, s_); R.setdefault(k, {}).setdefault(s_, {})[f'资金费率{int(f*100)}%'] = {x: [y.get('笔'), y.get('胜率%'), y.get('每笔%'), y.get('盈亏比PF'), y.get('年化%'), y.get('最差%')] for x, y in q.items()}
        if f == .1:
            t, p = g['run'](s_, *E['Z20<-2 不加均线过滤']); R.setdefault('不加过滤 最差5笔(进场日,每笔%)', {})[s_] = [[str(g['dt'].date(1970, 1, 1) + g['dt'].timedelta(int(x[0]))), round(float(x[1]*100), 1)] for x in sorted(t.tolist(), key=lambda x: x[1])[:5]]
R['列'] = ['笔', '胜率%', '每笔%', 'PF', '年化%', '最差%']
s = open(os.path.join(H_, 'guide.py')).read(); s = s[:s.index("# ---- 加密顺势+目标波动")]; h = {'__name__': 'x', '__file__': os.path.join(H_, 'guide.py')}; exec(s, h); np = h['np']; Zb, Zs, two, m = h['Zb'], h['Zs'], h['two'], h['m']; tv = h['pnl'](h['BASE']*h['kv'][:, None]); ca = Zs['币间费率(低减高)']; sc = lambda z: z/z[m].std()*tv[m].std()
R['币间费率组合'] = {'顺势+目标波动': two(tv), '币间费率单独(不放大)': two(ca), '顺势+目标波动 加 币间费率1倍': two(tv + ca), '加 币间费率2倍': two(tv + 2*ca), '各按同等波动各半': two((tv + sc(ca))/2)}
T0, p1, pA = h['maxt']([tv + ca, tv + 2*ca, (tv + sc(ca))/2, tv]); R['对原顺势的检验'] = {k: [round(float(a), 2), round(float(b), 3)] for k, a, b in zip(('加1倍', '加2倍', '各半', '只目标波动'), T0, pA)}
json.dump(R, open('/tmp/stocks2.json' if '--synthetic' in sys.argv else 'data/stocks2.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False)[:300])
