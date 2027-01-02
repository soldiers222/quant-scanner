"""新闻检测评估:GDELT 15分钟事件量能不能抓到开战、对 BTC/原油有没有领先;CrudeBERT 实测。只读,写 data/oil-news.json(不存新闻标题)。"""
import json, io, zipfile, time, urllib.request as U, urllib.parse as P, datetime as dt, traceback, warnings, os, subprocess, csv
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
warnings.filterwarnings('ignore'); OUT = {}; r_ = lambda x, k=3: None if x is None or not np.isfinite(x) else round(float(x), k)
def save(): json.dump(OUT, open('data/oil-news.json', 'w'), ensure_ascii=False, indent=1, default=float)
def sec(n, f):
    t = time.time()
    try: OUT[n] = f()
    except Exception as e: traceback.print_exc(); OUT[n] = '失败 ' + repr(e)[:300]
    print('##', n, round(time.time() - t), '秒', json.dumps(OUT[n], ensure_ascii=False, default=float)[:3000], flush=True); save()
def get(u, t=40): return U.urlopen(U.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=t).read()
G = {'IR', 'IZ', 'IS', 'SA', 'QA', 'KU', 'BA', 'AE', 'MU', 'YM', 'LE', 'SY'}; A3 = {'IRN', 'ISR', 'IRQ', 'SAU', 'QAT', 'KWT', 'BHR', 'ARE', 'OMN', 'YEM'}
def one(t):
    u = f'http://data.gdeltproject.org/gdeltv2/{t:%Y%m%d%H%M%S}.export.CSV.zip'
    for i in range(2):
        try: z = zipfile.ZipFile(io.BytesIO(get(u))); break
        except Exception as e:
            if '404' in str(e): return None
    else: return None
    n = iran = fight = 0; dom = set()
    for l in z.open(z.namelist()[0]).read().decode('utf8', 'ignore').split('\n'):
        c = l.split('\t')
        if len(c) < 61: continue
        m = int(c[31] or 0); n += m
        if c[28] in ('18', '19', '20') and (c[53] in G or c[7] in A3 or c[17] in A3):
            fight += m
            if 'IRN' in (c[7], c[17]) or c[53] == 'IR': iran += m; dom.add(c[60].split('/')[2] if c[60].count('/') > 2 else '')
    return t, n, fight, iran, len(dom)
X = {}
def gdelt():
    T = list(pd.date_range('2026-01-15', dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - pd.Timedelta(minutes=30), freq='15min')); 
    with ThreadPoolExecutor(48) as ex: L = [x for x in ex.map(one, T) if x]
    d = pd.DataFrame(L, columns=['t', 'n', 'fight', 'iran', 'dom']).set_index('t'); X['g'] = d; d['s'] = d['iran']/d['n'].clip(lower=1)*100; return {'文件数': [len(d), len(T)], '伊朗冲突占比% 分位': {str(q): r_(d['s'].quantile(q), 2) for q in (.5, .9, .99, .999)}}
sec('1 GDELT 15分钟', gdelt)
def spikes(d, col='s', w=4, k=4, mn=8):   # 最近1小时的占比 ≥ 前14天中位的 k 倍,且不同网站数够多
    s = d[col].rolling(w).mean(); b = d[col].rolling(14*96, min_periods=3*96).median().shift(w); dm_ = d['dom'].rolling(w).sum(); q = (s > k*b) & (dm_ >= mn); o = []; last = None
    for t in d.index[q]:
        if last is None or t - last > pd.Timedelta(hours=24): o.append(t)
        last = t if last is None or t - last > pd.Timedelta(hours=24) else last
    return [t + pd.Timedelta(minutes=15) for t in o]          # 文件名是时段开头/发布时刻,再加15分钟当作能看到的时间
def px(s, a):
    b = []; a = int(pd.Timestamp(a).timestamp()*1000)
    while True:
        k = json.loads(get(f'https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=15m&limit=1000&startTime={a}')); b += [(x[0] + 900000, float(x[4])) for x in k]
        if len(k) < 1000: break
        a = k[-1][0] + 1
    q = pd.Series(dict(b)); q.index = pd.to_datetime(q.index, unit='ms'); return q
def lead():
    d = X['g']; B = np.log(px('BTCUSDT', '2026-01-10')); X['B'] = B; o = {}
    for k in (3, 4, 6, 8):
        T = pd.DatetimeIndex(spikes(d, k=k)); f = lambda a, b: B.reindex(T + pd.Timedelta(minutes=b), method='ffill').values - B.reindex(T + pd.Timedelta(minutes=a), method='ffill').values; c = lambda v: [len(v), r_(np.nanmean(v)*1e4, 1), r_((v > 0).mean()*100, 0), r_(np.nanmean(v)/(np.nanstd(v)/np.sqrt(max(len(v), 1))), 2)] if len(v) > 2 else len(v)
        o[f'{k}倍'] = {'时刻(北京)': [str(t + pd.Timedelta(hours=8))[2:16] for t in T][-25:], '前4时': c(f(-240, 0)), '后1时': c(f(0, 60)), '后4时': c(f(0, 240)), '后24时': c(f(0, 1440)), '后24时波动比平时': r_(np.nanmean(np.abs(f(0, 1440)))/np.nanmean(np.abs(B.diff(96))), 2)}
    for nm, a, b in (('2026-02-28 开战', '2026-02-28 04:00', '2026-02-28 12:00'), ('2026-08-30', '2026-08-30 00:00', '2026-08-31 00:00'), ('2027-01-01', '2027-01-01 18:00', '2027-01-02 04:00')):
        q = d[a:b]; o['过程 ' + nm] = {(t + pd.Timedelta(hours=8)).strftime('%d日%H:%M'): [r_(x.s, 2), int(x.dom), r_(np.exp(B.asof(t)), 0)] for t, x in q.iloc[::2].iterrows()}
    s = d['s'].rolling(4).mean(); z = np.log(s.clip(lower=.01)).diff(4); o['新闻量变化对 BTC 相关(15分钟格,+为之后)'] = {str(j*15): r_(z.corr(B.diff().reindex(z.index).shift(-j)), 3) for j in (-8, -4, -2, -1, 0, 1, 2, 4, 8)}; return o
sec('2 新闻突增对BTC', lead)
# ---- CrudeBERT:40 条自编标题(标好对油价的方向),再用公开仓库的历史情绪分数做日线检验
UPH = ['US and Israel launch strikes on Iran', 'Iran closes Strait of Hormuz to all shipping', 'Explosions reported in Tehran and Isfahan', 'Trump announces missile attack on Iran', 'Iran fires ballistic missiles at Israel', 'Drone attack hits Saudi Aramco refinery', 'Oil tanker seized near Strait of Hormuz', 'OPEC+ agrees to cut output by 1 million barrels per day', 'Saudi Arabia extends voluntary production cuts', 'Crude inventories fall by 8 million barrels', 'Libya declares force majeure at largest oil field', 'Hurricane shuts in Gulf of Mexico oil production', 'US imposes new sanctions on Iranian oil exports', 'Pipeline explosion halts Iraqi crude exports', 'China oil imports hit record high', 'Houthis attack oil tanker in Red Sea', 'Washington weighs military strikes on Iran', 'Ceasefire talks between US and Iran collapse', 'Russia halts oil exports after refinery attacks', 'Iran threatens to target Gulf oil terminals']
DNH = ['US and Iran agree ceasefire', 'Strait of Hormuz reopens to tanker traffic', 'Iran and US sign peace memorandum', 'OPEC+ agrees to raise output by 500,000 barrels per day', 'Crude inventories rise by 9 million barrels', 'Libya resumes oil exports after deal', 'US lifts sanctions on Iranian oil', 'IEA cuts global oil demand forecast', 'Saudi Arabia to increase production next month', 'US to release 50 million barrels from strategic reserve', 'China demand for crude slumps', 'Recession fears weigh on fuel demand', 'Trump says Iran strikes called off', 'Iran says it will halt attacks on shipping', 'Oil production in US hits record high', 'Israel and Iran halt fighting after truce', 'Refinery restarts after outage', 'Iran nuclear deal reached in Geneva', 'Tankers resume transit through Hormuz', 'Saudi Arabia slashes crude prices for Asia']
OTH = ['Apple unveils new iPhone', 'Lakers beat Celtics in overtime', 'Fed leaves interest rates unchanged', 'Bitcoin rises above 50,000 dollars', 'Actor strikes in Hollywood end', 'Football club strikes deal for new striker', 'Lightning strikes home in Ohio', 'New museum opens in Paris', 'Teachers strike over pay', 'Trump attacks media at rally']
def bert():
    import torch; from transformers import AutoTokenizer, BertConfig, BertForSequenceClassification; from huggingface_hub import hf_hub_download; o = {}
    tk = AutoTokenizer.from_pretrained('bert-base-uncased'); H = UPH + DNH + OTH; lab = np.array([1]*len(UPH) + [-1]*len(DNH) + [0]*len(OTH))
    for nm, rep in (('CrudeBERT', 'Captain-1337/CrudeBERT'), ('FinBERT', 'ProsusAI/finbert')):
        c = json.load(open(hf_hub_download(rep, 'config.json'))); cfg = BertConfig(**{k: v for k, v in c.items() if k not in ('id2label', 'label2id', 'architectures')}, num_labels=3); m = BertForSequenceClassification(cfg); sd = torch.load(hf_hub_download(rep, 'pytorch_model.bin'), map_location='cpu', weights_only=True); miss = m.load_state_dict(sd, strict=False); m.eval(); t = time.time()
        with torch.no_grad(): p = torch.softmax(m(**tk(H, return_tensors='pt', padding=True, truncation=True, max_length=64)).logits, 1).numpy()
        s = p[:, 0] - p[:, 1]; X[nm] = s; o[nm] = {'配置标签': c.get('id2label'), '缺的权重': len(miss.missing_keys), '油价涨类 判对%': r_((s[lab == 1] > .3).mean()*100, 0), '油价跌类 判对%': r_((s[lab == -1] < -.3).mean()*100, 0), '无关类 误报%': r_((np.abs(s[lab == 0]) > .3).mean()*100, 0), '每条毫秒': r_((time.time() - t)/len(H)*1000, 0), '判错的例子': [[h, r_(x, 2)] for h, x, y in zip(H, s, lab) if (y and np.sign(x)*(abs(x) > .3) != y) or (not y and abs(x) > .3)][:24]}
    return o
sec('3 CrudeBERT 标题测试', bert)
def dailysent():
    subprocess.run(['git', 'clone', '-q', '--depth', '1', 'https://github.com/ryuoi0501-web/WTI-Futures-Forecast-and-Simulated-Trading-Sessions-with-CrudeBERT', '/tmp/ryu'], check=True); s = pd.read_csv('/tmp/ryu/crude_sentiment/data/gdelt_sentiment_20190923_20260921_merged/daily_sentiment.csv', parse_dates=['batch_date_utc']).set_index('batch_date_utc'); import yfinance as yf; o = {'有标题的天数': int((s.headlines_total > 0).sum())}
    for nm, tk in (('WTI', 'CL=F'), ('BTC', 'BTC-USD')):
        c = yf.download(tk, start='2019-09-01', end='2026-09-25', progress=False, auto_adjust=False)['Close'].squeeze().dropna(); c = c[c > 1]; c.index = pd.to_datetime(c.index).tz_localize(None); r = np.log(c).diff(); q = {}
        for col in ('mean_crudebert_score', 'mean_finbert_score'):
            z = s[col].dropna(); z = z.rolling(3, min_periods=1).mean(); i = z.index; loc = np.searchsorted(c.index.values, (i + pd.Timedelta(days=1)).values); ok = loc + 5 < len(c); nx = np.log(c.values[loc[ok] + 1]/c.values[loc[ok]]); n5 = np.log(c.values[loc[ok] + 5]/c.values[loc[ok]]); sm = r.reindex(i).values; zz = z.values; from scipy.stats import spearmanr as sp
            q[col] = {'同一天 秩相关': r_(sp(zz, sm, nan_policy='omit')[0]), '隔天后1天 秩相关/p': [r_(v) for v in sp(zz[ok], nx)], '后5天 秩相关': r_(sp(zz[ok], n5)[0]), '按正负做 平均bp/t': [r_((np.sign(zz[ok])*nx).mean()*1e4, 1), r_((np.sign(zz[ok])*nx).mean()/((np.sign(zz[ok])*nx).std()/np.sqrt(ok.sum())), 2)]}
        v = s.headlines_total; vz = v/v.rolling(28).median().shift(1).clip(lower=1); T = vz.index[vz > 3]; loc = np.searchsorted(c.index.values, (T + pd.Timedelta(days=1)).values); loc = loc[loc + 1 < len(c)]; w = np.log(c.values[loc + 1]/c.values[loc]); q['标题量3倍后1天'] = [len(w), r_(w.mean()*1e4, 1), '波动比平时', r_(np.abs(w).mean()/np.abs(r).mean(), 2)]; o[nm] = q
    return o
sec('4 历史情绪分数检验', dailysent)
