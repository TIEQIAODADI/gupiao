# TradingDesk v0.19 · 完整站点

2026-12-28，上海时间。行情来源为腾讯、新浪、东方财富和既有题材数据。研究信号和模拟跟踪分开展示。当前首回踩模型仅记录观察，不连接交易账户。

## 本地启动

在仓库根目录执行，建议 Python 3.12。自带当前服务端、静态网页、行业池和历史财报起始样本，无需 v0.18 安装底包。第一次启动默认使用用户目录下的模拟数据库。若要隔离已有数据，可指定一个不存在的测试文件路径。

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r tradingdesk/requirements.txt
export TRADINGDESK_PAPER_FILE="$HOME/.local/state/tradingdesk/local-v019.sqlite3"
python tradingdesk/app/server.py --host 127.0.0.1 --port 8765
```

浏览器打开 [本地工作台](http://127.0.0.1:8765/)。首次同步需要外部行情及时间核对。等待、休市或缺数据时不生成候选。内置交易日历适用区间为 2026-12-25 至 2027-12-31。超出范围应更新日历，保留暂停保护。

## 站点结构

- [server.py](app/server.py) 含日线筛选、次日复核、板块持续性、龙头与中军、两轮盘中核验、模拟风控、长线跟踪、财报查询、首回踩研究和站内消息。
- [index.html](app/static/index.html) 含完整布局、图表、研究结果、移动端显示和快照过期处理，不需要前端构建。
- [market.py](app/market.py) 提供共享行情接口。[notify.py](app/notify.py) 是兼容旧工具的通用推送组件。首回踩使用服务端内嵌的 rp_send。
- [首回踩独立研究](../strategies/2026-12-28-v0.19/README.md) 包含分离的规则、采集、回测和安装代码。原 install.py 供匹配的旧版副本增量升级，当前目录已包含其结果。

## 配置与运维

本地研究无需密码、推送地址或部署令牌。默认关闭外部推送和远端写入。需要自有配置时，复制 [空配置模板](app/config.example.json) 为本地 app/config.json。配置文件、备份、账户资料与个人账本均不放入 Git。

服务内置运维接口，只适合在受控环境部署。保持回环监听，由经过认证的反向代理对外提供访问。限制运维路由，勿直接向公网开放。现有工作流先读取目标源码、核对版本，在离线副本上运行测试，再写入已存在的目标文件，等待服务重启，核对源码和快照版本。发布 HTML 时同步调整页面版本。自动重启需部署环境的进程管理支持。此次归档未对运行中的服务执行写入或重启。

## 测试

以下命令从仓库根目录运行。测试使用临时数据库和模拟通知，不访问真实推送通道。不要加 Python 的 -O 参数。语法检查需要 Node.js。

```bash
python strategies/2026-12-28-v0.19/test_rules.py
python tradingdesk/tests/smoke.py
python research/verify.py
python -m pip install playwright
python -m playwright install chromium
python tradingdesk/tests/browser.py
```

如已安装 Chromium，可用 CHROMIUM_BIN 指定可执行路径。使用原有的私人行情存档时，可执行下列命令逐项验证、在临时目录重跑历史回测和回放，并核对两个结果文件。

```bash
python tradingdesk/tests/reproduce.py /path/to/Sina-Ashare-120-20261228.zip
```

参见 [核验记录](VERIFICATION.md)。公开目录不含第三方原始行情包、生产配置、实时快照或真实推送回执。
