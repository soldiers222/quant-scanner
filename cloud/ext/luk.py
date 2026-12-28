"""评估 9/21/50 日均线打法(回踩9日线、9日线拐头、跌破50日线后反弹做空),EMA 和 SMA 对照,美股+加密日线。
进场=信号次日开盘;止损两种(信号日高低点 / 固定1.5%);离场=收盘回到9日线另一侧后次日开盘。写 data/luk.json,不下单。"""
import sys, json, time, datetime as dt, urllib.request, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np
warnings.filterwarnings('ignore'); U = dt.timezone.utc; SYN = '--synthetic' in sys.argv; out = {'time': dt.datetime.now(U).isoformat()}; day = lambda s: (dt.date.fromisoformat(s) - dt.date(1970, 1, 1)).days; ds = lambda d: str(dt.date(1970, 1, 1) + dt.timedelta(int(d)))
US = '''AAPL MSFT AMZN GOOGL META NVDA TSLA AVGO AMD INTC MU QCOM TXN AMAT LRCX KLAC MRVL ARM TSM ASML ON NXPI ADI MCHP SWKS QRVO WDC STX DELL HPQ HPE SMCI ANET CSCO IBM ORCL CRM ADBE NOW INTU SNOW DDOG NET CRWD ZS OKTA PANW FTNT MDB TEAM TWLO DOCU ZM SHOP ROKU SNAP PINS SPOT NFLX DIS PYPL COIN HOOD AFRM UPST SOFI SE MELI BABA JD PDD BIDU NIO XPEV LI RIVN LCID F GM UBER LYFT ABNB DASH BKNG EXPE CCL RCL UAL DAL AAL BA CAT DE GE HON LMT RTX NOC XOM CVX COP SLB HAL OXY DVN FCX NEM GOLD CLF X NUE AA JPM BAC GS MS WFC C SCHW V MA AXP UNH JNJ PFE MRK LLY ABBV BMY MRNA BNTX NVAX REGN VRTX GILD BIIB ISRG TDOC PTON CHWY ETSY W WMT TGT COST HD LOW NKE LULU SBUX MCD CMG KO PEP PG PLTR RBLX U PATH AI IONQ PLUG ENPH SEDG FSLR RUN SPCE GME AMC BYND FVRR'''.split()
ETF = 'SPY QQQ IWM SMH SOXX XLE XLF XBI GDX GLD SLV ARKK KWEB EEM TLT'.split(); LK = {'DELL': ('2026-03-10', '2026-04-27'), 'MRVL': ('2026-03-31', '2026-04-27'), 'ARM': ('2026-04-13', '2026-04-24'), 'SOXX': ('2026-07-09', '2026-07-17'), 'SOXL': ('2026-07-09', '2026-07-17'), 'GDX': ('2026-11-10', None), 'DUST': ('2026-11-10', None)}
NS = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 24
def syn(n, k, seed):
    g = np.random.default_rng(seed); D = {}
    for i in range(k):
        s = .02*np.exp(np.cumsum(g.normal(0, .03, n))*.3 - 0); s = np.clip(s, .008, .08); r = np.cumsum(g.standard_normal((n, NS))*s[:, None]/NS**.5 - s[:, None]**2/2/NS, 1); p0 = np.r_[0, np.cumsum(r[:, -1])[:-1]]; p = np.exp(p0[:, None] + np.c_[np.zeros(n), r])*50; D[f's{i}'] = np.c_[np.arange(n) + day('2012-01-01'), p[:, 0], p.max(1), p.min(1), p[:, -1]]
    return D
def us(L):
    import yfinance as yf; D = {}
    for i in range(0, len(L), 40):
        for n in range(3):
            try:
                q = yf.download(L[i:i + 40], start='2011-06-01', interval='1d', auto_adjust=True, progress=False, group_by='ticker', threads=True)
                for s in L[i:i + 40]:
                    try: z = q[s].dropna(subset=['Close']); a = np.c_[[(x.date() - dt.date(1970, 1, 1)).days for x in z.index], z[['Open', 'High', 'Low', 'Close']].values]; 
                    except Exception: continue
                    if len(a) > 120: D[s] = a.astype(float)
                break
            except Exception as e: print(str(e)[:100]); time.sleep(10)
        time.sleep(2)
    return D
def get(u):
    for i in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=40).read())
        except Exception: time.sleep(2 + 2*i)
    return []
def cr():
    bad = 'USDC FDUSD TUSD USDP DAI EUR AEUR USD1 USDE XUSD BFUSD RLUSD PAXG XAUT WBTC WBETH BNSOL USDS U'.split(); J = get('https://data-api.binance.vision/api/v3/ticker/24hr'); L = [x['symbol'][:-4] for x in sorted((x for x in J if x['symbol'].endswith('USDT')), key=lambda x: -float(x['quoteVolume'])) if x['symbol'][:-4] not in bad][:120]
    def one(s):
        a, e = [], int(dt.datetime(2018, 1, 1, tzinfo=U).timestamp()*1000)
        while True:
            q = get(f'https://data-api.binance.vision/api/v3/klines?symbol={s}USDT&interval=1d&limit=1000&startTime={e}')
            if not q: break
            a += [[int(x[0])//86400000, *map(float, x[1:5])] for x in q]; e = int(q[-1][0]) + 86400000
            if len(q) < 1000: break
        return s, np.array(a[:-1], float)
    with ThreadPoolExecutor(6) as p: return {s: a for s, a in p.map(one, L) if len(a) > 250}
def ema(c, n):
    a = 2/(n + 1); r = np.full(len(c), np.nan)
    if len(c) < n: return r
    r[n - 1] = c[:n].mean()
    for i in range(n, len(c)): r[i] = a*c[i] + (1 - a)*r[i - 1]
    return r
def sma(c, n): r = np.full(len(c), np.nan); s = np.cumsum(np.r_[0, c]); r[n - 1:] = (s[n:] - s[:-n])/n; return r
SL = 0 if SYN else .001                                         # 止损成交多让 0.1%
def sim(a, m9, idx, d, stop, cost, H=80):
    """idx=信号日;次日开盘进。返回 每笔净%, R, 进场日"""
    n = len(a); idx = idx[idx + 2 < n]; o, h, l, c = a[:, 1], a[:, 2], a[:, 3], a[:, 4]; e = o[idx + 1]; st = (l[idx] if d > 0 else h[idx]) if stop is None else e*(1 - d*stop); g = (e - st)*d > e*.001; idx, e, st = idx[g], e[g], st[g]; k = len(idx); px = np.full(k, np.nan); live = np.ones(k, bool); arm = np.zeros(k, bool)
    arm |= (c[idx] - m9[idx])*d > 0; pend = np.zeros(k, bool)
    for j in range(1, H + 1):
        i = np.minimum(idx + j, n - 1); end = live & ((idx + j >= n - 1) | (j == H)); q = live & pend; px[q] = o[i[q]]; live &= ~q
        ad = l[i] if d > 0 else h[i]; q = live & ((o[i] - st)*d <= 0); px[q] = o[i[q]]; live &= ~q; q = live & ((ad - st)*d <= 0); px[q] = st[q]*(1 - d*SL); live &= ~q; q = live & end; px[q] = c[i[q]]; live &= ~q
        s = (c[i] - m9[i])*d; arm |= s > 0; pend = arm & (s < 0)
        if not live.any(): break
    r = (px/e - 1)*d - cost; return r, r/np.abs(st/e - 1), a[idx + 1, 0]
def sig(a, f):
    c, h, l = a[:, 4], a[:, 2], a[:, 3]; m9, m21, m50 = f(c, 9), f(c, 21), f(c, 50); s9 = np.r_[np.nan, np.diff(m9)]; p9 = np.r_[np.nan, s9[:-1]]; ok = np.isfinite(m50); up = ok & (m9 > m21) & (m21 > m50) & (s9 > 0); I = np.arange(len(c)); dn = ok & (c < m50) & (m9 < m21)
    ab = np.where(ok, c > m50, False); cs = np.r_[0, np.cumsum(ab)]; w = lambda n: np.where(I >= n, cs[I] - cs[np.maximum(I - n, 0)], 0); br = ~ab & ok & np.r_[False, ab[:-1]] & (w(40) >= 34); last = np.maximum.accumulate(np.where(br, I, -999)); lo = np.array([l[last[i]:i].min()/m50[i] - 1 if last[i] >= 0 and 2 <= i - last[i] <= 20 else 0 for i in I])
    return m9, {'9日线拐头向上(在50日线上方)': (1, np.flatnonzero(ok & (s9 > 0) & (p9 <= 0) & (c > m50) & (c > m9))), '多头排列回踩9日线收回': (1, np.flatnonzero(up & (l <= m9) & (c > m9))), '对照:多头排列随便哪天买': (1, np.flatnonzero(up & (c > m9))), '首次跌破50日线后反弹碰线做空': (-1, np.flatnonzero((lo < -.02) & (h >= m50*.99) & (c < m50))), '对照:50日线下随便哪天空': (-1, np.flatnonzero(dn))}
def stat(r, R, d):
    if len(r) < 30: return {'笔': len(r)}
    w = (d//7).astype(int); u, iv = np.unique(w, return_inverse=True); S = np.bincount(iv, r); n = np.bincount(iv); g = np.random.default_rng(0).integers(0, len(u), (2000, len(u))); b = S[g].sum(1)/n[g].sum(1); srt = np.sort(R)[::-1]; k = max(1, len(R)//20)
    return {'笔': len(r), '胜率%': round(float((r > 0).mean()*100), 1), '每笔净%': round(float(r.mean()*100), 2), '95%区间': [round(float(x*100), 2) for x in np.percentile(b, [2.5, 97.5])], '每笔R': round(float(R.mean()), 2), '平均赚/平均亏': round(float(r[r > 0].mean()/-r[r <= 0].mean()), 1), '去掉最好5%后每笔R': round(float(srt[k:].mean()), 2)}
def vs(x, y):
    B = []; ws = np.unique(np.r_[x[2]//7, y[2]//7]).astype(int); m = lambda z: (np.bincount(np.searchsorted(ws, z[2]//7), z[0], len(ws)), np.bincount(np.searchsorted(ws, z[2]//7), minlength=len(ws))); a, na = m(x); b, nb = m(y); g = np.random.default_rng(1).integers(0, len(ws), (2000, len(ws))); q = a[g].sum(1)/np.maximum(na[g].sum(1), 1) - b[g].sum(1)/np.maximum(nb[g].sum(1), 1); return [round(float((x[0].mean() - y[0].mean())*100), 2), [round(float(v*100), 2) for v in np.percentile(q, [2.5, 97.5])]]
def study(D, cost, P):
    Q = {}
    for nm, f in (('EMA', ema), ('SMA', sma)):
        for sn, sp in (('止损=信号日高低点', None), ('止损=1.5%', .015)):
            T = {}
            for a in D.values():
                m9, G = sig(a, f)
                for k, (d, i) in G.items(): T.setdefault(k, []).append(sim(a, m9, i, d, sp, cost))
            T = {k: [np.concatenate(z) for z in zip(*v)] for k, v in T.items()}; W = Q.setdefault(f'{nm} {sn}', {})
            for k, (r, R, d) in T.items():
                W[k] = {p: stat(*[z[(d >= day(x)) & (d < day(y))] for z in (r, R, d)]) for p, (x, y) in P.items()}
            A = list(T)
            for k, b in ((A[0], A[2]), (A[1], A[2]), (A[3], A[4])): W[k]['比对照每笔多%(95%区间)'] = {p: vs(*[[z[(q[2] >= day(x)) & (q[2] < day(y))] for z in q] for q in (T[k], T[b])]) for p, (x, y) in P.items() if ((T[k][2] >= day(x)) & (T[k][2] < day(y))).sum() > 30}
    return Q
def show(D):
    o_ = {}
    for s, (x, y) in LK.items():
        if s not in D: o_[s] = '没有数据'; continue
        a = D[s]; c = a[:, 4]; i = int(np.searchsorted(a[:, 0], day(x))); 
        if i >= len(a): continue
        E = {n: ema(c, n) for n in (9, 21, 50)}; sl = np.diff(E[9])[i - 8:i + 3]/E[9][i]*100; z = {'日期': ds(a[i, 0]), '开高低收': [round(float(v), 2) for v in a[i, 1:5]], 'EMA9/21/50': [round(float(E[n][i]), 2) for n in (9, 21, 50)], '前一日收盘和EMA9': [round(float(c[i - 1]), 2), round(float(E[9][i - 1]), 2)], 'EMA9每日变化%(前7天到后2天)': [round(float(v), 2) for v in sl], '上次收盘在50日线上到今天几天': int(i - np.flatnonzero(c[:i + 1] > E[50][:i + 1])[-1])}
        if y: j = int(np.searchsorted(a[:, 0], day(y))); z['到出场日收盘涨跌%'] = round(float(c[j]/a[i, 4]*100 - 100), 1); z['途中最高/最低%'] = [round(float(a[i + 1:j + 1, 2].max()/a[i, 4]*100 - 100), 1), round(float(a[i + 1:j + 1, 3].min()/a[i, 4]*100 - 100), 1)]
        else: z['之后10天最低/最高%'] = [round(float(a[i + 1:i + 11, 3].min()/a[i, 4]*100 - 100), 1), round(float(a[i + 1:i + 11, 2].max()/a[i, 4]*100 - 100), 1)]
        o_[s] = z
    return o_
PU = {'2012-2019': ('2012-01-01', '2020-01-01'), '2020-2024': ('2020-01-01', '2025-01-01'), '2025-2026': ('2025-01-01', '2027-01-01')}; PC = {'2019-2022': ('2019-01-01', '2023-01-01'), '2023-2024': ('2023-01-01', '2025-01-01'), '2025-2026': ('2025-01-01', '2027-01-01')}
if SYN: out['美股'] = study(syn(5400, 60, 3), 0, PU)
else:
    D = us(US + ETF + ['SOXL', 'DUST']); out['他的几笔'] = show(D); D = {k: v for k, v in D.items() if k not in ('SOXL', 'DUST')}; out['美股品种数'] = len(D); out['美股'] = study(D, .001, PU); json.dump(out, open('data/luk.json', 'w'), ensure_ascii=False, indent=1)
    C = cr(); out['加密品种数'] = len(C); out['加密'] = study(C, .0015, PC); M = {k: C[k] for k in ('BTC', 'ETH', 'SOL', 'XRP', 'DOGE', 'BNB', 'ADA', 'LINK', 'AVAX', 'LTC', 'BCH') if k in C}; out['主流11币'] = study(M, .0015, PC)
json.dump(out, open('/tmp/luk.json' if SYN else 'data/luk.json', 'w'), ensure_ascii=False, indent=1)
for k in ('他的几笔', '美股品种数', '加密品种数'): print(k, json.dumps(out.get(k), ensure_ascii=False))
for k in ('美股', '加密', '主流11币'):
    for a, b in out.get(k, {}).items():
        for n, v in b.items(): print(k, a, n, json.dumps(v, ensure_ascii=False))
