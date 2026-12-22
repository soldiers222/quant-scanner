// 私密设置:放在 GitHub 加密设置 PRIVATE_CONFIG 里(一段 JSON),不进公开文件。
// 可放:watchlist、positions、levels(追加到 config.json 的 levels 后面)、monitor.priceAlerts、salt(任意随机字符串)。
import crypto from 'node:crypto';
export function readPrivate(env = process.env) {
  const s = (env.PRIVATE_CONFIG || '').trim(); if (!s) return {};
  try { const j = JSON.parse(s); if (j && typeof j === 'object' && !Array.isArray(j)) return j; } catch { /* 不输出原文 */ }
  console.log('::error::PRIVATE_CONFIG 不是有效的 JSON,私密设置没有生效'); return { bad: true };
}
// 公开文件里只留打乱后的记号,看不出对应哪个品种和价位
export const tag = (p, k) => 'p:' + crypto.createHmac('sha256', String(p.salt || 'x') + JSON.stringify(p)).update(k).digest('hex').slice(0, 12);
