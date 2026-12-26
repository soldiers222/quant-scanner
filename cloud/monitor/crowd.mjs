// 散户多空比(币安合约公开日文件,约晚一天):过去30天的标准分。只给影子账3用。口径与 cloud/ext/review2.py 的 zs(LS,720) 一致。
import zlib from 'node:zlib';
const D = 86400, HR = 3600;
export function unzip(b) {                            // 只取压缩包里第一个文件
  let e = b.length - 22; while (e >= 0 && b.readUInt32LE(e) !== 0x06054b50) e--; if (e < 0) throw new Error('不是压缩包'); const c = b.readUInt32LE(e + 16), m = b.readUInt16LE(c + 10), n = b.readUInt32LE(c + 20), h = b.readUInt32LE(c + 42), s = h + 30 + b.readUInt16LE(h + 26) + b.readUInt16LE(h + 28), x = b.subarray(s, s + n);
  return (m === 8 ? zlib.inflateRawSync(x) : x).toString();
}
export function hourly(csv, out = new Map()) {        // 整点那行 → { 整点秒: ln(多空比) }
  const [hd, ...R] = csv.trim().split(/\r?\n/), H = hd.split(','), a = H.indexOf('create_time'), b = H.indexOf('count_long_short_ratio'); if (a < 0 || b < 0) throw new Error('列名变了');
  for (const r of R) { const x = r.split(','), w = x[a]; if (w?.slice(14, 16) !== '00') continue; const v = +x[b]; if (v > 0) out.set(Date.parse(w.slice(0, 10) + 'T' + w.slice(11, 13) + ':00:00Z') / 1000, Math.log(v)); } return out;
}
export function zscore(m, t, maxLag = 49) {           // t 之前最近一个有数的整点,往回720小时;太旧或缺太多返回 null
  const z0 = Math.floor(t / HR) * HR; let e = z0; while (!m.has(e) && z0 - e <= maxLag * HR) e -= HR; if (!m.has(e) || z0 - e > maxLag * HR) return null;
  let s = 0, q = 0, n = 0; for (let k = 0; k < 720; k++) { const v = m.get(e - k * HR); if (v != null) { s += v; q += v * v; n++; } } if (n / 720 <= 0.9) return null; const mu = s / 720; return { z: (m.get(e) - mu) / Math.sqrt(Math.max(q / 720 - mu * mu, 1e-12)), asof: e };
}
const cache = new Map();
export async function crowd(coins, t, base = 'https://data.binance.vision') {   // t: 调仓那天的UTC 0点
  const day = Math.floor(t / D), jobs = [], M = Object.fromEntries(coins.map((c) => [c, new Map()])); for (const k of cache.keys()) if (+k.split(':')[1] < day - 36) cache.delete(k);
  for (const c of coins) for (let d = day - 33; d < day; d++) jobs.push([c, d]); let bad = 0;
  await Promise.all(Array.from({ length: 16 }, async () => { for (let j; (j = jobs.pop());) { const [c, d] = j, k = `${c}:${d}`; let h = cache.get(k); if (!h) for (let n = 0; n < 2 && !h; n++) try {
    const r = await fetch(`${base}/data/futures/um/daily/metrics/${c}USDT/${c}USDT-metrics-${new Date(d * D * 1000).toISOString().slice(0, 10)}.zip`, { signal: AbortSignal.timeout(12000) }); if (r.status === 404) break; if (!r.ok) throw new Error(`HTTP ${r.status}`); h = hourly(unzip(Buffer.from(await r.arrayBuffer()))); cache.set(k, h);
  } catch { if (n) bad++; } if (h) for (const [a, v] of h) if (a <= t) M[c].set(a, v); } }));
  const out = {}; let asof = 0; for (const c of coins) { const r = zscore(M[c], t); if (r) { out[c] = +r.z.toFixed(3); asof = Math.max(asof, r.asof); } } if (Object.keys(out).length < coins.length / 2) throw new Error(`只有 ${Object.keys(out).length} 个币有数据,失败 ${bad} 个文件`); return { z: out, asof };
}
