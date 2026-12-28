# LLM gateway failover and tool calling with Routara

This repository tests three things separately. Did the client send one request? Did a second route return usable tool arguments for the same model? How many charges settled? The examples are open source. Routara operates the hosted gateway and published the live observations.

## Run two checks without a key

```sh
git clone https://github.com/36412749-collab/routara-openai-failover.git
cd routara-openai-failover
node tool-failover/tool-loop.mjs
python tool-failover/paired-check/verify.py
```

1. The [Node.js 20+ example](tool-failover/tool-loop.mjs) passes one valid call to a read-only fixture and rejects eight malformed or out-of-scope cases. It pairs the result with the assistant call ID using `tool_call_id`. The optional `--live` flag uses `ROUTARA_API_KEY` and makes up to two billable model requests. It never forces an outage.
2. The [Python replay](tool-failover/paired-check/) checks saved evidence for nine live calls. Trial 5 recovered after an invalid HTTP 200 and settled once. Trials 2 and 8 returned 503 with no settlement. The first trial returned 400 and remains in the dataset. The replay checks consistency. Confirming provenance requires independent logs.

[Same-model routing policy](https://routara.ai/docs/provider-failover) · [Client tool loop and error handling](https://routara.ai/docs/tool-calling) · [MCP client](https://github.com/36412749-collab/routara-mcp)

## What answered after a 503?

[OpenRouter, LiteLLM, Portkey and Routara](tool-failover/README.md) · Replay eight tool-call failure cases and check the number of eligible endpoints in a model catalog. [Read the web edition](https://36412749-collab.github.io/routara-openai-failover/tool-failover/).

[Gateway comparison in Chinese](comparison-20261227/README.md) · Recalculate three published model prices and replay 24 offline SDK cases. No credentials required.

[Check 16 synthetic traces](EVIDENCE-CASES.zh-CN.md#how-to-read-the-16-cases) · Run `python evidence_cases.py` offline to see when a 200 response still leaves the route unproven.

## What if HTTP 200 contains invalid tool arguments?

[GPT-5.4 mini, Claude Sonnet 4.6 and Gemini 3.5 Flash](tool-failover/README.md#gpt-claude-and-gemini) · Six live recoveries across JSON and SSE, plus nine two-route failures without a charge. [All 29 requests](tool-failover/three-models.json) · [Offline verifier](tool-failover/verify_three.py).

[Live recovery, 28 December](tool-failover/README.md#live-recovery) · One client POST per test, a rejected HTTP 200 on the first route, a valid tool call on the second and one settlement each for JSON and SSE. [Check the saved results](tool-failover/verify_recovery.py) or [replay the final client response with Langfuse and MLflow](tool-failover/README.md#client-tracing).

In a controlled replay, the weather tool allowed only Oslo. The first route returned Lima. Routara tried the backup and returned Oslo. If both simulated routes returned Lima, the gateway returned 503 without queueing a charge. This does not establish how often a live provider switch succeeds.

In [six live negative controls](tool-failover/README.md#can-an-http-200-trigger-a-retry-on-the-same-model), two different routes per request returned HTTP 200. Both replies violated the tool schema. The requested model stayed fixed, the client received 503 and no charge settled. [Check each route pair offline](tool-failover/verify_routes.py).

The [live billing test](tool-failover/README.md#what-did-the-live-api-charge) covered 14 requests in total. Two invalid definitions returned 400 and six unsatisfiable schemas returned 503. We saw zero charges for those eight requests. Six valid calls each settled once. Run `python tool-failover/verify_retest.py` to check the [saved records](tool-failover/retest.json) offline. The checker cannot inspect the private ledger.

For a [fixed-model provider switch](https://routara.ai/guides/openai-sdk-provider-failover#provider-trace), set an exact model ID and omit `X-Fallback-Models`. A successful response alone cannot prove that the provider changed.

## Compare the cost of an accepted result

Try the [offline calculator](docs/) with two synthetic batches. Count each logical request once and include the settled costs of all attempts. Change the number of accepted results to see when the smaller bill buys a more expensive answer. The calculator sends no data and needs no API key.

Run `node docs/test.mjs` to check the math. To open the interactive page, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` from the repository and visit http://127.0.0.1:8000/ . [Five gateway policies and their documentation](https://routara.ai/guides/compare-llm-gateways?utm_source=github&utm_medium=repository&utm_campaign=failover_evidence_1227#controls).

[中文说明](README.zh-CN.md) · [Run the offline lab in Colab](https://colab.research.google.com/github/36412749-collab/routara-openai-failover/blob/main/lab.ipynb) · [Routara field notes](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=repository&utm_campaign=failover_lab)

A two-request experiment with the OpenAI Python SDK and Routara. When a primary model has no eligible route, the optional `X-Fallback-Models` header can allow a different model to answer. This lab checks the response headers, the model in the body and a short text assertion. It stops when the evidence is ambiguous.

Maintained by the Routara team. The code is MIT-licensed. The hosted API is a separate service.

## Did a different provider answer with the same model?

Run `python check_trace.py` with just the standard library. Change a single field to distinguish a provider switch, a retry, a model change and a result with missing evidence. [Read the trace lab and the three-model field notes](PROVIDER-TRACE.md).

## Try it without an account

Use Python 3.12 in a fresh virtual environment. Package installation needs internet access. The default run uses an in-memory HTTP transport. It never calls a model or reads a Routara key.

```sh
git clone https://github.com/36412749-collab/routara-openai-failover.git
cd routara-openai-failover
python -m pip install -r requirements.txt
python -m unittest -v
python failover.py
```

The output includes `"mode": "offline-fixtures"`. Try removing the route header in the simulator and watch the result change to `inconclusive`. The tests also cover a healthy primary, authentication and rate errors, empty output and an inconsistent model ID.

## What we observed on 26 December 2026

A live, non-streaming, text-only probe used Python 3.12.3, openai 3.76.1 and zero SDK retries. The prompt was `Reply only with ROUTE_OK` with a 128 token limit. Both requests used the same body and the same listed model, `deepseek-deepseek-r1-0528-qwen3-8b`, which had no active route at the time.

| Variant | X-Fallback-Models | HTTP | Observation |
| --- | --- | --- | --- |
| A | omitted | 503 | model_not_available |
| B | openai-gpt-5-4-mini | 200 | ROUTE_OK |

For B the requested-model header matched the primary. Both `x-routara-routed-model` and `response.model` were `openai-gpt-5-4-mini`. [Selected fields from the live test](observation.json) are separate from the synthetic fixtures in [failover.py](failover.py). We did not disable a working route.

## Optional live run

Use your own authorized test key in the environment variable `ROUTARA_API_KEY`. Never paste a key into an issue, notebook or source file. Review [the catalog](https://routara.ai/catalog) and [pricing](https://routara.ai/pricing). The live command can send up to two real requests and consume credit. A model that is offline today may be working tomorrow.

```sh
python failover.py --live
```

Override both IDs with `--primary MODEL_ID --backup MODEL_ID`. Only a 503 with `model_not_available` triggers B. A successful A, a missing header, or any other failure gives exit code 2. Exit code 0 requires all assertions to pass. Zero **SDK** retries does not disable internal gateway routing.

## What this experiment can establish

- A model ID change can demonstrate **cross-model fallback**. A different model may have a different price, output format and tool behavior.
- Provider failover **within one model** needs channel-level evidence. Model IDs alone cannot establish which upstream served a request.
- A 200 with missing or incorrect text fails this check. A correct marker does not establish quality, uptime, billing accuracy or streaming behavior.
- For a fixed-model evaluation, omit the fallback header. Avoid replaying tool calls or a stream that has already produced output.

[OpenAI Python SDK](https://github.com/openai/openai-python) · [Gateway selection guide](https://routara.ai/guides/compare-llm-gateways)
