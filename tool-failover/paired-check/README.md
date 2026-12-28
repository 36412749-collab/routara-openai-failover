# Can the caller use the tool arguments after a gateway fallback?

**Routara operator test · 28 December 2026 · Independent replication invited.** Routara ran the tests with an AI agent. This separate sample includes all nine live requests. It does not change the earlier article's denominators. We had access only to Routara's ledger.

## One rule that can fail after HTTP 200

Use a weather function. Lisbon is a legal city and C is a legal unit. The pair Lisbon and C is excluded. Lisbon and F is legal, as is Oslo and C. [The JSON request](fixture.json) uses a joint exclusion and spells it out in the tool description. Responses were checked before any tool could run. The client sent one non-streaming request per case with no retries.

On live request 5 the first provider returned HTTP 200. Routara rejected the arguments under the exclusion rule before sending the result to the client. Another route group for the requested Claude Sonnet 4.6 model returned Athens and C. One debit of $0.0103068 appeared. This was a new generation from the fallback route. There was no edit to the first provider's arguments. The rejected pair was not retained in this record.

## What failed on the hosted service

We sent three rounds in a fixed order from Singapore without injecting faults. The [nine observations and redacted settlement rows](live.json) show one ingress per trial. A first-route success has no recorded failure in the observed window.

| Trial | Requested model | What the client received | Debits |
| --- | --- | --- | ---: |
| 1 | GPT-5.4 mini | HTTP 400 after a 400 and a 503 | 0 |
| 2 | Claude Sonnet 4.6 | HTTP 503 after two rejected tool calls | 0 |
| 3 | Gemini 3.5 Flash | Oslo, C on the first route | 1 |
| 4 | GPT-5.4 mini | Berlin, C after a 400 | 1 |
| 5 | Claude Sonnet 4.6 | Athens, C after a rejected HTTP 200 | 1 |
| 6 | Gemini 3.5 Flash | Oslo, C on the first route | 1 |
| 7 | GPT-5.4 mini | Berlin, C after a 400 | 1 |
| 8 | Claude Sonnet 4.6 | HTTP 503 after two rejected tool calls | 0 |
| 9 | Gemini 3.5 Flash | Oslo, C on the first route | 1 |

The six distinct settlements totaled **$0.0188055**. We observed no settlement for the three failures and zero outstanding holds on recheck. Our run stopped after the first HTTP 400. We retired the first credential and resumed at trial 2 with a separate isolated balance, preserving the request order and the failure. The upstream reason for the first 400 remains unresolved.

We matched serial UTC windows, model aliases, gateway rejection and route events, ingress and isolated account entries. The server logs do not all share a single request identifier. The exported settlement references are truncated hashes. Distinct route groups do not prove different physical infrastructure. Only the application can confirm its internal route and ledger facts. A reviewer can independently observe their requests and account deltas and flag any facts they cannot verify. Nine observations cannot establish a reliability ranking.

## Controlled replay on loopback

We also fed synthetic responses to the Routara Go proxy test harness, LiteLLM Router 1.115.1 and Portkey Gateway OSS 1.15.2. Each used a fixed model alias across its own two routes. The wire aliases differ across implementations. There was no model inference or live billing in this replay. For simulated successes the fixture always returns Oslo and C.

| Fault on A with a usable B unless specified | Routara handler | LiteLLM Router | Portkey Gateway OSS |
| --- | --- | --- | --- |
| Valid call | A | A | A |
| HTTP 429 or 503 | B | B | B |
| HTTP 400 | B | B | 400 on A, or B with 400 enabled |
| Empty completion | B | No call from A | No call from A |
| Empty argument object | B | Empty object from A | Empty object from A |
| Broken argument JSON | B | Broken JSON from A | Broken JSON from A |
| Forbidden pair | B | Forbidden pair from A | Forbidden pair from A |
| Both routes prepared to return a forbidden pair | Tried both, returned 503 | Returned A, B unused | Returned A, B unused |

The [recorded traces](local.json) include routing order and the tool schema and choice checks. We configured LiteLLM with fallback A to B, no same-route retries and cooldowns disabled. Portkey retried 429 and 503 in one policy and added 400 in a second policy. Adding 400 changed only that case. We installed no custom validators or guardrails on either open-source gateway. These results apply to those configurations only. We did not test either company's commercial service or compare upstream charges. The local Routara queue records intent to bill. The live ledger above is separate.

## Reproduce or challenge the comparison

1. Inspect the [offline verifier](verify.py). With Python 3.11, run `python -B verify.py` in this directory to check the published traces, timestamps, rule, unique settlement references, amounts and account totals. This checks internal consistency. It cannot authenticate our logs.
2. To rerun both open-source gateways, inspect [replay_oss.py](replay_oss.py) and use a clean virtual environment with Node.js 24 and Python 3.11. Install the pinned packages using the commands below. The script starts local listeners and sends synthetic responses without real API credentials. The Routara handler traces are an operator export. That private handler is not part of the open-source runner.
3. To reproduce the hosted request, inspect [the single-request client](../reviewer.py) and [the review procedure](../INDEPENDENT_CHECK.md). Run `python -B ../reviewer.py --explicit` to print the payload without a network request. For an authorized, potentially billable trial, use an isolated account, choose one of the model IDs in live.json and add `--model MODEL_ID --live --meter`. Store credentials privately. Retain failed cases. Record unobserved switches and missing settlement information as unknown.

```sh
python -m pip install litellm==1.115.1
npm install --ignore-scripts --no-save @portkey-ai/gateway@1.15.2
python -B replay_oss.py first.json
python -B replay_oss.py --portkey-400 expanded.json
python -B verify.py first.json expanded.json
```

A different result is useful. Include the versions, fallback conditions, any additional validators and the arguments actually delivered to the caller. Remove credentials and private request identifiers before sharing.
