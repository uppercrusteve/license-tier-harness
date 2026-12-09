# 上游对照

## ChromeDevTools/chrome-devtools-mcp — license: unknown

**借鉴了什么**：只当触发样本用。它在当天采集结果里的 `license` 字段是 `unknown`，正好暴露「二元白名单判不出 unknown 该怎么办」。没有任何代码或文档结构被搬。

## ruvnet/ruflo — license: unknown

同上，另一个 `unknown` 样本。两条一起说明这不是个例，而是采集面的常态。

## nightshift `README.md` 硬规则 4

**借鉴了什么**：`MIT/Apache-2.0/BSD/ISC` 才许搬、`GPL` 或 `none` 只重写这个判据骨架。

**我们加的**：

| 维度 | 旧规则 | 本目录 |
|---|---|---|
| 分档 | 二元（许搬 / 只重写） | 三档，中间加 `isolate-copy` |
| 义务 | 无成文 | 每档固定义务清单，Apache 另加 NOTICE |
| 复合许可 | 不处理 | `OR` 取宽、`AND` 取严、支持括号 |
| 别名 | 不处理 | `GPLv3` 等统一折叠 |
| exception | 不处理 | 不升档，只提示 |
| 回归 | 靠人记 | 16 条夹具加权打分，低于阈值失败 |
| 未知态 | 混在 `none` 里 | 单列，追加「向作者确认」义务 |

## 许可边界

两条上游都是 `unknown`，按本目录自己的规则落 C 档：只重写思路、不复制代码、在本文写明来源。所以不需要带上游 LICENSE 文件。
