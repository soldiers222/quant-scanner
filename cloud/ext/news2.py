"""CrudeBERT 实测(只允许张量类型的安全加载)+ 关键词规则对比 + 油价动了而 BTC 还没动时的历史表现。只读,写 data/oil-bert.json。"""
import sys, os, json, re, pickle, types, subprocess; H_ = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(H_, 'news.py')).read(); exec(s[:s.index("sec('1 GDELT")].replace('data/oil-news.json', 'data/oil-bert.json')); i = s.index('# ---- CrudeBERT'); exec(s[i:s.index('def bert():')])
OK = {('collections', 'OrderedDict'), ('torch._utils', '_rebuild_tensor_v2'), ('torch._utils', '_rebuild_parameter'), ('torch', 'FloatStorage'), ('torch', 'LongStorage')}
class RU(pickle._Unpickler if False else pickle.Unpickler):
    def find_class(self, m, n):
        if (m, n) not in OK: raise pickle.UnpicklingError(f'不允许的类型 {m}.{n}')
        return super().find_class(m, n)
pm = types.ModuleType('safe_pickle'); pm.Unpickler = RU; pm.load = lambda f, **k: RU(f, **k).load(); pm.loads = lambda b, **k: RU(io.BytesIO(b), **k).load(); pm.UnpicklingError = pickle.UnpicklingError; pm.__dict__.setdefault('HIGHEST_PROTOCOL', pickle.HIGHEST_PROTOCOL)
M = {}
def bert():
    import torch; from transformers import AutoTokenizer, BertConfig, BertForSequenceClassification; from huggingface_hub import hf_hub_download; o = {}; tk = AutoTokenizer.from_pretrained('bert-base-uncased'); H = UPH + DNH + OTH; lab = np.array([1]*len(UPH) + [-1]*len(DNH) + [0]*len(OTH))
    for nm, rep in (('CrudeBERT', 'Captain-1337/CrudeBERT'), ('FinBERT', 'ProsusAI/finbert')):
        c = json.load(open(hf_hub_download(rep, 'config.json'))); m = BertForSequenceClassification(BertConfig(**{k: v for k, v in c.items() if k not in ('id2label', 'label2id', 'architectures', 'transformers_version', 'torch_dtype', 'dtype')}, num_labels=3)); f = hf_hub_download(rep, 'pytorch_model.bin')
        try: sd = torch.load(f, map_location='cpu', weights_only=True)
        except Exception: sd = torch.load(f, map_location='cpu', weights_only=False, pickle_module=pm)
        miss = m.load_state_dict(sd, strict=False); m.eval()
        def sc(T, m=m):
            o = []
            with torch.no_grad():
                for j in range(0, len(T), 64): p = torch.softmax(m(**tk(T[j:j + 64], return_tensors='pt', padding=True, truncation=True, max_length=64)).logits, 1).numpy(); o.append(p[:, 0] - p[:, 1])
            return np.concatenate(o)
        t = time.time(); z = sc(H); M[nm] = sc; g = lambda a: r_(a.mean()*100, 0)
        o[nm] = {'缺的权重': [k for k in miss.missing_keys if 'position_ids' not in k][:5], '涨类判对%': g(z[lab == 1] > .3), '跌类判对%': g(z[lab == -1] < -.3), '无关类误报%': g(np.abs(z[lab == 0]) > .3), '毫秒/条': r_((time.time() - t)/len(H)*1000, 0), '每条分数': [[h, int(y), r_(x, 2)] for h, x, y in zip(H, z, lab)]}
    js = "import{classify}from'./cloud/monitor/macro.mjs';import fs from'node:fs';const a=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(a.map(classify)))"; k = json.loads(subprocess.run(['node', '--input-type=module', '-e', js], input=json.dumps(H), capture_output=True, text=True, check=True).stdout); v = np.array([{'升级': 1, '预警': 1, '减产': 1, '缓和': -1, '增产': -1}.get(x, 0) for x in k]); o['关键词规则'] = {'涨类判对%': r_((v[lab == 1] == 1).mean()*100, 0), '跌类判对%': r_((v[lab == -1] == -1).mean()*100, 0), '无关类误报%': r_((v[lab == 0] != 0).mean()*100, 0), '错的': [[h, a] for h, a, b, y in zip(H, k, v, lab) if b != y]}
    return o
sec('标题测试(50条自编标题)', bert)
def real():
    T = json.load(open('/tmp/titles.json')); H = [x['title'] for x in T]; js = "import{classify}from'./cloud/monitor/macro.mjs';import fs from'node:fs';const a=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(a.map(classify)))"; k = np.array(json.loads(subprocess.run(['node', '--input-type=module', '-e', js], input=json.dumps(H), capture_output=True, text=True, check=True, ).stdout), dtype=object); o = {'条数': len(H)}
    for nm, f in M.items(): z = f(H); o[nm] = {str(c): [int((k == c).sum()), '平均分', r_(z[k == c].mean(), 2), '判利多油%', r_((z[k == c] > .3).mean()*100, 0), '判利空油%', r_((z[k == c] < -.3).mean()*100, 0)] for c in ('升级', '预警', '缓和', '减产', '增产', None) if (k == c).sum() > 3}
    return o
sec('真实标题 最近20天', real)
def quiet():
    s = open(os.path.join(H_, 'oil.py')).read(); g = {'__name__': 'x', '__file__': 'oil'}; exec(s[:s.index("sec('A 油价预测'")].replace('data/oil.json', '/tmp/x.json'), g); exec(s[s.index('D = {}'):s.index("sec('B 分钟领先'")], g); a = s.index('def bn('); exec(s[a:s.index('def hl(')], g); g['minute'](); exec(s[s.index('def wk('):s.index('def event()')], g); x = g['D']['m']; lb = np.log(x['BTC'].ffill()); wk = g['wk']; o = {}
    for name in ('WTI', '布油'):
        for mins, k, fl in ((15, 4, 1), (15, 5, 1.5), (60, 4, 2.5)):
            E = g['shocks'](x[name], mins, k, fl)
            for lab, sg in (('急涨', 1), ('急跌', -1)):
                T = pd.DatetimeIndex([t for t, z in E if z == sg]); f = lambda T, a, b: lb.reindex(T + pd.Timedelta(minutes=b), method='ffill').values - lb.reindex(T + pd.Timedelta(minutes=a), method='ffill').values; m = f(T, -mins, 0)*sg; cut = .0015 if mins == 15 else .003
                for l2, q in (('BTC还没反应', m > -cut), ('BTC已反应', m <= -cut)): TT = T[q]; o[f'{name}{mins}分{lab} {k}倍 {l2}'] = {h: wk(TT, f(TT, 1, 1 + n)) for h, n in (('15分', 15), ('1时', 60), ('4时', 240), ('24时', 1440))} if len(TT) > 4 else len(TT)
    r = lb.diff(60); ro = np.log(x['布油']/x['布油'].shift(60))
    for l2, q in (('BTC1时跌1.5%且布油涨1%', (r < -.015) & (ro > .01)), ('BTC1时跌1.5%但布油没涨', (r < -.015) & (ro < .003))):
        T = []; last = None
        for t in x.index[q.values]:
            if last is None or (t - last).total_seconds() > 14400: T.append(t); last = t
        T = pd.DatetimeIndex(T); f = lambda a, b: lb.reindex(T + pd.Timedelta(minutes=b), method='ffill').values - lb.reindex(T + pd.Timedelta(minutes=a), method='ffill').values; o[l2] = {h: wk(T, f(1, 1 + n)) for h, n in (('1时', 60), ('4时', 240), ('24时', 1440))}
    return o
sec('油动BTC没动', quiet)
