import json, io, csv, zipfile, urllib.request, datetime as dt, numpy as np
from concurrent.futures import ThreadPoolExecutor
J=json.load(open('/tmp/js.json')); C=json.load(open('data/swing-model.json'))['coins']; mx=0;n=0
def get(u):
    try: return urllib.request.urlopen(u,timeout=30).read()
    except Exception: return None
for d,r in J.items():
    d=int(d)
    for c in C:
        x={}
        with ThreadPoolExecutor(12) as p: B=list(p.map(lambda q:get(f"https://data.binance.vision/data/futures/um/daily/metrics/{c}USDT/{c}USDT-metrics-{dt.date(1970,1,1)+dt.timedelta(q)}.zip"),range(d-33,d)))
        for b in B:
            if not b: continue
            z=zipfile.ZipFile(io.BytesIO(b))
            for w in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                if w['create_time'][14:16]=='00' and w['count_long_short_ratio'] and float(w['count_long_short_ratio'])>0:
                    k=int(dt.datetime.fromisoformat(w['create_time']).replace(tzinfo=dt.timezone.utc).timestamp()); 
                    if k<=d*86400: x[k]=np.log(float(w['count_long_short_ratio']))
        e=max(x); v=np.array([x.get(e-i*3600,0.) for i in range(720)]); z=(v[0]-v.mean())/v.std(); mx=max(mx,abs(z-r['z'][c])); n+=1
print('Python复算',n,'个,最大差',mx)
