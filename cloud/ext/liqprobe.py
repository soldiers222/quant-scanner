"""探测真实清算历史数据哪里有。只读,写 data/liq-probe.json。"""
import json, re, time, urllib.request as U, zipfile, io
out = {}
def get(u, t=40): return U.urlopen(U.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=t).read()
S = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix='
def run(n, f):
    try: out[n] = f()
    except Exception as e: out[n] = '失败 ' + repr(e)[:200]
    print(n, json.dumps(out[n], ensure_ascii=False)[:1200], flush=True)
def ls(p):
    def f():
        o = []; m = ''
        while True:
            x = get(S + p + (f'&marker={m}' if m else '')).decode(); k = [z for z in re.findall(r'<Key>([^<]+)</Key>', x) if z.endswith('.zip')]; o += k
            if '<IsTruncated>true' not in x: break
            m = re.findall(r'<Key>([^<]+)</Key>', x)[-1]
        return [len(o), o[:1], o[-1:], re.findall(r'<Prefix>([^<]+)</Prefix>', x)[:30] if not o else None]
    return f
for a in ('um/daily/', 'cm/daily/', 'um/daily/liquidationSnapshot/BTCUSDT/', 'um/daily/liquidationSnapshot/ETHUSDT/', 'cm/daily/liquidationSnapshot/BTCUSD_PERP/', 'um/daily/metrics/BTCUSDT/', 'um/daily/metrics/SOLUSDT/'): run('币安 ' + a, ls('data/futures/' + a))
def head(a):
    def f():
        k = out['币安 ' + a][2][0]; z = zipfile.ZipFile(io.BytesIO(get('https://data.binance.vision/' + k))); return [k] + z.open(z.namelist()[0]).read().decode().split('\n')[:4]
    return f
for a in ('um/daily/liquidationSnapshot/BTCUSDT/', 'cm/daily/liquidationSnapshot/BTCUSD_PERP/', 'um/daily/metrics/BTCUSDT/'): run('样例 ' + a, head(a))
def drb():
    o = []
    for h in ('https://history.deribit.com', 'https://www.deribit.com'):
        for a in (1767200000000, 1798837200000):
            t = time.time(); j = json.loads(get(f'{h}/api/v2/public/get_last_trades_by_instrument_and_time?instrument_name=BTC-PERPETUAL&start_timestamp={a}&end_timestamp={a + 3600000}&count=1000&sorting=asc'))['result']; T = j['trades']; o.append([h[8:15], a, len(T), j['has_more'], (T[-1]['timestamp'] - T[0]['timestamp'])/1000 if T else None, sum('liquidation' in x for x in T), round(time.time() - t, 2), [x for x in T if 'liquidation' in x][:1]])
    return o
run('Deribit 成交', drb)
run('OKX 清算', lambda: (lambda j: [len(j), sum(len(x['details']) for x in j), str(j)[:300]])(json.loads(get('https://www.okx.com/api/v5/public/liquidation-orders?instType=SWAP&uly=BTC-USDT&state=filled&limit=100'))['data']))
run('Bybit 历史目录', lambda: re.findall(r'href="([^"]+)"', get('https://public.bybit.com/').decode())[:20])
json.dump(out, open('data/liq-probe.json', 'w'), ensure_ascii=False, indent=1)
