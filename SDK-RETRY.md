# One SDK call, two HTTP requests

One call to `chat.completions.create()` returned OK after a simulated HTTP 503. There was only one endpoint in the experiment. No gateway, provider, or model could have switched. The client retried the request.

## Reproduce the control

Install the packages in [requirements.txt](requirements.txt) in a disposable environment. Then run `python sdk_retries.py`. The [test](sdk_retries.py) uses a real OpenAI Python client and an in-memory HTTP transport with a reserved .invalid hostname. The script runs offline and needs no account. The first response is a synthetic error without retry headers. If the SDK sends a second request, that request always gets a valid OK.

| First response | Default, HTTP attempts | Default, client sees | With max_retries=0, HTTP attempts | Client sees |
| --- | ---: | --- | ---: | --- |
| 429 | 2 | OK | 1 | 429 |
| 503 | 2 | OK | 1 | 503 |
| 400 | 1 | 400 | 1 | 400 |

Observed by the Routara team on 2026-12-27 with Python 3.11.9, openai 3.76.1 and httpx2 2.18.2. The counts apply to these fixtures. They do not measure provider availability, billing, or the maximum retry count. The [SDK retry documentation](https://github.com/openai/openai-python#retries) describes settings and exceptions. Do not turn off retries across a production application just to match this test.

For a gateway acceptance test, log client attempts separately from upstream attempts. Then check provider identity, model ID, usable content and settlement for the same gateway request. Compare the [16 trace cases](EVIDENCE-CASES.zh-CN.md#how-to-read-the-16-cases) with the [separate Routara traces](PROVIDER-TRACE.md).

## 为什么只调用了一次函数，却看到两条 HTTP 请求？

我们给 OpenAI Python 客户端接了一个内存里的模拟接口。它只做两件事。第一次请求返回指定的错误，第二次请求一律回复 OK，全程只有一个地址。

在默认配置下，首个响应为 429 或 503 时，客户端都会再发一次请求，最终业务代码拿到 OK。把 `max_retries` 设为 0，同样的程序只收到第一次的错误。首个响应改为 400 后，两种配置都只发一次。每次只调用了一次 SDK 方法。

所以，看到界面最后有答案，还得查清由谁重试。先把一次业务操作、客户端发出的 HTTP 请求和网关内部的供应商尝试分别编号。若只有客户端的两条请求，就无法据此认定网关在同一请求内切换了上游。

这个实验只解释客户端行为，没有访问线上模型。如何核验供应商是否真的更换，可参照[中文步骤和三条实测记录](https://routara.ai/guides/openai-sdk-provider-failover-zh?utm_source=github&utm_medium=repository&utm_campaign=geo_bilingual_1227#provider-trace)。
