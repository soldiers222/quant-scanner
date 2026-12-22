# BTC 信号处理规则

版本:2026-12-22 v1。由「BTC信号下单」任务在每次被唤起时读取。
任务指令里的硬性上限优先于本文件;本文件只能更严,不能放宽。改动记录见 git 历史。

价格换算:1 点 × 1 张 = 0.0001 USDC。信号字段由 `cloud/monitor/engine.mjs` 计算。

## type = entry:开仓

逐条核对,任一不满足就不开仓,并说明是哪一条:

1. 当前时间早于 `expires`。
2. 用 portfolios_get 和 orders_list(OPEN)确认没有 BTC 仓位,也没有 BTC 挂单。有就不开新仓、不改动。
3. 用 products_candles 自己取 5m 和 1h(至少 25 根),重算 1h MA20 和 ATR(20),与信号方向和价格相符;现价距 MA20 不超过 1.2×ATR(`kind` 为"极端反向"除外)。
4. 按现价重算:止损距离 ≥ 1×ATR;到 `tp1` 的距离 ÷ 到 `stop` 的距离 ≥ 2(允许到 1.9);现价没有越过止损或止盈。
5. 张数 = min(信号 `size`, 3, floor(风险额 ÷ (|现价 − stopLimit| × 0.0001 + 0.0045)))。`tier` 为 big 时风险额 0.35;small 时 0.15 且最多 2 张。小于 1 就不做。
6. 每张保证金约 0.47,开仓后 USDC 可用保证金须 ≥ 1.0。
7. 用 orders_fills 查当日(北京时间 16:00 起算)BTC 已实现盈亏(含手续费):≥ +2.0 或 ≤ −2.0 当日不再开仓;最近一笔若是止损,1 小时内不开仓,之后第一笔最多 2 张。算不清就不开仓。

全部满足后按顺序执行:

1. 市价单开仓(不传 client_order_id 和 time_in_force)。
2. portfolios_get 确认成交。
3. 挂止损:stop_limit,reduce_only,GTC,MARK 触发,触发价 = `stop`,限价 = `stopLimit`。空单 BUY、stop_direction up;多单 SELL、stop_direction down。
4. 挂止盈:limit,reduce_only,post_only,GTC,价格 = `tp1`。
5. orders_get 核对两张单。止损确认没挂上,就立即用 reduce_only 市价单平仓并告诉用户。

## type = manage:管理仓位

只有真实 BTC 仓位的方向与信号一致、张数 ≤ 3、均价与信号 `entry` 相差 0.3% 以内,才视为本系统的仓位;否则不动并说明。

- 到1.5R:先挂新止损(触发价 = 实际均价,限价向不利方向留 150 点),核对后再撤旧止损。止损只能朝有利方向移动。
- 时间止损:reduce_only 市价单平仓,再撤掉剩余的 BTC 止损止盈单。
- 止盈、止损、保本离场:仓位已为 0 就撤掉残留的 BTC reduce_only 单;仓位还在就不要平仓,确认止损仍在并告诉用户。

## type = shock:急涨急跌

不开新仓、不追单。检查 BTC 仓位的止损是否还在,没有止损要立刻告诉用户;USDC 可用保证金 < 1.0 时提醒。一切正常就一句话结束。
