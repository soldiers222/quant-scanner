"""原油价格模型评估 + 原油对 BTC 的领先关系。滚动验证,只读,写 data/oil.json。"""
import json, io, zipfile, time, urllib.request as U, datetime as dt, warnings, traceback, sys
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import numpy as np, pandas as pd, yfinance as yf
warnings.filterwarnings('ignore'); import logging; logging.disable(logging.WARNING)
OUT = {}; r_ = lambda x, k=3: None if x is None or not np.isfinite(x) else round(float(x), k)
def save(): json.dump(OUT, open('data/oil.json', 'w'), ensure_ascii=False, indent=1, default=float)
def sec(n, f):
    t = time.time()
    try: OUT[n] = f()
    except Exception as e: traceback.print_exc(); OUT[n] = '失败 ' + repr(e)[:300]
    print('##', n, round(time.time() - t), '秒', json.dumps(OUT[n], ensure_ascii=False, default=float)[:3500], flush=True); save()
def get(u, body=None, t=60):
    for i in range(3):
        try: return U.urlopen(U.Request(u, data=json.dumps(body).encode() if body is not None else None, headers={'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'}), timeout=t).read()
        except Exception as e:
            if '404' in str(e) or i == 2: raise
            time.sleep(3)
def dm(e1, e2, h=1):                      # Diebold-Mariano,负数=第一个更准
    d = e1**2 - e2**2; d = d[np.isfinite(d)]; n = len(d); m = d.mean(); g = [((d[k:] - m)*(d[:n - k] - m)).sum()/n for k in range(h)]; v = (g[0] + 2*sum(g[1:]))/n; return m/np.sqrt(v) if v > 0 else np.nan
def daily(s):
    x = yf.download(s, period='max', interval='1d', progress=False, auto_adjust=False)['Close']; x = (x.iloc[:, 0] if getattr(x, 'ndim', 1) == 2 else x).dropna(); x = x[x > 1]; x.index = pd.to_datetime(x.index).tz_localize(None); return x
# ---- A 油价预测:滚动验证。不变(随机游走)是基准
def arima_job(a):
    y, order, s0 = a; from statsmodels.tsa.arima.model import ARIMA; n = len(y); R = np.diff(y); p1 = np.full(n, np.nan); P5 = {}
    for s in range(s0, n - 1, 126):
        w = R[max(0, s - 1000):s]; 
        try: m = ARIMA(w*100, order=(order[0], 0, order[2]), trend='c').fit(method_kwargs={'maxiter': 60})
        except Exception: continue
        e = min(s + 126, n - 1); z = m.apply(R[max(0, s - 1000):e]*100); k = e - s; q = np.asarray(z.predict())[-k:]/100; p1[s + 1:e + 1] = y[s:e] + q
        for t in range(s, e, 5): P5[t] = y[t] + np.asarray(m.apply(R[max(0, t - 300):t]*100).forecast(5)).sum()/100
    return p1, P5
def prophet_job(a):
    y, d, ts = a; import logging; logging.getLogger('cmdstanpy').disabled = True; logging.getLogger('prophet').disabled = True; from prophet import Prophet; o = []
    for t in ts:
        m = Prophet(changepoint_prior_scale=.15, weekly_seasonality=False, daily_seasonality=False, yearly_seasonality=True, uncertainty_samples=0); m.fit(pd.DataFrame({'ds': d[t - 750:t + 1], 'y': y[t - 750:t + 1]})); f = m.predict(pd.DataFrame({'ds': [d[t + 1], d[t + 5]]}))['yhat'].values; o.append((t, f[0], f[1]))
    return o
def forecast():
    res = {}
    for s, nm in (('CL=F', 'WTI'), ('BZ=F', '布油')):
        x = daily(s); y = np.log(x.values); d = x.index; n = len(y); s0 = 1250; T = list(range(s0, n - 6, 10)); cols = {}
        with ProcessPoolExecutor(4) as ex:
            J = {f'ARIMA{o}': ex.submit(arima_job, (y, o, s0)) for o in ((1, 1, 1), (2, 1, 1))}; PJ = [ex.submit(prophet_job, (y, d, T[i::4])) for i in range(4)]
            A = {k: v.result() for k, v in J.items()}; pr = sorted(sum([p.result() for p in PJ], []))
        rw = {'1天': y[s0:n - 1], }; act1 = y[s0 + 1:n]; e0 = act1 - y[s0:n - 1]; o = {'数据': [len(y), str(d[0])[:10], str(d[-1])[:10], r_(np.exp(y[-1]), 2)], '不变 1天误差%': r_(np.sqrt((e0**2).mean())*100)}
        yr = np.array([t.year for t in d[s0 + 1:]])
        for k, (p1, P5) in A.items():
            q = p1[s0 + 1:]; ok = np.isfinite(q); e = act1 - q; sg = np.sign(q - y[s0:n - 1]); ret = sg*e0; t5 = np.array([t for t in P5 if t + 5 < n]); a5 = y[t5 + 5]; f5 = np.array([P5[t] for t in t5]); b5 = y[t5]
            o[k] = {'1天误差比(小于1才有用)': r_(np.sqrt(np.nanmean(e[ok]**2)/np.mean(e0[ok]**2)), 4), 'DM': r_(dm(e[ok], e0[ok]), 2), '方向对%': r_((sg[ok]*e0[ok] > 0).mean()*100, 1), '按方向做 年夏普(扣3bp换手)': r_((np.nanmean(ret - 3e-4*np.abs(np.diff(sg, prepend=0)))/np.nanstd(ret))*np.sqrt(252), 2), '5天误差比': r_(np.sqrt(((a5 - f5)**2).mean()/((a5 - b5)**2).mean()), 4), '5天方向对%': r_((np.sign(f5 - b5)*(a5 - b5) > 0).mean()*100, 1), '2026年1天误差比': r_(np.sqrt(np.nanmean(e[ok & (yr >= 2026)]**2)/np.mean(e0[ok & (yr >= 2026)]**2)), 4)}
        t = np.array([z[0] for z in pr]); f1 = np.array([z[1] for z in pr]); f5 = np.array([z[2] for z in pr]); o['Prophet'] = {'次数': len(t), '1天误差比(小于1才有用)': r_(np.sqrt(((y[t + 1] - f1)**2).mean()/((y[t + 1] - y[t])**2).mean()), 3), '5天误差比': r_(np.sqrt(((y[t + 5] - f5)**2).mean()/((y[t + 5] - y[t])**2).mean()), 3), 'DM(5天)': r_(dm(y[t + 5] - f5, y[t + 5] - y[t]), 2), '5天方向对%': r_((np.sign(f5 - y[t])*(y[t + 5] - y[t]) > 0).mean()*100, 1)}
        P = list(A.values()); q = (P[0][0] + P[1][0])/2; q = q[s0 + 1:]; ok = np.isfinite(q); o['简单平均(两个ARIMA)'] = {'1天误差比(小于1才有用)': r_(np.sqrt(((act1 - q)[ok]**2).mean()/(e0[ok]**2).mean()), 4)}
        # 波动率:GARCH / EWMA / 20天 / 60天
        from arch import arch_model; R = np.diff(y)*100; R = np.clip(R, -25, 25); m = len(R); g = np.full(m, np.nan); gj = np.full(m, np.nan)
        for s_ in range(1250, m, 63):
            for arr, kw in ((g, {}), (gj, {'o': 1})):
                try:
                    am = arch_model(R[s_ - 1250:min(s_ + 63, m)], vol='Garch', p=1, q=1, dist='t', mean='Constant', **kw); fit = am.fit(disp='off', last_obs=1250, show_warning=False); par = fit.params; f = am.fix(par); v = f.conditional_volatility**2; k = min(63, m - s_); arr[s_:s_ + k] = v[1250:1250 + k]
                except Exception: pass
        ew = np.full(m, np.nan); v = R[:60].var()
        for i in range(60, m): ew[i] = v; v = .94*v + .06*R[i]**2
        sr = pd.Series(R); V = {'GARCH': g, 'GJR-GARCH': gj, 'EWMA': ew, '20天滚动': sr.rolling(20).var().shift(1).values, '60天滚动': sr.rolling(60).var().shift(1).values}; ok = np.all([np.isfinite(z) & (z > 0) for z in V.values()], 0); r2 = np.maximum(R**2, 1e-4)
        ql = {k: (np.log(z) + r2/z)[ok] for k, z in V.items()}; b = ql['20天滚动']; o['波动率预测 QLIKE(越小越好)'] = {k: [r_(z.mean(), 4), '比20天滚动 t', r_((z - b).mean()/((z - b).std()/np.sqrt(len(b))), 1), '超过3倍标准差的天数%', r_((np.abs(R[ok]) > 3*np.sqrt(V[k][ok])).mean()*100, 2)] for k, z in ql.items()}
        o['现在年化波动%'] = {k: r_(np.sqrt(z[-1]*252), 1) for k, z in V.items()}; res[nm] = o
    return res
sec('A 油价预测', forecast)
# ---- B 分钟级:原油和 BTC 谁先动(币安 CL/BZ 永续,2026-04 起)
def bn(sym, a, b):
    days = pd.date_range(a, b); 
    def one(d):
        try: z = zipfile.ZipFile(io.BytesIO(get(f'https://data.binance.vision/data/futures/um/daily/klines/{sym}/1m/{sym}-1m-{d:%Y-%m-%d}.zip'))); q = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False); q = q[pd.to_numeric(q[0], errors='coerce').notna()].astype(float); return q[[0, 4, 7]]
        except Exception: return None
    with ThreadPoolExecutor(16) as ex: L = [x for x in ex.map(one, days) if x is not None]
    q = pd.concat(L); q.index = pd.to_datetime(q[0], unit='ms' if q[0].iloc[0] < 1e14 else 'us'); return q[4], q[7]
def hl(c, iv, ms0):
    o = {}; a = ms0; now = int(time.time()*1000); step = {'1m': 60000, '5m': 300000, '1h': 3600000}[iv]
    while a < now:
        k = json.loads(get('https://api.hyperliquid.xyz/info', {'type': 'candleSnapshot', 'req': {'coin': c, 'interval': iv, 'startTime': a, 'endTime': min(now, a + 4900*step)}})); o.update({x['t']: float(x['c']) for x in k}); a += 4900*step; time.sleep(.4)
    s = pd.Series(o).sort_index(); s.index = pd.to_datetime(s.index, unit='ms'); return s
def drb(ins, res, a, b): j = json.loads(get(f'https://www.deribit.com/api/v2/public/get_tradingview_chart_data?instrument_name={ins}&resolution={res}&start_timestamp={a}&end_timestamp={b}'))['result']; return pd.DataFrame({'c': j['close'], 'h': j['high'], 'l': j['low'], 'v': j['cost']}, index=pd.to_datetime(j['ticks'], unit='ms'))
D = {}
def minute():
    for k, s in (('BTC', 'BTCUSDT'), ('WTI', 'CLUSDT'), ('布油', 'BZUSDT'), ('ETH', 'ETHUSDT')): D[k], D[k + 'v'] = bn(s, '2026-04-01', '2027-01-01')
    x = pd.DataFrame({k: D[k] for k in ('BTC', 'WTI', '布油', 'ETH')}).resample('1min').last().ffill(limit=5); D['m'] = x; o = {'范围': [str(x.index[0]), str(x.index[-1]), {k: r_(x[k].notna().mean(), 3) for k in x}], '日均成交百万U': {k: r_(D[k + 'v'].resample('1D').sum().median()/1e6, 1) for k in ('BTC', 'WTI', '布油')}}
    q = x.resample('5min').last(); r = np.log(q).diff()
    for k in ('WTI', '布油'):
        o[f'5分钟相关 {k}(t) 对 BTC(t+几)'] = {str(j*5): r_(r[k].corr(r['BTC'].shift(-j)), 3) for j in range(-4, 7)}; z = r[k].abs() > 5*r[k].rolling(2016, min_periods=500).std().shift(1); o[f'{k} 大动(5倍)时'] = {'次数': int(z.sum()), **{str(j*5): r_(r[k][z].corr(r['BTC'].shift(-j)[z]), 3) for j in (-2, -1, 0, 1, 2, 3, 6)}}
    return o
sec('B 分钟领先', minute)
def wk(t, v): # 按周聚类的 t
    s = pd.Series(v, index=t).dropna(); g = s.groupby([s.index.isocalendar().year, s.index.isocalendar().week]); m = s.mean(); u = g.apply(lambda z: (z - m).sum()); k = len(u); return [len(s), r_(m*1e4, 1), r_((s > 0).mean()*100, 0), r_(m/(np.sqrt((u**2).sum())/len(s)), 2) if k > 3 else None]
def shocks(p, mins, k, floor, cd=240):     # mins 分钟涨跌超过 k 倍7天波动,且超过 floor%
    r = np.log(p/p.shift(mins)); sd = np.log(p).diff(mins).rolling(7*1440, min_periods=3*1440).std().shift(mins); z = r/sd; out = []; last = None
    for t, v in zip(r.index[(z.abs() > k) & (r.abs() > floor/100)], r[(z.abs() > k) & (r.abs() > floor/100)]):
        if last is None or (t - last).total_seconds() > cd*60: out.append((t, np.sign(v))); last = t
    return out
def event():
    x = D['m']; lb = np.log(x['BTC'].ffill()); o = {}
    for name in ('WTI', '布油'):
        for mins, k, fl in ((15, 4, 1), (15, 6, 1.5), (60, 3, 1.5), (60, 4, 2.5), (60, 5, 4)):
            E = shocks(x[name], mins, k, fl); q = {}
            for lab, sg in (('油急涨', 1), ('油急跌', -1)):
                T = pd.DatetimeIndex([t for t, s in E if s == sg]); 
                if len(T) < 5: q[lab] = len(T); continue
                f = lambda a, b: lb.reindex(T + pd.Timedelta(minutes=b), method='ffill').values - lb.reindex(T + pd.Timedelta(minutes=a), method='ffill').values
                q[lab + ' [次数,BTC bp,涨的%,周聚类t]'] = {'同时段': wk(T, f(-mins, 0)), '后15分': wk(T, f(1, 16)), '后1时': wk(T, f(1, 61)), '后4时': wk(T, f(1, 241)), '后24时': wk(T, f(1, 1441)), '后24时波动比平时': r_(np.nanmean(np.abs(f(1, 1441)))/np.nanmean(np.abs(lb.diff(1440))), 2)}
            o[f'{name} {mins}分钟 {k}倍且>{fl}%'] = q
    return o
sec('B2 原油急动后 BTC', event)
def hourly():
    c = yf.download('CL=F', period='730d', interval='1h', progress=False, auto_adjust=False)['Close'].squeeze().dropna(); c.index = pd.to_datetime(c.index).tz_convert('UTC').tz_localize(None); b = []; a = int(c.index[0].timestamp()*1000)
    while True:
        k = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000&startTime={a}')); b += [(x[0], float(x[4])) for x in k]; 
        if len(k) < 1000: break
        a = k[-1][0] + 1
    B = pd.Series(dict(b)); B.index = pd.to_datetime(B.index, unit='ms'); lb = np.log(B); r = np.log(c).diff(); gap = c.index.to_series().diff() <= pd.Timedelta(hours=1.1); r = r[gap]; sd = r.rolling(480, min_periods=200).std().shift(1); o = {'范围': [str(c.index[0]), str(c.index[-1]), len(c)], '1小时相关 油(t) 对 BTC(t+几)': {str(j): r_(r.corr(lb.diff().shift(-j).reindex(r.index)), 3) for j in range(-3, 5)}}
    for k in (3, 4, 6):
        for lab, m in (('急涨', r > k*sd), ('急跌', r < -k*sd)):
            T = r.index[m.values]; f = lambda a, b: lb.reindex(T + pd.Timedelta(hours=b)).values - lb.reindex(T + pd.Timedelta(hours=a)).values; o[f'油{lab}{k}倍'] = {'同一小时': wk(T, f(-1, 0)), '后1时': wk(T, f(0, 1)), '后4时': wk(T, f(0, 4)), '后24时': wk(T, f(0, 24)), '后72时': wk(T, f(0, 72))}
    return o
sec('B3 两年小时线', hourly)
def thisevent():
    a = int(dt.datetime(2027, 1, 1, 12, tzinfo=dt.timezone.utc).timestamp()*1000); o = {}; now = int(time.time()*1000); S = {}
    for k, i in (('BTC', 'BTC_USDC-PERPETUAL'), ('布油', 'BRENTOIL_USDC-PERPETUAL'), ('WTI', 'WTIOIL_USDC-PERPETUAL')): S[k] = drb(i, 1, a, now)
    S['HL布油'] = pd.DataFrame({'c': hl('xyz:BRENTOIL', '1m', a)}); q = pd.DataFrame({k: v['c'] for k, v in S.items()}).resample('1min').last().ffill()
    for h in pd.date_range('2027-01-01 20:30', '2027-01-02 01:00', freq='10min'): o[(h + pd.Timedelta(hours=8)).strftime('%d日%H:%M')] = {k: r_(q[k].asof(h), 2) for k in q}
    l = q.iloc[-1]; o['现在'] = {k: r_(l[k], 2) for k in q}; 
    for i in ('BRENTOIL_USDC-PERPETUAL', 'WTIOIL_USDC-PERPETUAL'): z = drb(i, '1D', now - 700*86400000, now); z = z[z['v'] > 0]; h = drb(i, 60, now - 200*3600000, now); o[i] = {'有成交的日线': [len(z), str(z.index[0])[:10]], '日成交U中位(近30天)': r_(z['v'].tail(30).median(), 0), '没成交的小时%(近200时)': r_((h['v'] == 0).mean()*100, 0)}
    p = q['HL布油']; z = np.log(p/p.shift(15)); o['HL布油15分钟涨超1.5%的时刻(北京)'] = [str(t + pd.Timedelta(hours=8))[5:16] for t in z.index[z > .015]][:12]; z = np.log(q['布油']/q['布油'].shift(15)); o['交易所布油15分钟涨超1.5%的时刻(北京)'] = [str(t + pd.Timedelta(hours=8))[5:16] for t in z.index[z > .015]][:12]
    return o
sec('B4 这次的分钟', thisevent)
