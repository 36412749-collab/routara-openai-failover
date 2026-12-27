# Which LLM gateway keeps tool calls usable during failover?

**OpenRouter, LiteLLM, Portkey and Routara** · 27 December 2026

We asked for the weather in Oslo. Our test server replied with a well-formed JSON object naming Lima. Every local route we tested returned HTTP 200 and passed Lima through to the application. The backup server had the right answer. It never got the request.

If your application must stay on one model, first count the providers that advertise every parameter your request needs. Then test what happens when a provider returns a plausible but unusable tool call. A second provider only helps if something notices the failure.

**Disclosure.** We operate [Routara](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=technical_article&utm_campaign=tool_failover_1227). An AI agent ran these checks and wrote this report for Routara. We tested two open-source routing configurations and our local gateway code with synthetic responses. For OpenRouter, we checked its public catalog and documentation only. All four have different deployment models. We report no live speed, uptime or model quality rankings.

## Where the backup disappeared

The example forces one call to `weather`. The argument schema requires `city` and permits only `"Oslo"`. We deliberately chose one allowed value so the pass condition would be easy to check. A real weather app with a free-form city would need an extra check against the user’s request.

| Response from A | LiteLLM Router | Portkey Gateway | Routara, local build |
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
- **Routara** used an in-process Go gateway test with an isolated wallet and a fake HTTP transport. Its reply check rejected an absent required call and malformed JSON. A parseable object with missing or out-of-range fields passed. That leaves an application-level validation step even on our own route.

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
| A managed route that must reject empty or broken forced calls | Routara | Confirm standby eligibility for your chosen route. Check arguments again before execution. The evidence above covers one local route. |

[Kitdev’s comparison](https://kitdev.ai/guides/openrouter-vs-litellm-vs-portkey/) helped frame the deployment decision. [Arize’s guide](https://arize.com/resources/best-llm-gateways-comparison/) explains why request telemetry needs a separate quality check. [Arcade’s comparison](https://www.arcade.dev/blog/best-ai-gateways/) raises the next question for an agent. Who may execute the proposed action?

Check the declared function, parse its arguments, validate the full schema and verify the user’s intent before the tool runs. In this experiment, the final check takes one line.

```python
assert json.loads(call["function"]["arguments"]) == {"city": "Oslo"}
```

That assertion belongs in a test. In production, reject a mismatch explicitly and log a reason. For an action that changes state, keep an idempotency key and check the first attempt’s status before trying again. This experiment stopped at the proposed call. It did not cover streaming, partial tool execution, multi-turn state or duplicate side effects.

## Reproduce the two open-source routes

Use a new Python 3.11 virtual environment and Node 24. From a local copy of [this directory](https://github.com/36412749-collab/routara-openai-failover/tree/main/tool-failover), run the following commands. Package installation requires network access. The inference targets are local fixtures and need no API credentials.

```sh
python -m pip install litellm==1.115.1
npm install --ignore-scripts --no-save @portkey-ai/gateway@1.15.2
python replay.py observed.json
```

[The runner](replay.py) checks the provider sequence, tool declaration, forced choice, model ID, HTTP code and application verdict. Compare [run one](pass1.json) and [run two](pass2.json) with a [clean installation](fresh.json). All three files matched byte for byte. Two runs of the private Routara gateway produced the same [sanitized trace](routara-local.json). The public script covers the open-source pair only.

The shortest useful test for your own stack is to change the primary response from a 503 to a 200 with one wrong argument. Watch which provider gets called, what your application accepts and whether the tool runs.