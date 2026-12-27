# When a successful response hides a failed route

A client sees one answer. Did the SDK retry? Did a different provider serve the same model? Did the application accept a different model? A lone 200 cannot distinguish them.

## Run the check

Python 3.10+ with its standard library is enough. Run these commands from the repository root.

```sh
python check_trace.py
python -m unittest -v test_trace
```

The first command prints `provider_changed` for the synthetic [three-event trace](trace-example.json). It sends nothing over the network. Change one field in a copy and pass its path to `python check_trace.py copy.json`.

| Change to the fixture | Expected observation |
| --- | --- |
| Use provider B for both attempts | `same_provider_retry` |
| Give the first attempt a different model | `model_changed` |
| Give the first attempt a different request ID | `inconclusive` |
| Mark output as started on the first attempt | `unsafe_replay` |
| Remove or duplicate the settlement, or fail the text check | `inconclusive` |

Each label assumes an ordered trace covering **one logical request, two route attempts and one final charge**. The tool checks supplied fields. It cannot authenticate provider logs or tell whether events are missing from your export. A decline alone never grants permission to retry. Respect error classes, budgets and provider policies.

## Interactive versions

- [Run the checker in a self-contained notebook](https://colab.research.google.com/github/36412749-collab/routara-openai-failover/blob/main/provider-trace.ipynb) or [read the saved outputs](provider-trace.ipynb).
- [Switch among five request traces](https://codepen.io/editor/routara/pen/01a2b17e-135e-7285-93ac-5c8d078459cb) to see why a successful HTTP response can be ambiguous.
- [Estimate how eligibility and shared outages affect recovery](https://observablehq.com/@routara/a-second-route-for-the-same-model-how-many-requests-recover) with a synthetic 10,000-request example.

## A real observation, kept separate from the fixture

On December 26, 2026 we compared three fixed-model requests in one Routara diagnostic. The first route declined each before sending output. A different route completed each requested model. We checked the answer text, gateway attempt logs and final settlement by time and model. This is an aggregate observation from the service operator. It is not a raw request trace or an uptime benchmark.

| Requested model | Initial route | Completed by | Answer checked |
| --- | --- | --- | --- |
| openai-gpt-5-4-mini | A declined | B | yes |
| anthropic-claude-sonnet-4-6 | A declined | B | yes |
| google-gemini-3-5-flash | A declined | B | yes |

A and B stand in for providers. The example ID and example status in the fixture are illustrative. No customer content, provider identifiers or credentials are included.

## Verify in your environment

Disable client retries, choose an exact model and omit alternative model IDs. In a test environment, make the first route fail before any output. Retain a correlation ID, ordered attempts, chosen model, an application-specific output check and the final settlement. If you only have client headers, ask your gateway operator for a trace. Do not log authorization headers or prompts.

[OpenAI Python example and the two experiments](https://routara.ai/guides/openai-sdk-provider-failover?utm_source=github&utm_medium=repository&utm_campaign=provider_trace#provider-trace) · [Compare provider controls](https://routara.ai/guides/compare-llm-gateways?utm_source=github&utm_medium=repository&utm_campaign=provider_trace)

Published by the Routara project. This lab is free and offline. Hosted API requests may incur charges.

[Try the SDK retry control](SDK-RETRY.md) to reproduce a successful answer after a 503 without any gateway or provider switch.
