# 上游先报 429 或 503，怎样证明网关换了供应商？

模型名相同、第二次返回 200，这两点放在一起，仍然不能证明网关完成了同模型切换。先看两次尝试是否来自同一笔客户端请求。再把上游身份、输出状态、返回内容和结算记录对在一起。

## 花一分钟做个反例

在这个仓库根目录执行下面两条命令。只需 Python 3.10 以上版本的标准库，运行时不联网，不用密钥。

```sh
python evidence_cases.py
python -m unittest -v test_trace
```

打开 [三条虚构的事件记录](trace-example.json)。同一个请求先到 A，A 在输出前返回 503，B 用原模型完成了有效回答。最后一条结算事件也指向 B。现在只修改第一条记录的一个字段，其他事件都保持原样。

| 修改 | 检查器输出 | 接下来要核实什么 |
| --- | --- | --- |
| 不改，或把 503 改为 429 | `provider_changed` | 本例的两次尝试属于同一请求，A 和 B 不同。还要确认 A、B 指向不同的供应商。 |
| 请求号换成另一个值 | `inconclusive` | 两次独立调用也能得到一错一对。先找到可关联的事件。 |
| 供应商改成 B | `same_provider_retry` | 只观察到同一供应商再次收到请求。 |
| 模型改成另一个 ID | `model_changed` | 已经改变模型。先确认业务是否允许。 |
| 首次输出已开始 | `unsafe_replay` | 重放可能造成重复输出，尤其要留意已执行的工具调用。 |

[16 组输入与预期输出](evidence_cases.py)还包括空回答未通过校验、错配结算、记录缺失和重复账单行。重复行可能源于重复采集，真实扣费要对照支付或余额流水。此处的事件只核对归属和条数，不校验金额。

## 换成真实请求时

1. 选定模型和验证文本，把 OpenAI Python SDK 的 `max_retries` 设为 0，关闭流式输出，不传备用模型列表。这样能减少客户端重试和主动换模型的干扰。
2. 只在可控测试环境模拟首条线路不可用。保留一条请求标识下的有序路由记录。两个线路别名也可能属于同一供应商。
3. 核对响应中的模型 ID 和实际内容，随后检查最终结算。没有服务端记录时，结论写“未证实”，并向服务方提供请求标识。勿公开密钥、原始提示或客户日志。

上面的 16 组是合成样例，不代表真实请求的成功率。网关能否重试取决于错误类型、是否已有输出、备用路由和配置。客户端限流、账户欠费等问题需要先查明原因。在 Routara 上，允许换模型时还可单独配置 `X-Fallback-Models`。

[中文 SDK 指南和三笔自测记录](https://routara.ai/guides/openai-sdk-provider-failover-zh?utm_source=github&utm_medium=repository&utm_campaign=geo_bilingual_1227#provider-trace) · [五种网关的路由策略与成本核算](https://routara.ai/guides/compare-llm-gateways-zh?utm_source=github&utm_medium=repository&utm_campaign=geo_bilingual_1227#cost)

## How to read the 16 cases

Run `python evidence_cases.py` for a JSON list of expected and observed classifications. A nonzero exit code means at least one expectation failed. Try `two_client_requests` first. The final answer and model are unchanged, but the two attempts no longer share a request ID. This makes the routing claim inconclusive.

These synthetic cases test the evidence checker, not a live gateway. A duplicate settlement row alone does not prove a double charge. Confirm the ledger and the provider identities before drawing a conclusion. For separate observations from Routara, see the [English lab notes](PROVIDER-TRACE.md).

Published by the Routara team.

[为什么只调用了一次函数，却看到两条 HTTP 请求？](SDK-RETRY.md) 用本地模拟接口排除 SDK 自动重试。
