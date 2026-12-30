"""四策略波动率平价:美股ETF改用模拟账真正在跑的规则(Z20<-2,A=只在200日均线上方,B=不过滤)重算,并导出最近150天各策略日收益,供组合模拟账算起始波动。
写 data/comboseed.json,不下单。"""
import os, sys, json
H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'plan3.py')).read(); a, b, c = s.index("# ---- ① 波动率溢出"), s.index("# ---- ④ 分配(先做,快)"), s.index("# ---- ③ 特征"); body = s[:a] + s[b:c]; J0 = "J = json.load(open('/tmp/stocks.json' if SYN else 'data/stocks.json'))['日收益']"; assert body.count(J0) == 1; body = body.replace(J0, "J = JJ"); av = sys.argv; SYN = '--synthetic' in av
z = open(os.path.join(H_, 'stocks.py')).read(); q = {'__name__': 'x', '__file__': __file__}; exec(z[:z.index("# ---- 一、合约本身")] + "FUND = {}\n" + z[z.index("# ---- 二、日线"):z.index("MR = {}; POS = {}")] + z[z.index("def port(s, w)"):].split('\n')[0], q); out = {}; KEY = {'A': 'Z20<-2 且在200均线上 → 破前高离场', 'B': 'Z20<-2 不加均线过滤'}
for nm, k in KEY.items():
    JJ = {}
    for s_ in ('SPY', 'QQQ'): t, p = q['run'](s_, *q['sig'](s_)[k]); JJ[s_] = [[int(x), float(y)] for x, y in zip(q['D'][s_][0][1:], q['port'](s_, p)[:-1]) if x >= q['day'](2021)]
    g = {'__name__': 'x', '__file__': os.path.join(H_, 'plan3.py'), 'JJ': JJ}; exec(body.replace("FN = '/tmp/plan3.json' if SYN else 'data/plan3.json'", "FN = '/tmp/plan3x.json'"), g); o = g['out']; assert 'ETF错误' not in o, o.get('ETF错误'); out[nm] = {'相关': o['④四个策略']['相关'], 'ETF单独': o['④四个策略']['单独']['美股ETF反弹'], '分配': {x: y for x, y in o['④分配方法(每周调一次)'].items() if '单选' not in x and '只选' not in x}}
    if nm == 'B': D, dy = g['D'], g['day0']; out['顺序'] = g['nmA']; out['日收益'] = [[int(dy[i])] + [round(float(x), 6) for x in D[i]] for i in range(len(dy) - 150, len(dy))]; out['年化波动%'] = [round(float(D[-120:, j].std()*365**.5*100), 2) for j in range(4)]
json.dump(out, open('/tmp/comboseed.json' if SYN else 'data/comboseed.json', 'w'), ensure_ascii=False, separators=(',', ':')); print(json.dumps({k: v for k, v in out.items() if k != '日收益'}, ensure_ascii=False)); print(out['日收益'][-3:])
