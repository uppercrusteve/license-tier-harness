# license-tier-harness

一个许可是能直接搬代码、只能隔离着搬、还是只能重写——分三档，配一套能回归的夹具。

## 做什么

`tier.py` 把 license 字符串判成复用策略，`harness.py` 拿夹具给它打分。分档是策略，不是法律意见。

三档，义务各不相同：

| 档 | 策略 | 对应许可 | 义务 |
|---|---|---|---|
| A | `copy-ok`，可直接搬代码 | MIT / Apache-2.0 / BSD-2 / BSD-3 / ISC / 0BSD / Unlicense / CC0 / WTFPL | 留版权与许可全文、列出改动文件；Apache 另加保留 NOTICE |
| B | `isolate-copy`，搬但必须隔离成独立文件 | MPL-2.0 / EPL-2.0 / LGPL-2.1 / LGPL-3.0 / CPL-1.0 | 上游文件单独存放、公开对它的改动、留原许可 |
| C | `rewrite-only`，只重写思路 | GPL-2.0 / GPL-3.0 / AGPL-3.0 / SSPL / BUSL / OSL / **unknown** | 不复制代码、`upstream.md` 写清来源、发布前人工复核 |

`unknown`、空值、`none`、`NOASSERTION`、`See README` 全部落 C，并额外要求「向上游作者确认」。宁可多写一遍，也不留许可尾巴。

表达式按 SPDX 的语义化合：`A OR B` 取**最宽**的一支（择一即用），`A AND B` 取**最严**的一支（同时受约束），括号改变结合，`WITH exception` 不升档、只在 reason 里挂一条提示。别名会先归一：`GPLv3` / `GPL-3` / `GPL-3.0-or-later` 都收成 `gpl-3.0`。

## 怎么跑

单条判：

```bash
python tier.py "Apache-2.0"
python tier.py "MIT AND GPL-3.0" --json
```

退出码 A=0 / B=1 / C=2，可以直接拿来做 `||` 分支。

批量计划（给一份清单，出整体结论）：

```python
import tier
plan = tier.plan([{"repo": "owner/name", "license": "MPL-2.0"}])
print(plan["worst_tier"], plan["verdict"])
```

回归评测：

```bash
python harness.py
python harness.py --json --threshold 0.95
```

夹具里有 16 条，含 4 条复合表达式、2 条 WITH exception、3 条 unknown 变体。每条给两样分：档位判对、该档义务列全。分数是加权命中率，低于阈值（夹具自带 0.9）退出 1。

测试：

```bash
python -m unittest discover -s . -t .
```

28 条用例，覆盖归一化、每档边界、OR/AND/括号优先级、exception、unknown 兜底、计划的最坏档、CLI 退出码，以及打分器自身的满分解、错判扣分、阈值翻转、空夹具。

## 上游

两个触发源：`ChromeDevTools/chrome-devtools-mcp`（license 在采集结果里是 `unknown`）和 `ruvnet/ruflo`（同为 `unknown`），暴露的是「一条 whitelist 布尔判断不够用」。思路也参照本仓 `README.md` 硬规则 4 的三分法定性。对照见 `upstream.md`。

## 许可

本目录 MIT。引擎、夹具、打分规则全部自写，未搬任何上游代码，因此不带上游 LICENSE 文件。上游两条均为 `unknown`，按本目录自己的规则也只能落 C 档（只重写思路），正好自证。

## 原创

上游和旧规则只做到「MIT/Apache/BSD/ISC 之外一律重写」这个二元开关，我们往前走了三步：把中间地带拆出可隔离复用的 B 档、给每档配可核对的义务清单、再用 16 条夹具把整个判据锁进回归测试——判错一条立刻掉分。
