"""伊朗相关冲突开打时:BTC 和其他币怎么走,顺势模拟(7/14/28天)开打前后拿的是什么仓。口径同 ten.py。只读,写 data/iran.json。"""
import os, sys, json; H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'ten.py')).read(); s = s[:s.index("# ---- LPPLS(BTC日线")]; exec(s)
EV = {'2024-04-13 伊朗首次直接打以色列': '2024-04-13 20:00', '2024-10-01 伊朗导弹打以色列': '2024-10-01 16:30', '2025-06-13 以色列空袭伊朗': '2025-06-13 00:00', '2025-06-22 美国炸伊朗核设施': '2025-06-21 23:50', '2026-02-28 美以开打': '2026-02-28 06:00', '2027-01-01 美以再次开打(特朗普宣布)': '2027-01-01 23:17'}; out = {}
ix = lambda q: int((dt.datetime.strptime(q, '%Y-%m-%d %H:%M').replace(tzinfo=U).timestamp() - D0*86400)//3600); N = len(lh); W = {'顺势': TR, '顺势+目标波动': TV}
for nm, q in EV.items():
    i = ix(q); e = {}; p0 = lh[min(i - 1, N - 1)]
    for lab, a, b in (('开打前24小时', -25, -1), ('开打前6小时', -7, -1), ('之后6小时', -1, 5), ('之后24小时', -1, 23), ('之后7天', -1, 167), ('之后30天', -1, 719)):
        if i + b < N: x = (np.exp(lh[i + b] - lh[i + a]) - 1)*100; e[lab] = {'BTC': r_(x[0], 1), 'ETH': r_(x[1], 1), '其余币中位': r_(np.nanmedian(x[2:]), 1)}
    w = lh[i - 1:min(i + 168, N), 0]; e['之后7天内BTC最低%'] = r_((np.exp(w.min() - w[0]) - 1)*100, 1); dd_ = i//24
    for k, M in W.items(): P = pnl(M); g = lambda j: r_(M[j].sum()*100, 1) if j < nd else None; e[k] = {'净仓位% 开打前一天/当天收盘后/3天后/7天后': [g(dd_ - 1), g(dd_), g(dd_ + 3), g(dd_ + 7)], '盈亏% 当天/3天/7天': [r_(P[dd_ - 1:dd_ + n - 1].sum()*100, 2) if dd_ + n - 1 <= nd - 1 else None for n in (1, 3, 7)]}
    e['等权持有 当天/3天/7天%'] = [r_(pnl(HOLD)[dd_ - 1:dd_ + n - 1].sum()*100, 1) if dd_ + n - 1 <= nd - 1 else None for n in (1, 3, 7)]; out[nm] = e
# 实时补:币安现货 1分钟,北京 1/1 22:00 起
T0_ = int(dt.datetime(2027, 1, 1, 12, tzinfo=U).timestamp()); R = {}
for c in C:
    a, K_ = T0_, []
    while a < time.time():
        x = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol={c}USDT&interval=1m&limit=1000&startTime={a*1000}'))
        if not x: break
        K_ += x; a = x[-1][0]//1000 + 60
        if len(x) < 1000: break
    R[c] = np.array([[k[0]/1000, float(k[1]), float(k[4]), float(k[7]), float(k[10])] for k in K_])
at = lambda c, t: R[c][min(np.searchsorted(R[c][:, 0], t), len(R[c]) - 1), 1]; u = lambda d, h, m=0: int(dt.datetime(2027, 1, d, h, m, tzinfo=U).timestamp()); SG = {'04:00~05:00(北京)': (u(1, 20), u(1, 21)), '05:00~06:00': (u(1, 21), u(1, 22)), '06:00~07:17': (u(1, 22), u(1, 23, 17)), '07:17~08:30': (u(1, 23, 17), u(2, 0, 30)), '08:30~现在': (u(2, 0, 30), int(R['BTC'][-1, 0])), '05:00~现在': (u(1, 21), int(R['BTC'][-1, 0]))}; q = {}
for k, (a, b) in SG.items(): x = R['BTC']; m = (x[:, 0] >= a) & (x[:, 0] < b); q[k] = {'涨跌%': {c: r_((at(c, b)/at(c, a) - 1)*100) for c in C}, 'BTC成交百万/分钟': r_(x[m, 3].mean()/1e6, 2), '主动买%': r_(x[m, 4].sum()/x[m, 3].sum()*100, 1)}
out['本次分段'] = q; x = R['BTC']; m = (x[:, 0] >= u(1, 20)) & (x[:, 0] < u(2, 1)); o = np.flatnonzero(m)[np.argsort(-x[m, 3])[:10]]; out['成交最大的分钟(北京)'] = [[dt.datetime.fromtimestamp(x[i, 0] + 28800, U).strftime('%H:%M'), x[i, 1], x[i, 2], r_(x[i, 3]/1e6, 1), r_(x[i, 4]/x[i, 3]*100, 0)] for i in sorted(o)]
J = json.load(open('data/monitor.json'))['sw']; out['8:00调仓后到现在(估算%)'] = {nm: r_(sum(p['s']*(at(c, int(R[c][-1, 0]))/at(c, u(2, 0, 5)) - 1) for c, p in J[k]['pos'].items())/11*100, 3) for k, nm in (('tr', '顺势'), ('trv', '顺势+目标波动'), ('trk', '影子账4'))}
json.dump(out, open('data/iran.json', 'w'), ensure_ascii=False, indent=1, default=float)
for k, v in out.items(): print('##', k); [print('  ', a, json.dumps(b, ensure_ascii=False, default=float)) for a, b in v.items()] if isinstance(v, dict) else print('  ', json.dumps(v, ensure_ascii=False, default=float))
