# 收到 503 后，究竟是哪个模型回答了请求？

[三款模型的公开目录价和 24 组 SDK 故障实验](comparison-20261227/README.md) · 比较四种网关策略，区分客户端重试、供应商切换和跨模型回退。

[上游先报 429 或 503，怎样证明网关换了供应商？](EVIDENCE-CASES.zh-CN.md) 在本地运行 16 组对照，区分同模型切换、同供应商重试和结算证据不足。

## 成功一次的实际成本

[本地计算器和测试](docs/)可以比较两种故障切换策略下每份可用回答的费用。示例用虚构批次演算。运行 `node docs/test.mjs` 验证边界条件，或在仓库目录运行 `python -m http.server 8000 --bind 127.0.0.1 --directory docs` 后打开 http://127.0.0.1:8000/ 。页面在本机计算，无须密钥。[五种网关切换策略与资料来源](https://routara.ai/guides/compare-llm-gateways?utm_source=github&utm_medium=repository&utm_campaign=failover_evidence_1227#controls)。

这是 Routara 团队公开的 OpenAI Python SDK 对照实验。我们固定请求体，关闭 SDK 自动重试，只改变是否提供备用模型。测试脚本同时核对状态码、响应头、正文模型名和预期文本。

[英文说明](README.md) · [在 Colab 运行离线实验](https://colab.research.google.com/github/36412749-collab/routara-openai-failover/blob/main/lab.ipynb) · [官网实测记录](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=repository&utm_campaign=failover_lab)

## 模型名没变，能知道供应商是否切换了吗？

在仓库根目录运行 `python check_trace.py`，只用标准库。示例按一次请求的两次路由尝试和一条结算记录，区分换供应商、同供应商重试、换模型和证据不足。把两次尝试的请求编号改成不同值，结果应为 `inconclusive`。示例数据由本地构造，线上三模型观察单独列出。[查看验证步骤与实测](PROVIDER-TRACE.md) · [Routara 技术指南](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=repository&utm_campaign=provider_trace#provider-trace)

[逐个修改字段，核对四个反例](https://hackmd.io/@routara/r1D_3lTbQg) · [打开交互实验](https://codepen.io/editor/routara/pen/01a2b17e-135e-7285-93ac-5c8d078459cb) · [在 Colab 运行同模型实验](https://colab.research.google.com/github/36412749-collab/routara-openai-failover/blob/main/provider-trace.ipynb)

## 离线试一次

建议在 Python 3.12 虚拟环境内运行。安装依赖需要联网。默认模式在内存中模拟 HTTP 响应，不需要账号或密钥，不会向模型发请求。

```sh
git clone https://github.com/36412749-collab/routara-openai-failover.git
cd routara-openai-failover
python -m pip install -r requirements.txt
python -m unittest -v
python failover.py
```

输出中的 `offline-fixtures` 表明这是模拟数据。可尝试删除模拟响应的路由头，看看结论如何变成证据不足。

## 线上实测

2026 年 12 月 26 日，Python 3.12.3、openai 3.76.1。首选模型 `deepseek-deepseek-r1-0528-qwen3-8b` 当时在目录中，但没有可用线路。我们没有关停线上通道。

| 请求 | 设置 | 结果 |
| --- | --- | --- |
| A | 只指定首选模型 | HTTP 503，model_not_available |
| B | 增加 X-Fallback-Models，允许 openai-gpt-5-4-mini | HTTP 200，ROUTE_OK |

B 的请求模型头对应原模型，实际路由头和正文中的模型都对应备用模型。详见[实测字段摘录](observation.json)。此例验证的是跨模型回退。同一模型内部更换供应商需要通道级证据。本次没有测试流式中断、工具执行、计费或长期可用率。

## 按需连接真实 API

先核对[当前模型](https://routara.ai/catalog)和[价格](https://routara.ai/pricing)。只在自己的环境变量中设置 ROUTARA_API_KEY。使用 `python failover.py --live` 最多会发起两次真实请求，可能产生费用。可以用 `--primary` 和 `--backup` 指定模型。可用性随时会变，不要为了复现关停服务。

只有 A 返回 HTTP 503 且错误码是 model_not_available 才会发起 B。如果首选模型已恢复、文本为空或实际模型不符，脚本返回退出码 2，表示未能验证回退。只有满足全部条件时才返回 0。做固定模型评测时，请省略备用模型头。
