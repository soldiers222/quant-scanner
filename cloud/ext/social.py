"""评估一条社交媒体帖子:①公开钱包的真实记录(Hyperliquid 公开接口,只读);②按它的规则(每15分钟选波动最大的开20单、40倍、-25%止损)在约100个币上回放。写 data/social.json,不下单。"""
import io, csv, json, math, sys, time, zipfile, datetime as dt, urllib.request, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np
U = dt.timezone.utc; out = {'time': dt.datetime.now(U).isoformat()}; save = lambda: json.dump(out, open('data/social.json', 'w'), ensure_ascii=False, indent=1)
def get(u, n=3):
    for i in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 2*i)
        except Exception: time.sleep(2 + 2*i)
def hl(**q):
    for i in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://api.hyperliquid.xyz/info', data=json.dumps(q).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}), timeout=40).read())
        except Exception as e: err = str(e)[:120]; time.sleep(2 + 2*i)
    return {'错误': err}
W = os.environ.get('WALLET', '')
if W:
    w = {}
    try:
        p = hl(type='portfolio', user=W); w['分段'] = {k: {'盈亏': round(float(v['pnlHistory'][-1][1])), '起始净值': round(float(v['accountValueHistory'][0][1])), '最新净值': round(float(v['accountValueHistory'][-1][1])), '最低净值': round(min(float(x[1]) for x in v['accountValueHistory'])), '成交额': round(float(v['vlm']))} for k, v in p if v.get('pnlHistory') and v.get('accountValueHistory')} if isinstance(p, list) else p
        dx = hl(type='perpDexs'); names = [''] + [x['name'] for x in dx if x] if isinstance(dx, list) else ['']; pos = []; eq = 0; 
        for d in names:
            s = hl(type='clearinghouseState', user=W, **({'dex': d} if d else {}))
            if isinstance(s, dict) and s.get('assetPositions'): eq += float(s['marginSummary']['accountValue']); pos += [(d or '主', x['position']['coin'], float(x['position']['positionValue'])*(1 if float(x['position']['szi']) > 0 else -1), float(x['position']['unrealizedPnl']), x['position']['leverage']['value']) for x in s['assetPositions']]
        w['持仓数'] = len(pos); w['合约账户净值'] = round(eq); w['多头名义'] = round(sum(x[2] for x in pos if x[2] > 0)); w['空头名义'] = round(sum(x[2] for x in pos if x[2] < 0)); w['未实现盈亏'] = round(sum(x[3] for x in pos)); w['最大持仓'] = [[x[0], x[1], round(x[2])] for x in sorted(pos, key=lambda x: -abs(x[2]))[:8]]
        f = hl(type='userFees', user=W); w['费率'] = {k: f.get(k) for k in ('userCrossRate', 'userAddRate')} if isinstance(f, dict) else None; end = int(time.time()*1000); F = hl(type='userFills', user=W)
        if isinstance(F, list) and F: v = np.array([float(x['px'])*float(x['sz']) for x in F]); tm = [x['time'] for x in F]; w['最近成交'] = {'笔': len(F), '跨度分钟': round((max(tm) - min(tm))/60000, 1), '最近一笔': dt.datetime.fromtimestamp(max(tm)/1000, U).isoformat(), '挂单成交占比%': round(float(np.mean([not x['crossed'] for x in F])*100), 1), '中位每笔额': round(float(np.median(v)), 1), '市场数': len({x['coin'] for x in F}), '买占比%': round(float(np.mean([x['side'] == 'B' for x in F])*100), 1), '手续费合计': round(sum(float(x['fee']) for x in F), 2), '已实现盈亏': round(sum(float(x['closedPnl']) for x in F), 2), '同一笔订单拆成交平均': round(len(F)/len({x['oid'] for x in F}), 1)}
        else: w['最近成交'] = F if isinstance(F, dict) else '没有'
    except Exception as e: w['错误'] = repr(e)[:200]
    out['钱包'] = w; save(); print(json.dumps(w, ensure_ascii=False), flush=True)
# ---- 回放
J = json.loads(get('https://data-api.binance.vision/api/v3/ticker/24hr')); bad = ('USDC', 'FDUSD', 'TUSD', 'USDP', 'DAI', 'EUR', 'AEUR', 'USD1', 'USDE', 'XUSD', 'BFUSD', 'RLUSD', 'PAXG', 'XAUT', 'WBTC', 'WBETH', 'BNSOL', 'USDS', 'U'); L = [x['symbol'][:-4] for x in sorted((x for x in J if x['symbol'].endswith('USDT')), key=lambda x: -float(x['quoteVolume'])) if x['symbol'][:-4] not in bad][:100]
now = dt.datetime.now(U); MS = [(now.year - (now.month - k <= 0), (now.month - k - 1) % 12 + 1) for k in range(6, 0, -1)]; T0 = int(dt.datetime(*MS[0], 1, tzinfo=U).timestamp()); T1 = int(dt.datetime(now.year, now.month, 1, tzinfo=U).timestamp()); N = (T1 - T0)//300
def load(s, ms=MS, t0=T0, n=N):
    a = np.full((n, 4), np.nan)
    for y, m in ms:
        b = get(f'https://data.binance.vision/data/spot/monthly/klines/{s}USDT/5m/{s}USDT-5m-{y}-{m:02d}.zip')
        if not b: continue
        z = zipfile.ZipFile(io.BytesIO(b)); r = np.array([x[:5] for x in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if x and x[0].isdigit()], float); k = np.where(r[:, 0] < 1e14, r[:, 0]//1000, r[:, 0]//10**6).astype(np.int64); i = (k - t0)//300; g = (i >= 0) & (i < n); a[i[g]] = r[g, 1:5]
    return a
with ThreadPoolExecutor(12) as p: A = np.stack(list(p.map(load, L)), 1)
out['回放范围'] = {'币数': len(L), '起': str(dt.datetime.fromtimestamp(T0, U).date()), '止': str(dt.datetime.fromtimestamp(T1, U).date())}; O, H, Lw, C = [A[:, :, q] for q in range(4)]; i0 = np.arange(3, N - 3, 3); mv = C[i0 - 1]/O[i0 - 3] - 1; ent = O[i0]; ex = C[i0 + 2]; hi = np.nanmax(H[i0[:, None] + np.arange(3)], 1); lo = np.nanmin(Lw[i0[:, None] + np.arange(3)], 1); ok = np.isfinite(mv + ent + ex + hi + lo); sc = np.where(ok, np.abs(mv), -1); od = np.argsort(-sc, 1)[:, :20]; rw = np.arange(len(i0))[:, None]; good = ok[rw, od].all(1); m_, e_, x_, h_, l_ = [q[rw, od][good] for q in (mv, ent, ex, hi, lo)]; g_ = np.random.default_rng(1)
def play(d, lev, cost=.0009, cap=.25):
    raw = (x_/e_ - 1)*d; adv = np.where(d > 0, l_/e_ - 1, 1 - h_/e_); st = adv <= -cap/lev; px = np.where(st, -cap/lev, raw); r = np.maximum(lev*(px - cost), -1); R = r.mean(1); eq = np.cumsum(np.log(np.maximum(1 + R, 1e-6))); w48 = np.array([math.exp(eq[i + 48] - eq[i]) for i in range(0, len(R) - 49, 48)]); dead = np.argmax(eq < math.log(.1)) if (eq < math.log(.1)).any() else None
    return {'胜率%': round(float((r > 0).mean()*100), 1), '每笔毛%': round(float(px.mean()*100), 4), '每笔净%': round(float((px - cost).mean()*100), 4), '触发止损%': round(float(st.mean()*100), 1), '每轮账户平均%': round(float(R.mean()*100), 2), '48轮后100变成(中位)': round(float(np.median(w48)*100), 2), '48轮最好': round(float(w48.max()*100), 1), '48轮赚钱的比例%': round(float((w48 > 1).mean()*100), 1), '亏掉90%用了几轮': None if dead is None else int(dead)}
D = {'顺着刚才的涨跌': np.sign(m_), '反着刚才的涨跌': -np.sign(m_), '随便选方向': g_.choice([-1., 1.], m_.shape)}; out['按帖子规则回放'] = {f'{k} {v}倍': play(np.where(d == 0, 1, d), v) for k, d in D.items() for v in (40, 5)}
ab = np.abs(x_/e_ - 1); best = {}
for a_ in (.55, .6, .7, .8, .9, 1.): hit = g_.random(m_.shape) < a_; d = np.where(hit, 1, -1)*np.where(x_ >= e_, 1, -1); best[f'方向猜对{int(a_*100)}%'] = {k: v for k, v in play(d, 40).items() if k in ('胜率%', '每轮账户平均%', '48轮后100变成(中位)')}
out['需要多准才行(40倍)'] = {'选中的币15分钟平均涨跌%': round(float(ab.mean()*100), 3), **best}; save()
# ---- BTC 15分钟涨跌3.2%以上有多少次;帖子那根在不在
ms = [(y, m) for y in range(2021, now.year + 1) for m in range(1, 13) if (y, m) < (now.year, now.month)]; t0 = int(dt.datetime(2021, 1, 1, tzinfo=U).timestamp()); B = load('BTC', ms, t0, (T1 - t0)//300)
try:
    e = T1*1000; ex_ = []
    while True:
        q = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=1000&startTime={e}')); ex_ += [[float(z) for z in x[1:5]] for x in q]
        if len(q) < 1000: break
        e = q[-1][0] + 300000
    B = np.vstack([B, np.array(ex_)])
except Exception as e: out['12月'] = str(e)
j = np.arange(0, len(B) - 2, 3); r = B[j + 2, 3]/B[j, 0] - 1; big = np.flatnonzero(np.abs(r) >= .03); out['BTC 15分钟涨跌≥3%'] = {'2021年以来次数': int(len(big)), '占比%': round(float(len(big)/np.isfinite(r).sum()*100), 4), '今年': [[dt.datetime.fromtimestamp(t0 + int(j[i])*300 + 28800, U).strftime('%m-%d %H:%M'), round(float(r[i]*100), 2), B[j[i], 0], B[j[i] + 2, 3]] for i in big if t0 + int(j[i])*300 >= dt.datetime(2026, 1, 1, tzinfo=U).timestamp()][:12]}; z = np.flatnonzero((np.abs(B[j, 0]/43392 - 1) < .003) & (np.abs(B[j + 2, 3]/44800 - 1) < .003)); out['开43392收44800的15分钟'] = [dt.datetime.fromtimestamp(t0 + int(j[i])*300 + 28800, U).isoformat() for i in z]
save(); print(json.dumps({k: v for k, v in out.items() if k != '钱包'}, ensure_ascii=False))
