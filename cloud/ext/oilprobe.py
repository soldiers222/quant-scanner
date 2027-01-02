"""探一下:原油和新闻的数据源在 GitHub 上哪些能用。只读,写 data/oil-probe.json。"""
import json, time, urllib.request as U, urllib.parse as P, traceback
out = {}
def get(u, body=None, t=40, h={}):
    r = U.Request(u, data=json.dumps(body).encode() if body is not None else None, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36', **({'Content-Type': 'application/json'} if body is not None else {}), **h}); return U.urlopen(r, timeout=t).read()
def run(n, f):
    t = time.time()
    try: out[n] = f()
    except Exception as e: out[n] = '失败 ' + type(e).__name__ + ' ' + str(e)[:200]
    print(n, round(time.time() - t, 1), json.dumps(out[n], ensure_ascii=False)[:900], flush=True)
def yh(s, rng, iv):
    def f():
        j = json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{P.quote(s)}?range={rng}&interval={iv}'))['chart']['result'][0]; t = j['timestamp']; c = j['indicators']['quote'][0]['close']; return [len(t), time.strftime('%F %H:%M', time.gmtime(t[0])), time.strftime('%F %H:%M', time.gmtime(t[-1])), c[-1]]
    return f
for s in ('CL=F', 'BZ=F'):
    run(f'yahoo {s} 日线', yh(s, 'max', '1d')); run(f'yahoo {s} 1小时', yh(s, '730d', '1h')); run(f'yahoo {s} 5分钟', yh(s, '60d', '5m'))
HL = 'https://api.hyperliquid.xyz/info'
run('HL dexs', lambda: [x['name'] if x else None for x in json.loads(get(HL, {'type': 'perpDexs'}))])
def hl():
    o = {}
    for d in [x['name'] for x in json.loads(get(HL, {'type': 'perpDexs'})) if x]:
        m, c = json.loads(get(HL, {'type': 'metaAndAssetCtxs', 'dex': d}))
        for a, b in zip(m['universe'], c):
            if any(k in a['name'].upper() for k in ('OIL', 'CL', 'BRENT', 'WTI', 'USO', 'GOLD', 'NATGAS', 'SP500', 'XYZ100')): o[a['name']] = [b.get('markPx'), round(float(b.get('dayNtlVlm') or 0)/1e6, 1), a.get('isDelisted')]
        time.sleep(.3)
    return o
run('HL 油相关', hl)
def hk(c, iv, days):
    def f():
        now = int(time.time()*1000); k = json.loads(get(HL, {'type': 'candleSnapshot', 'req': {'coin': c, 'interval': iv, 'startTime': now - days*86400000, 'endTime': now}})); return [len(k), time.strftime('%F %H:%M', time.gmtime(k[0]['t']/1000)), k[-1]['c'], time.strftime('%F %H:%M', time.gmtime(k[-1]['t']/1000))]
    return f
for c in ('xyz:CL', 'xyz:BRENTOIL'):
    for iv, d in (('1h', 400), ('5m', 30), ('1d', 800)): run(f'HL {c} {iv}', hk(c, iv, d)); time.sleep(.3)
run('Deribit 油', lambda: [x['instrument_name'] for x in json.loads(get('https://www.deribit.com/api/v2/public/get_instruments?currency=any&kind=future'))['result'] if any(k in x['instrument_name'] for k in ('OIL', 'WTI', 'BRENT', 'CL', 'XAU', 'PAXG'))])
def bv():
    import re; x = get('https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/daily/klines/').decode(); return len(re.findall('<Prefix>', x))
run('币安历史目录', bv)
for s in ('CLUSDT', 'BZUSDT', 'USOUSDT', 'XTIUSDT'):
    def f(s=s):
        import re; x = get(f'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/daily/klines/{s}/1m/').decode(); k = re.findall(r'1m-(\d{4}-\d\d-\d\d)\.zip<', x); return [len(k), k[:1], k[-1:]]
    run('币安 ' + s, f)
G = 'https://api.gdeltproject.org/api/v2/doc/doc?'
def gd(q, mode, a, b, mx=None):
    def f():
        x = None
        for i in range(4):
            try: x = get(G + P.urlencode({'query': q, 'mode': mode, 'format': 'json', 'startdatetime': a, 'enddatetime': b, **({'maxrecords': mx, 'sort': 'dateasc'} if mx else {})}), t=60); j = json.loads(x); break
            except Exception as e: err = str(e) + str(x)[:120]; time.sleep(8)
        else: raise RuntimeError(err)
        if 'articles' in j: return [len(j['articles']), [(z['seendate'], z['title'][:90], z['domain']) for z in j['articles'][:4]]]
        t = j['timeline'][0]['data']; return [len(t), t[:2], t[-2:]]
    return f
Q = '(Iran OR Hormuz) (strike OR strikes OR attack OR missile) sourcelang:english'
run('GDELT 近况 量', gd(Q, 'timelinevolraw', '20270101150000', '20270102060000')); time.sleep(6)
run('GDELT 长史 量', gd(Q, 'timelinevolraw', '20240101000000', '20270102000000')); time.sleep(6)
run('GDELT 标题', gd(Q, 'artlist', '20270101200000', '20270101233000', 250)); time.sleep(6)
run('GDELT 2024标题', gd('oil price (Iran OR OPEC) sourcelang:english', 'artlist', '20240413180000', '20240413235900', 50))
import re, html
def rss(u):
    def f():
        x = get(u).decode('utf8', 'ignore'); it = re.findall(r'<item>(.*?)</item>', x, re.S); g = lambda s, k: html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', (re.search(rf'<{k}[^>]*>(.*?)</{k}>', s, re.S) or [0, ''])[1])).strip(); return [len(it), [(g(i, 'pubDate'), g(i, 'title')[:90]) for i in it[:4]]]
    return f
for n, u in {'谷歌新闻 1小时': 'https://news.google.com/rss/search?' + P.urlencode({'q': '(Iran OR Hormuz OR OPEC OR "crude oil") when:1h', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'}), '谷歌新闻 历史段': 'https://news.google.com/rss/search?' + P.urlencode({'q': 'Iran strike after:2024-04-13 before:2024-04-14', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'}), 'BBC': 'https://feeds.bbci.co.uk/news/world/middle_east/rss.xml', '半岛': 'https://www.aljazeera.com/xml/rss/all.xml', 'CNBC能源': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19836768', 'OilPrice': 'https://oilprice.com/rss/main', 'Investing原油': 'https://www.investing.com/rss/news_11.rss', 'FinancialJuice': 'https://www.financialjuice.com/feed.ashx?xy=rss', '联储': 'https://www.federalreserve.gov/feeds/press_all.xml', 'EIA': 'https://www.eia.gov/rss/todayinenergy.xml', 'CoinDesk': 'https://www.coindesk.com/arc/outboundfeeds/rss/'}.items(): run(n, rss(u))
run('CrudeBERT 文件', lambda: [(x['rfilename'], x.get('size')) for x in json.loads(get('https://huggingface.co/api/models/Captain-1337/CrudeBERT?blobs=true'))['siblings']] + [str(json.loads(get('https://huggingface.co/api/models/Captain-1337/CrudeBERT')).get('cardData'))])
run('CrudeBERT 配置', lambda: json.loads(get('https://huggingface.co/Captain-1337/CrudeBERT/resolve/main/crude_bert_config.json')))
json.dump(out, open('data/oil-probe.json', 'w'), ensure_ascii=False, indent=1)
