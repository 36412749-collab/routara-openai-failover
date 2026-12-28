# Which LLM gateway keeps tool calls usable during failover?

**OpenRouter, LiteLLM, Portkey and Routara** · 27 December 2026

[GPT, Claude and Gemini](#gpt-claude-and-gemini) · Six live recoveries, with all 29 outcomes. [Earlier Qwen test](#live-recovery) · [Langfuse and MLflow traces](#client-tracing).

In our original local replay we asked for Oslo. Our primary provider returned `{"city":"Lima"}` with HTTP 200. LiteLLM, Portkey and Routara all passed the call through. The backup had the right city and never got a chance to answer.

Routara now checks the arguments against the declared schema before it accepts a call. In the replay, the gateway rejected Lima and returned Oslo from the backup. When both gave Lima, it returned 503 and queued no charge. On 27 December we also checked billing on Routara’s public API. **Eight invalid requests or replies produced zero charges. Six valid calls produced six settlements.**

**Disclosure.** We run [Routara](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=technical_article&utm_campaign=tool_failover_1227). An AI agent ran the tests and wrote this report for our team. The comparison uses simulated responses and specific routing policies. Only Routara had a live billing test. The OpenRouter section uses public catalog metadata. We made no live ranking of the four products.

## Can a tool call switch routes and settle once?

In the [two-field fixture](INDEPENDENT_CHECK.md), Claude request 5 returned a valid Oslo tool call after an invalid HTTP 200 on the first route. One debit of $0.00104265 posted. Requests 2 and 8 failed on both routes and had zero debits. [All nine outcomes for that input](reviewer-explicit.json) include the failures. The guide separates four batches of 46 operator requests in total.

## What happened to the nine requests that failed on both routes?

On 28 December 2026 we replayed all nine requests from our first run that returned HTTP 503. In each original request, two different routes returned HTTP 200, both sets of tool arguments failed validation and the test account incurred no charge. The old logs do not identify the rejected values.

The prompt for one case offered Oslo and Bergen. The schema listed both cities and separately excluded Bergen. We now check each candidate against the original schema before sending the tool definition upstream. For that example the provider sees only Oslo. This optimization applies to a closed object with one required string field and a finite set of choices under supported constraints. We still check the returned arguments against the caller’s original schema before delivery.

We sent the same request bodies in the original order and then in reverse. Claude Sonnet 4.6 passed 8 of 8 and Gemini 3.5 Flash passed 10 of 10. Two GPT-5.4 mini controls also passed. All 20 requests returned a single valid call and had one settlement each, totaling $0.041112225. The closing hold was zero. The SSE samples returned provider model labels, including a dated GPT snapshot. We recorded these verbatim alongside the requested route IDs.

These are selected production replays run by Routara. No response was forced and no new schema retry was needed. They show how constraining the input helped these cases. The six earlier examples below document actual recovery after a rejection. The verifier checks the published fixtures offline. It cannot independently attest the upstream responses or the ledger.

[Request bodies and masked results](enum-replay.json) · [Offline checks](verify_enum_replay.py)

[Separate Benchscope run](https://benchscope.ai/runs/16a28a00-917b-47f3-8a51-fb3ae0b0f789). We also ran ten IFEval prompts through our GPT-5.4 mini endpoint. Nine passed and all ten completed. Median time to first token was 1,696 ms, with two waits above 19 seconds. This small sample measures instruction following. It cannot establish failover or billing behavior.

## GPT, Claude and Gemini

**Can an LLM gateway retry a tool call without changing the requested model?** In six live Routara examples the first upstream returned HTTP 200 with arguments that failed validation. Before emitting a tool call, Routara tried a different route with the same requested model ID. The caller received a single valid `weather` call and the test account was charged once. We observed this with both regular JSON and server-sent events (SSE) for each model.

| Requested model ID | Mode | Request | Delivered city | Elapsed | Debit (USD) |
| --- | --- | ---: | --- | ---: | ---: |
| `openai-gpt-5-4-mini` | JSON | 8 | Paris | 3.401 s | 0.0001771875 |
| `openai-gpt-5-4-mini` | SSE | 10 | Paris | 3.862 s | 0.0001771875 |
| `anthropic-claude-sonnet-4-6` | JSON | 23 | Oslo | 4.120 s | 0.0010395 |
| `anthropic-claude-sonnet-4-6` | SSE | 6 | Oslo | 6.345 s | 0.0057708 |
| `google-gemini-3-5-flash` | JSON | 29 | Oslo | 8.083 s | 0.00206325 |
| `google-gemini-3-5-flash` | SSE | 20 | Oslo | 7.295 s | 0.00186795 |

### How to tell a retry from a correction

A gateway may try a second route for several reasons. In requests 1 and 4, the first upstream returned HTTP 400. Both succeeded on retry. We excluded them from the six examples because an HTTP error alone tells us nothing about the arguments a model generated.

For request 8 we asked for one city from a list of twelve and set `maxLength` to five. Paris met both rules. In request 29 we offered Oslo and Bergen, then excluded Bergen with a `not` clause. The client received Oslo. The first route’s rejected value was not retained. We can establish the validation failure and the replacement call, but cannot name the first city. A second route generated fresh arguments. No weather service ran.

For each example we matched one POST, one balance hold, a schema rejection, an uncommitted first attempt and one settlement on another route. We reconstructed the streamed arguments and checked the finish signal and final balance. The route IDs were distinct within each pair. A fixed model ID does not prove identical weights or infrastructure. Some response and billing labels differ from the requested model ID. No common request identifier appeared in every log, so we matched isolated, nonoverlapping time windows and event order.

### All 29 requests, including failures

We tested the public API from Singapore on 28 December 2026 with client retries off. Twelve calls succeeded on the first route, two recovered from an upstream HTTP 400, and six recovered from invalid arguments after HTTP 200. **Nine calls failed schema validation on both routes.** Those nine ended in HTTP 503 without a debit. The test account recorded 20 distinct settlements totaling $0.032660775.

We varied prompts, sampling settings and satisfiable schemas, and stopped testing each model and mode after one confirmed recovery. This is a set of observed behaviors. The table cannot estimate recovery rates or rank the models by speed. Elapsed time covers the full response. We did not test switching after sending partial output. The Qwen pair and the earlier 14 billing checks below are separate runs.

[Inspect the 29 outcomes and six sanitized traces](three-models.json) and [download the verifier](verify_three.py). Save both files together, then run `python verify_three.py` with Python 3.11 or later. It uses the standard library and no API key. The checker verifies the records we published. It has no access to the private ledger.

[See Routara’s routing guide](https://routara.ai/guides/openai-sdk-provider-failover) for how to distinguish a provider switch from a model fallback.

## Live recovery

### Qwen Plus with one prompt in two modes

**Can a gateway recover from invalid tool arguments even when the first provider returns HTTP 200?** In two live Routara requests, the first route returned HTTP 200 and failed the tool schema. Before sending any output to the client, the gateway retried the same requested model on a second route. Both clients received one valid `weather` call with `{"city":"Rome"}`. Each request settled once.

We sent these requests from Singapore on 28 December 2026, just after 07:00 local time. Each used one POST to `/v1/chat/completions` with client retries disabled and `alibaba-qwen-plus` as the only requested model. We changed only streaming and usage reporting between the two requests.

| Transport | Start (UTC, Dec 27) | Route A | Route B | Elapsed | Settlement |
| --- | --- | --- | --- | ---: | ---: |
| JSON | 23:01:51 | 200, schema failed | Rome | 4.144 s | S1 · $0.000062204 |
| SSE | 23:02:11 | 200, schema failed | Rome | 2.871 s | S2 · $0.000062204 |

### What counted as a correction?

We asked for a surprise weekend in Europe. The model had to call `weather` once with a city from a list of twelve. A second rule limited the name to five characters. Only Rome, Paris and Oslo met both conditions. Extra fields were forbidden. We used a temperature of 1.65 to encourage variation. The gateway retried generation on another route. It did not rewrite the first answer.

The gateway records why it rejected a call without retaining the rejected arguments. We cannot say which city the first route picked or which rule it broke. The client received just the second call. We reconstructed the SSE arguments from fragments across eight events, checked the `tool_calls` finish reason and observed `[DONE]`. No weather service ran. Both retries began before output, so this test says nothing about switching after a partial response.

### How we checked the bill

One access log entry, one balance hold, one rejected attempt and one settlement appeared in each isolated time window. The wallet fell by the exact settled amount and the hold cleared. Each call accounted for 243 input tokens and 11 output tokens. The JSON response labeled the model `alibaba-qwen-plus` and the stream used `qwen-plus`. The billing records used `qwen-plus` for both.

We matched events by time, model and route order because there was no common request ID across every log. A and B anonymize distinct configured route groups for this pair. S1 and S2 stand for distinct settlements. Matching a requested model ID does not establish identical weights. These are operator observations. The public files let you test their consistency without access to our private ledger.

### What else happened in the 32 requests?

We selected the two examples above from a separate exploratory session. We varied models, prompts and constraints without injecting faults. Of 20 HTTP 200 responses, 17 other calls passed our client checks and one response was lost to a collector error. We counted its settlement but excluded it from the recovery evidence. Nine requests ended in 503, two in 402 when the test account could not cover the hold, and one in 400 for an unsupported schema pattern. None of those twelve settled. The 20 settlements totaled $0.0222506535. This experiment cannot estimate a production success rate.

[Inspect all 32 outcomes and the two response traces](recovery.json) or [read the offline verifier](verify_recovery.py). Save both files in one directory and run `python verify_recovery.py` with Python 3.11 or later. The verifier rebuilds the streamed arguments, checks both city rules and reconciles the reported wallet changes. The 14 earlier billing checks below are a separate experiment.

## Client tracing

**What would an application using Langfuse or MLflow actually see?** We replayed each saved response through an instrumented OpenAI Python client. Each of the four runs produced one span containing `weather` and `Rome`. A successful application span alone cannot tell you that the gateway rejected a previous attempt. For that, compare the gateway events with the client time window.

| Local integration | Field containing the tool and city | JSON | SSE |
| --- | --- | --- | --- |
| Langfuse 4.18.0 OpenAI wrapper | `langfuse.observation.output` | 1 span | 1 span |
| MLflow Tracing 3.19.0 with `mlflow.openai.autolog()` | `mlflow.spanOutputs` | 1 span | 1 span |

To reproduce this part, put [trace_replay.py](trace_replay.py) next to [recovery.json](recovery.json) and use a fresh Python 3.11 virtual environment. Run each command in a separate process. The script supplies sanitized responses through an in-memory HTTP transport. It sends MLflow spans to a loopback collector and stores Langfuse spans in memory. The replay needs no API key and makes no live inference calls.

~~~sh
python -m pip install openai==2.54.0 httpx==0.29.0 langfuse==4.18.0 mlflow-tracing==3.19.0
python trace_replay.py langfuse json
python trace_replay.py langfuse sse
python trace_replay.py mlflow json
python trace_replay.py mlflow sse
~~~

## When should a gateway retry a tool call?

Our test required a single `weather` call. The schema required `city`, allowed only `"Oslo"` and ruled out extra fields. We reassembled streamed arguments before checking them. A valid JSON object alone could not satisfy the contract. See [JSON Schema’s object rules](https://json-schema.org/understanding-json-schema/reference/object) and [enum examples](https://json-schema.org/understanding-json-schema/reference/enum).

### Same fixture, different outcome

| Primary → backup | Original Routara | Updated Routara | Updated billing queue |
| --- | --- | --- | --- |
| Oslo → unused | Oslo | Oslo | 1 |
| Missing city → Oslo | Missing city | Oslo | 1 |
| Lima → Oslo | Lima | Oslo | 1 |
| Lima → Lima | Lima, backup unused | HTTP 503 | 0 |

The original gateway queued a billing job for a missing city or the wrong city. A local queue entry shows what the code tried to bill. We needed a separate test to see what happened to a real balance.

We ran the eight fixtures twice with a valid backup and twice with a backup returning Lima. Both repetitions agreed in each setup. A detail worth checking in your own retry budget surfaced when A returned 429 and B proposed Lima. The observed path was A → B → A, with no usable call and no billing job.

## What did the live API charge?

On 27 December 2026, between 09:05 and 09:08 UTC, we sent 14 requests from Singapore to `POST /v1/chat/completions` using an internal test account. Each row below covers both a regular JSON request and a request with `stream: true`. A rejected stream can end with an HTTP error before any SSE event.

| Test | Requests | HTTP result | New settlements |
| --- | ---: | --- | ---: |
| Invalid tool definition | 2 | 400 · `invalid_tools` | 0 |
| Unsatisfiable argument schema | 6 | 503 · `no_usable_response` | 0 |
| Valid Oslo call | 6 | 200 · `tool_calls` | 6 |

We requested **GPT-5.4 mini, Claude Sonnet 4.6 and Gemini 3.5 Flash** in both modes for the last two rows. For the first row we supplied `required: false` instead of a list, so validation stopped the request before model selection.

For the six failure cases we deliberately combined `required: ["city"]` with `maxProperties: 0`. No object can satisfy both. This let us test rejection without relying on a model to pick the wrong city. The exact Lima example above came from the controlled replay.

For the six controls we removed `maxProperties`. We checked the function name, call ID, argument, finish reason and stream completion. Each successful request added one distinct settlement. On every failure the spendable balance stayed unchanged and the ledger gained no charge. Every request ended with zero funds held.

[Inspect the 14 anonymized observations and local traces](retest.json) or run [the offline consistency check](verify_retest.py) from this directory.

```sh
python verify_retest.py
```

The checker reads the snapshot. It cannot independently verify the private ledger or reproduce a live response. We made one request per live combination and executed no weather lookups. A schema accepting any string would let Lima pass. An application still needs to compare the proposed action with what the user asked for.

## Can an HTTP 200 trigger a retry on the same model?

Yes, in six live Routara tests. The first route returned HTTP 200 with tool arguments that failed the declared JSON Schema. Before sending a tool call to the client, Routara tried a different upstream route with the same requested model ID. The second response also failed validation. Each client received HTTP 503 and incurred zero charges.

We deliberately required a city while allowing zero properties. That makes success impossible. These are six of the 14 requests above. They show when a second route was tried and how the gateway settled the request. The successful Lima-to-Oslo recovery used simulated upstreams.

We matched nonoverlapping requests from one internal test account to gateway events and billing by timestamp, attempt order and model. Each client window contained two schema rejections and two distinct route IDs. The letters below mask those IDs. No common request ID appeared in every log. Readers can check the published records for consistency, but cannot authenticate the upstream identities or private ledger.

| Requested model | Mode | Routes | Upstream HTTP | Client HTTP | New charges |
| --- | --- | --- | --- | --- | --- |
| google-gemini-3-5-flash | JSON | A → B | 200 → 200 | 503 | 0 |
| google-gemini-3-5-flash | SSE | A → B | 200 → 200 | 503 | 0 |
| openai-gpt-5-4-mini | JSON | C → D | 200 → 200 | 503 | 0 |
| openai-gpt-5-4-mini | SSE | C → D | 200 → 200 | 503 | 0 |
| anthropic-claude-sonnet-4-6 | JSON | E → F | 200 → 200 | 503 | 0 |
| anthropic-claude-sonnet-4-6 | SSE | E → F | 200 → 200 | 503 | 0 |

[Read the route timings](rejected_routes.json) and [check them against the live test](verify_routes.py) with Python 3.11 or later. Keep both JSON files and the checker together. No key or network connection is needed.

~~~sh
python verify_routes.py
~~~

For your own staging test, keep the schema satisfiable. Have A return a disallowed value and B return an allowed value. Check the original model ID, whether the client received only B’s call and whether exactly one settlement was recorded. Keep real tools disconnected.

## Original comparison · before the Routara change

The [original version](https://github.com/36412749-collab/routara-openai-failover/tree/aea23b4fd05734d2eb7a617625ce94dfd69939ea/tool-failover) remains available. We kept the LiteLLM and Portkey configurations and their results unchanged. These findings apply to the configurations below.


The example forces one call to `weather`. The argument schema requires `city` and permits only `"Oslo"`. We deliberately chose one allowed value so the pass condition would be easy to check. A real weather app with a free-form city would need an extra check against the user’s request.

| Response from A | LiteLLM Router | Portkey Gateway | Routara, original build |
| --- | --- | --- | --- |
| 200, Oslo | A · valid | A · valid | A · valid |
| 503, unavailable | B · valid | B · valid | B · valid |
| 429, rate limited | B · valid | B · valid | B · valid |
| 400, generic request error | B · valid | A · HTTP 400 | B · valid |
| 200, empty response text and no call | A · no call | A · no call | B · valid |
| 200, truncated argument JSON | A · broken JSON | A · broken JSON | B · valid |
| 200, arguments are `{}` | A · missing city | A · missing city | A · missing city |
| 200, city is Lima | A · wrong city | A · wrong city | A · wrong city |

**A** means the primary handled the only attempt. **B** means the gateway tried A and then the healthy backup. Each cell summarizes two identical trials. We checked the outgoing tool declaration and forced tool choice on every attempt. The upstream fixture received both unchanged. No tool ran.

The 400 row deserves care. We made B accept every request, even after A returned a generic 400. Sending a malformed request to a second provider can repeat the same error and cost another network round trip. A policy that stops at 400 can be the right choice.

## How we configured the three local routes

- **LiteLLM Router 1.115.1** used two model groups with the same upstream model ID, a fallback from A to B, zero retries and cooldowns disabled. We created a fresh Python Router for each case. [Router retries and fallbacks](https://docs.litellm.ai/docs/router/learn/reliability) explains where a new deployment or group enters the request path.
- **Portkey’s open-source gateway 1.15.2** used two OpenAI-compatible targets and an explicit `on_status_codes` list of `[429, 503]`. That choice explains the 400 result. [Portkey’s fallback guide](https://portkey.ai/docs/product/ai-gateway/fallbacks) describes how to change the list.
- **Routara’s original build** used an in-process Go gateway test with an isolated wallet and a fake HTTP transport. Its reply check rejected an absent required call and malformed JSON. A parseable object with missing or out-of-range fields passed. The update above closes that gap for declared schema constraints.

The two public configurations sent the identical string `gpt-4o-mini` to loopback endpoints. The Routara test used its GPT‑5.4 route and checked each configured deployment alias. All three received the same synthetic message and argument cases. Model names here are routing labels. No production model generated these responses. Matching a label cannot prove that two providers serve identical weights.

## OpenRouter and the difference between two rows and two choices

[OpenRouter distinguishes provider failover from model fallbacks](https://openrouter.ai/blog/insights/reliability-failover/). If model identity matters, keep a single model ID, leave cross-model alternatives out of the request and review [provider selection](https://openrouter.ai/docs/guides/routing/provider-selection). For tool calls, `provider.require_parameters` lets you restrict selection to providers that support the request’s parameters.

We fetched the public endpoint descriptions twice on 27 December, around 08:33 UTC. We counted rows that explicitly advertised **both** `tools` and `tool_choice`, then deduplicated provider names.

| Catalog ID | Rows | Rows listing both | Distinct names listing both |
| --- | ---: | ---: | --- |
| [openai/gpt-4o-mini](https://openrouter.ai/api/v1/models/openai/gpt-4o-mini/endpoints) | 2 | 1 | OpenAI |
| [openai/gpt-5.4](https://openrouter.ai/api/v1/models/openai/gpt-5.4/endpoints) | 4 | 4 | OpenAI, Azure |

For GPT‑4o mini, the Azure entry omitted both fields. That observation describes the catalog at capture time. It leaves actual endpoint support unresolved. For GPT‑5.4, three entries shared the OpenAI provider name. Four entries therefore offered evidence of only two distinct names. Live health, account access, region, version and data policy can narrow the set further.

[Inspect the parameter lists](catalog-full.json) or [fetch a fresh snapshot](catalog.py). We did not inject faults into OpenRouter or test its handling of the Lima response.

## Which would we choose?

| Your constraint | Where to start | What to check before switching traffic |
| --- | --- | --- |
| One managed catalog and a fixed model | OpenRouter | Count eligible provider names for the exact request and pin the model version where supported. |
| Two deployments you operate | LiteLLM Router | Map both to the same approved version. Set a retry budget across the SDK and router. |
| A short, explicit list of errors that should trigger failover | Portkey | Decide which HTTP failures should stop immediately. Test the policy with a realistic bad request. |
| A managed route that must reject empty or broken forced calls | Routara | Confirm standby eligibility for your chosen route. Check arguments again before execution. The controlled replay covers one local route. |

[Kitdev’s comparison](https://kitdev.ai/guides/openrouter-vs-litellm-vs-portkey/) helped frame the deployment decision. [Arize’s guide](https://arize.com/resources/best-llm-gateways-comparison/) explains why request telemetry needs a separate quality check. [Arcade’s comparison](https://www.arcade.dev/blog/best-ai-gateways/) raises the next question for an agent. Who may execute the proposed action?

Check the declared function, parse its arguments, validate the full schema and verify the user’s intent before the tool runs. In this experiment, the final check takes one line.

```python
assert json.loads(call["function"]["arguments"]) == {"city": "Oslo"}
```

That assertion belongs in a test. In production, reject a mismatch explicitly and log a reason. For an action that changes state, keep an idempotency key and check the first attempt’s status before trying again. The local replay used single responses. The live check covered both streaming and ordinary replies. We did not test partial tool execution, multi-turn state or duplicate side effects.

## Reproduce the two open-source routes

Use a new Python 3.11 virtual environment and Node 24. From a local copy of [this directory](https://github.com/36412749-collab/routara-openai-failover/tree/main/tool-failover), run the following commands. Package installation requires network access. The inference targets are local fixtures and need no API credentials.

```sh
python -m pip install litellm==1.115.1
npm install --ignore-scripts --no-save @portkey-ai/gateway@1.15.2
python replay.py observed.json
```

[The runner](replay.py) checks the provider sequence, tool declaration, forced choice, model ID, HTTP code and application verdict. Compare [run one](pass1.json) and [run two](pass2.json) with a [clean installation](fresh.json). All three files matched byte for byte. Two runs of the original private Routara gateway produced the same [sanitized trace](routara-local.json). The public script covers the open-source pair only.

The shortest useful test for your own stack is to change the primary response from a 503 to a 200 with one wrong argument. Watch which provider gets called, what your application accepts and whether the tool runs.