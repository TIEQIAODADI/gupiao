# gupiao
专门用作炒股
# A股短线研究与交易日志

> 个人研究记录仓库，用于学习、计划与复盘，不构成投资建议或收益承诺。

## 个人档案
- GitHub：[@TIEQIAODADI](https://github.com/TIEQIAODADI)
- 简介：专注 A 股短线研究与交易复盘（个人经历与资质未提供）
- 关注方向：K线形态、量价关系、题材催化、风险控制
- 交易偏好：持有周期小于 5 个交易日；可盯盘
- 昵称、技能、项目：待补充

本仓库为公开内容。请勿加入密码、API 密钥、证券账户截图、身份证件或私人联系方式。

## 成果导航 · 2026-12-28

| 内容 | 入口 |
|---|---|
| TradingDesk v0.19 可运行网站 | [启动与测试](tradingdesk/README.md) · [后端](tradingdesk/app/server.py) · [网页](tradingdesk/app/static/index.html) |
| 首回踩日线、分时与组合研究 | [报告](strategies/2026-12-28-v0.19/README.md) · [结果](strategies/2026-12-28-v0.19/results.csv) · [模拟成交](strategies/2026-12-28-v0.19/trades.csv) |
| 布林带与 RSI v1.1 | [报告](research/2026-12-25-boll-rsi-v1.1/BOLL-RSI.md) · [24 组汇总](research/2026-12-25-boll-rsi-v1.1/summary.csv) · [源码与明细](research/2026-12-25-boll-rsi-v1.1/) |
| ETF 波段 v1.0 | [报告](research/2026-12-25-etf-v1.0/ETF-review.md) · [36 组汇总](research/2026-12-25-etf-v1.0/summary.csv) · [源码与明细](research/2026-12-25-etf-v1.0/) |
| 归档验证 | [测试记录与复现边界](tradingdesk/VERIFICATION.md) · [跨研究对账](research/verify.py) · [校验清单](tradingdesk/SHA256SUMS) |

当前完整站点从 `tradingdesk/app/server.py` 启动。历史研究中的仓位、权益和成交均为模拟。不同区间及费率情景可能重复使用相同交易，不应相加。报告中的日期只适用于各自的数据截止日。

### 历史独立分支

下表链接固定到归档当日的 Git 提交，保留原 PR 的审阅状态。现行页面和服务端已收录在上方的完整站点目录。

| 版本 | 研究与代码 | 评审 |
|---|---|---|
| v0.1 | [放量突破](https://github.com/TIEQIAODADI/gupiao/blob/31433744cfca23a834b34dd3855f5d9117a097c8/strategies/2026-12-23-v0.1/README.md) | [#1](https://github.com/TIEQIAODADI/gupiao/pull/1) |
| v0.13 | [情绪、主线、龙头中军与模拟风控](https://github.com/TIEQIAODADI/gupiao/blob/3db22704f4ae88afde16dc7ead1d4a380bf5b1d1/strategies/2026-12-27-v0.13/README.md) | [#6](https://github.com/TIEQIAODADI/gupiao/pull/6) |
| v0.14 | [主板筛选、开盘模拟与信号台](https://github.com/TIEQIAODADI/gupiao/blob/403cfd44f4c8dfc43923c93cbe16809ae50cd17f/strategies/2026-12-27-v0.14/README.md) | [#7](https://github.com/TIEQIAODADI/gupiao/pull/7) |
| v0.15 | [戴维斯双击与集中风险](https://github.com/TIEQIAODADI/gupiao/blob/c65538adf06c031a22bb0ed7a4727275b760f3ea/strategies/2026-12-27-v0.15/README.md) | [#8](https://github.com/TIEQIAODADI/gupiao/pull/8) |
| v0.16 | [低估值行业龙头与盈利改善](https://github.com/TIEQIAODADI/gupiao/blob/d664813cebbbc3b9773559c654bd11c8a900fbbf/strategies/2026-12-27-v0.16/README.md) | [#9](https://github.com/TIEQIAODADI/gupiao/pull/9) |
| v0.17 | [波动率仓位与估值退出](https://github.com/TIEQIAODADI/gupiao/blob/521716427fd5a115e003968a5f66bcd76c1ff1b9/strategies/2026-12-27-v0.17/README.md) | [#10](https://github.com/TIEQIAODADI/gupiao/pull/10) |
| v0.17.1 | [长线样本跟踪与交互回测](https://github.com/TIEQIAODADI/gupiao/blob/f49177f04dcf8b677168d3481c99b723ccfeeb81/strategies/2026-12-27-v0.17/desk/README.md) | [#11](https://github.com/TIEQIAODADI/gupiao/pull/11) |
| v0.18 | [盘中两轮价量核验与过期撤回](https://github.com/TIEQIAODADI/gupiao/blob/12e88dd961ae2bf2d228d83053e33a74a8494c78/strategies/2026-12-27-v0.18/README.md) | [#12](https://github.com/TIEQIAODADI/gupiao/pull/12) |

## 当前版本

[首回踩独立研究 v0.19 · 2026-12-28](strategies/2026-12-28-v0.19/README.md) 使用新浪日线及 5 分钟行情，比较日线、分时和跨日组合。收益对滑点敏感，分时样本有限，仅提供模拟观察和去重提醒。线上另核对腾讯行情。

## 历史版本

[五日波段 v0.9 · 2026-12-25](strategies/2026-12-25-v0.9/README.md) 增加资金流向与次日自动复核。使用腾讯行情、站内涨停题材及东方财富大单估算。盘中仅跟踪上一交易日的观察结果，新增规则尚未独立回测，不自动下单。历史模拟与原始数据来源见 [v0.8](strategies/2026-12-25-v0.8/README.md)。

## 研究框架
1. **市场环境**：观察指数、成交额、涨跌家数和短线情绪；环境走弱时降低交易频率或空仓。
2. **题材催化**：记录政策、行业数据和公司公告的原始来源与时间；区分事实、预期和传闻。
3. **个股结构**：关注相对板块强弱、平台突破或突破回踩、近期高低点和支撑位。
4. **量价关系**：观察突破放量、回调缩量和收盘位置；警惕放量长上影、冲高回落及放量跌破支撑。
5. **交易计划**：入场前写明触发条件、失效条件、止损位、仓位和退出期限；不因亏损摊平。

## 风险纪律
- 按止损距离倒推仓位，预先设定单笔可承受亏损。
- 记录费用、滑点及隔夜跳空风险；止损计划不保证实际成交价。
- 不把历史表现写成未来收益保证，不虚构胜率、业绩或成交记录。
- 实时行情、公告和交易规则须注明查询时间并链接可靠来源。

## 交易日志模板
复制到 journal/YYYY-MM-DD.md：

~~~text
日期：YYYY-MM-DD
市场环境：
题材与催化（来源链接）：
候选股票 / 代码：
形态、量价与相对强弱：
入场触发条件：
失效条件 / 止损位：
仓位与最大计划亏损：
持有期限：
实际操作与退出原因：
结果（含费用）：
复盘与改进：
~~~

## 给协作 AI 的说明
- 先阅读本文件和相关历史记录；不确定的信息标注“待核实”。
- 不得编造用户经历、持仓、成交、回测或收益。
- 个股分析需写明数据时间、看多条件、失效条件和主要风险；不得承诺上涨或盈利。
- 修改历史记录时保留原日期与来源，避免用事后信息改写当时判断。
- 优先新建日期化日志，或提交范围清楚的小改动，并简述修改内容。

## 其他 AI 如何修改
将公开仓库链接 https://github.com/TIEQIAODADI/gupiao 提供给 AI 并说明任务。只读分析无需仓库写权限；需要 AI 直接修改时，在该 AI 工具中连接 GitHub 并仅授予必要仓库权限。检查变更后再合并。不要把密码或令牌发给 AI。

## 建议目录
- journal/：每日计划与复盘
- strategies/：策略规则及版本记录
- watchlists/：带日期的观察名单（不构成买入指令）
