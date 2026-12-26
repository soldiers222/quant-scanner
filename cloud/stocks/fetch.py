"""取 SPY、QQQ 最近5年日线(拆股调整,不含分红),写到 /tmp/stocks-daily.json。只读公开行情。"""
import json, time, numpy as np, yfinance as yf
D = {}
for s in ('SPY', 'QQQ'):
    for n in range(4):
        try:
            q = yf.Ticker(s).history(period='5y', interval='1d', auto_adjust=False); q = q[np.isfinite(q['Close'])]
            if len(q) > 600: D[s] = [[str(i.date()), *[round(float(r[k]), 4) for k in ('Open', 'High', 'Low', 'Close')]] for i, r in q.iterrows()]; break
        except Exception as e: print(s, str(e)[:120])
        time.sleep(10*(n + 1))
assert len(D) == 2, '日线没取全'; json.dump(D, open('/tmp/stocks-daily.json', 'w')); print({k: v[-1] for k, v in D.items()})
