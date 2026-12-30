"""用 Kronos(github.com/shiyu-coder/Kronos,MIT,固定版本)对一个币滚动预测未来1/4/24小时。带缓存的推理,先和原版逐项核对。
在没有写权限、没有密钥的任务里跑;只输出数字。 用法: python run.py <Kronos目录> <币> <small|base> <间隔小时>"""
import sys, io, csv, time, zipfile, math, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, torch, torch.nn.functional as F
KD, COIN, SZ, STEP = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); sys.path.insert(0, KD); U = dt.timezone.utc; CTX, PL, NS = 400, 24, 10; HZ = (1, 4, 24)
from model import Kronos, KronosTokenizer                       # noqa: E402
from model.kronos import auto_regressive_inference, sample_from_logits   # noqa: E402
def rot(x, pos, inv): f = torch.einsum('i,j->ij', pos.type_as(inv), inv); e = torch.cat((f, f), -1); a, b = x.chunk(2, -1); return x*e.cos() + torch.cat((-b, a), -1)*e.sin()
def blocks(layers, x, cache, pos):
    """逐层前向;cache 里存旋转后的 k、v。x 可以一次多个位置"""
    B, n, D = x.shape; new = []; p = torch.arange(pos, pos + n); mask = None if n == 1 else torch.ones(n, pos + n, dtype=torch.bool).tril(pos)
    for i, l in enumerate(layers):
        a = l.self_attn; h = l.norm1(x); f = lambda m: m(h).view(B, n, a.n_heads, a.head_dim).transpose(1, 2); q, k, v = rot(f(a.q_proj), p, a.rotary.inv_freq), rot(f(a.k_proj), p, a.rotary.inv_freq), f(a.v_proj)
        if cache: k, v = torch.cat((cache[i][0], k), 2), torch.cat((cache[i][1], v), 2)
        new.append((k, v)); x = x + a.out_proj(F.scaled_dot_product_attention(q, k, v, attn_mask=mask).transpose(1, 2).reshape(B, n, D)); x = x + l.ffn(l.norm2(x))
    return x, new
rp = lambda c, s: [(k.repeat_interleave(s, 0), v.repeat_interleave(s, 0)) for k, v in c]
@torch.inference_mode()
def gen(tok, m, x, xs, ys, pl, ns, top_k=0, top_p=.9):
    """返回 (批, 样本, pl, 6) 的标准化预测;和原版相同的采样规则,但保留每条路径"""
    B, L, _ = x.shape; s1, s2 = tok.encode(x, half=True); hid, c = blocks(m.transformer, m.embedding([s1, s2]) + m.time_emb(xs), None, 0); hid = m.norm(hid); d = m.dep_layer; ca = d.cross_attn
    kv = lambda h: tuple(p(h).view(h.shape[0], h.shape[1], ca.n_heads, ca.head_dim).transpose(1, 2) for p in (ca.k_proj, ca.v_proj)); K, V = kv(hid); K, V = K.repeat_interleave(ns, 0), V.repeat_interleave(ns, 0); c = rp(c, ns); h = hid[:, -1:].repeat_interleave(ns, 0); yt = m.time_emb(ys).repeat_interleave(ns, 0); g1, g2 = [], []
    for i in range(pl):
        a = sample_from_logits(m.head(h)[:, -1].clone(), 1.0, top_k, top_p); q = ca.q_proj(m.embedding.emb_s1(a)).view(B*ns, 1, ca.n_heads, ca.head_dim).transpose(1, 2); z = d.norm(h + ca.out_proj(F.scaled_dot_product_attention(q, K, V).transpose(1, 2).reshape(B*ns, 1, -1))); b = sample_from_logits(m.head.cond_forward(z)[:, -1].clone(), 1.0, top_k, top_p); g1.append(a); g2.append(b)
        if i < pl - 1: h, c = blocks(m.transformer, m.embedding([a, b]) + yt[:, i:i + 1], c, L + i); h = m.norm(h); k, v = kv(h); K, V = torch.cat((K, k), 2), torch.cat((V, v), 2)
    e = lambda p, q: tok.post_quant_embed(tok.indices_to_bits([p, q], half=True)); _, dc = blocks(tok.decoder, e(s1, s2), None, 0); o, _ = blocks(tok.decoder, e(torch.cat(g1, 1), torch.cat(g2, 1)), rp(dc, ns), L); return tok.head(o).view(B, ns, pl, -1)
def stamps(t): x = pd.to_datetime(pd.Series(t.ravel()), unit='s').dt; return np.stack([x.minute, x.hour, x.weekday, x.day, x.month], 1).reshape(*t.shape, 5).astype('f4')
def check(tok, m, x, xs, ys, n=6):
    a = auto_regressive_inference(tok, m, x, xs, ys[:, :n], 512, n, 5, 1.0, 1, 1.0, 1)[:, -n:]; b = gen(tok, m, x, xs, ys[:, :n], n, 1, 1, 1.0)[:, 0].numpy(); e = float(np.abs(a - b).max()); print('和原版最大差', e, flush=True); assert e < 2e-3, e
def get(u):
    for n in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3*n)
        except Exception: time.sleep(2 + 3*n)
def load():
    now = dt.datetime.now(U); b = 'https://data.binance.vision/data/spot'; u = [f'{b}/monthly/klines/{COIN}USDT/1h/{COIN}USDT-1h-{y}-{m:02d}.zip' for y in range(2024, now.year + 1) for m in range(1, 13) if (2024, 5) <= (y, m) < (now.year, now.month)] + [f'{b}/daily/klines/{COIN}USDT/1h/{COIN}USDT-1h-{now.year}-{now.month:02d}-{d:02d}.zip' for d in range(1, now.day)]; R = []
    with ThreadPoolExecutor(8) as p:
        for x in p.map(get, u):
            if x: z = zipfile.ZipFile(io.BytesIO(x)); R += [[float(v) for v in r[:8]] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
    a = np.array(R); t = np.where(a[:, 0] < 1e14, a[:, 0]//1000, a[:, 0]//10**6).astype(np.int64); return t, a[:, [1, 2, 3, 4, 5, 7]]
if __name__ == '__main__':
    torch.set_grad_enabled(False); torch.manual_seed(1)
    if SZ == 'test':                                            # 本地自检:随机权重,小尺寸
        g = np.random.default_rng(0); n = 700; p = np.exp(np.cumsum(g.normal(0, .006, n)))*100; t = 1722470400 + np.arange(n)*3600; o = np.r_[100, p[:-1]]; v = g.lognormal(3, 1, n); A = np.stack([o, np.maximum(o, p)*1.002, np.minimum(o, p)*.998, p, v, v*p], 1); tok = KronosTokenizer(6, 256, 4, 512, 4, 4, 0, 0, 0, 10, 10, .05, 1., 1.1, .05, 4); m = Kronos(10, 10, 8, 512, 8, 1024, 0, 0, 0, 0, True)
    else: tok = KronosTokenizer.from_pretrained('NeoQuasar/Kronos-Tokenizer-base', revision='0e0117387f39004a9016484a186a908917e22426'); m = Kronos.from_pretrained(f'NeoQuasar/Kronos-{SZ}', **({'revision': '901c26c1332695a2a8f243eb2f37243a37bea320'} if SZ == 'small' else {})); t, A = load(); print(COIN, len(t), '根', flush=True)
    tok.eval(); m.eval(); s0 = int(dt.datetime(2024, 7, 1, tzinfo=U).timestamp()); I = [i for i in range(CTX, len(t) - PL + 1) if (SZ == 'test' or t[i] >= s0) and (t[i]//3600) % STEP == 0 and t[i + PL - 1] - t[i - CTX] == (CTX + PL - 1)*3600]; out = []; T0 = time.time(); BS = 16
    for a in range(0, len(I), BS):
        J = np.array(I[a:a + BS]); X = np.stack([A[i - CTX:i] for i in J]); mu, sd = X.mean(1, keepdims=True), X.std(1, keepdims=True) + 1e-5; x = torch.from_numpy(np.clip((X - mu)/sd, -5, 5).astype('f4')); xs = torch.from_numpy(stamps(np.stack([t[i - CTX:i] for i in J]))); ys = torch.from_numpy(stamps(np.stack([t[i:i + PL] for i in J])))
        if a == 0: check(tok, m, x[:3], xs[:3], ys[:3])
        P = gen(tok, m, x, xs, ys, PL, NS).numpy()*sd[:, None] + mu[:, None]; last = A[J - 1, 3][:, None]; C = P[..., 3]/last[:, :, None]
        for b, i in enumerate(J):
            r = [t[i]]
            for h in HZ: c = np.log(np.maximum(C[b, :, h - 1], 1e-3)); hi, lo = np.maximum(P[b, :, :h, 1], P[b, :, :h, 3]).max(1), np.minimum(P[b, :, :h, 2], P[b, :, :h, 3]).min(1); r += [c.mean(), c.std(), (c > 0).mean(), np.log(np.maximum(hi, 1e-9)/np.maximum(lo, 1e-9)).mean(), math.log(A[i + h - 1, 3]/A[i, 0]), math.log(A[i:i + h, 1].max()/A[i:i + h, 2].min())]
            for w in (4, 24, 168): r += [math.log(A[i - 1, 3]/A[i - w, 0]), np.log(A[i - w:i, 1]/A[i - w:i, 2]).mean()]
            out.append(r)
        if a//BS % 20 == 0: print(a + len(J), '/', len(I), round(time.time() - T0), '秒', flush=True)
        if SZ == 'test' and a >= 32: break
    np.save(f'out-{COIN}-{SZ}.npy', np.array(out)); print('完成', len(out), round(time.time() - T0), '秒')
