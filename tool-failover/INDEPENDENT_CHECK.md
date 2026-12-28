# Can an invalid tool call trigger a route change without a second charge?

This is a request for independent replication. Routara supplied the examples and the ledger extracts. Reviewers choose their own client, cases and conclusions. A run without a rejected tool call leaves the recovery question open.

[Additional comparison and data from 28 December](paired-check/) cover nine separate hosted trials, including all three failures, plus a runnable LiteLLM and Portkey fixture. These trials are separate from the original four batches.

## What to check

Make one nonstreaming Chat Completions request with client retries disabled. The function is a weather lookup with two required fields. Six of twelve city names are excluded by a JSON Schema `not` clause. The unit must be C or F. The separate `--paired` fixture accepts all cities with F and excludes the same six only when paired with C. No weather service runs. The test ends at argument validation.

| First observation | Required evidence | What to report |
| --- | --- | --- |
| First response is usable | One ingress, valid arguments, one final settlement | Direct success. No evidence of a switch. |
| HTTP failure upstream | First status, different route group, valid response, one settlement | HTTP recovery. Keep separate from invalid arguments. |
| HTTP 200 with an invalid argument | Validation failure before delivery, a distinct second route for the requested model, original schema passed, one settlement | Tool-argument recovery. |
| Two invalid calls observed | Two rejections, no tool delivered, no settlement, no outstanding hold | Failed service. Report the failure even when billing is correct. |
| Retry history or ledger missing | Keep raw client evidence private | Mark the missing part unverified. |

A returned 200, the response model name or token usage alone cannot establish a route change or a debit. Physical upstream independence remains unknown.

## Run your own check

Use Python 3.9+ with its standard library. Inspect [reviewer.py](reviewer.py) first. The default prints the exact request without network access. You can submit that JSON with your own client to `https://api.routara.ai/v1/chat/completions`.

```sh
python3 -B reviewer.py
python3 -B verify_reviewer.py
```

For a live run, set `ROUTARA_API_KEY` privately in your environment. Use an isolated, capped credential. Each command below makes one potentially billable POST to Routara. There are no client retries. No data is sent to an evaluator or posted publicly. Each result goes to stdout. Exit 1 means the request did not yield the valid tool call. Exit 2 means the observation was incomplete.

```sh
python3 -B reviewer.py --live
python3 -B reviewer.py --live --model anthropic-claude-sonnet-4-6
python3 -B reviewer.py --live --model google-gemini-3-5-flash
python3 -B reviewer.py --live --paired --model anthropic-claude-sonnet-4-6
```

The first command defaults to `openai-gpt-5-4-mini`. Save **all** results. Pick a run count in advance. Run serially with no other traffic on the account. Preserve the UTC interval, client request UUID, whether it was echoed, response status and validation outcome. If the call times out, check the ledger before any new request.

1. With your own isolated account, compare usage rows, charge amounts and wallet balance before and after the test, then recheck after settlement. An optional `--live --meter` samples account totals before and three seconds after the request. This short window can miss late rows. Account-wide cost and actual cash paid can differ. Temporary probe keys may receive 403 for statistics. If the initial check fails, this mode makes zero POSTs.
2. With an operator-provided test key, return the UTC window and request UUID privately. Never share credentials. Request the ingress count, original model route, failed statuses and rejection rules, delivery state, distinct route groups, final charge rows and outstanding holds. We can compare the dedicated ledger and gateway logs. The UUID is not present in every internal log. Overlapping traffic or ambiguous matches must be marked inconclusive.
3. Publish client observations and operator evidence separately. This public API fixture cannot force any particular upstream failure. A replay with no failures can show prevention only.

## Check one switch and one debit

In [request 5 of the explicit-description run](reviewer-explicit.json) the client sent one POST for Claude Sonnet 4.6. Route A returned HTTP 200 and supplied an argument pair rejected by the original schema. No output had been committed. A second configured route for the requested model produced Oslo and C. The client received a valid call. One posted debit was **$0.00104265**. Requests 2 and 8 in this same file returned 503 with no posted debit after two rejections each. The operator did not retain the invalid argument values.

To try the same input, run the following once with a private, capped test key. The outcome can vary. Keep your own observations even when there is no switch.

~~~sh
python3 -B reviewer.py --live --explicit --model anthropic-claude-sonnet-4-6
~~~

## Samples and limits

Singapore, December 28, 2026. Routara ran the requests on separate internal test accounts. Each line in the data represents one POST. All settled amounts refer to the test account ledger, in USD.

| Fixture | Requests | First-route success | HTTP recovery | Invalid-argument recovery | Unusable on both routes | Posted debits | Settled USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [City exclusion, original](reviewer-traces.json) | 14 | 1 | 3 | 0 | 10 | 4 | 0.002660175000 |
| [Same bodies in the same order after the fix](reviewer-replay.json) | 14 | 14 | 0 | 0 | 0 | 14 | 0.031127512500 |
| [Joint city and unit exclusion](reviewer-paired.json) | 9 | 0 | 3 | 0 | 6 | 3 | 0.000777262500 |
| [Same joint rule, explicit wording](reviewer-explicit.json) | 9 | 3 | 3 | 1 | 2 | 7 | 0.010461937500 |

The three initial GPT cases began with upstream 400 errors. The ten initial client 503s were split evenly across Claude and Gemini. Each had two upstream 200s, two schema rejections under `not`, and zero posted charges. The gateway now reduces a constrained city list before forwarding the request when the other required fields are independent string enums. It still validates the reply against the original schema. The direct replay tests prevention. The joint rule remains a stress case. Its three GPT requests switched after an upstream 400. Six Claude and Gemini requests ended in a 503 with no charge. All six had a rejected first call, and five had a second recorded schema rejection. For request 8 the second 200 was unusable but its reason was unclassified. No invalid-argument recovery occurred in those first three batches.

The fourth batch kept the joint schema and model order. Only the client-supplied function description changed to spell out the allowed combinations. All three GPT requests recovered after an upstream 400. Gemini had three direct successes. Claude had one invalid-argument recovery and two failures. This small sequential comparison cannot isolate the effect of wording. The extra wording is an optional input, with no change to the deployed gateway between batches three and four.

The [earlier three-model case](three-models.json) documents six examples of invalid arguments followed by a successful second route, alongside failures. That case used different inputs and includes streaming. [The earlier verification script](verify_three.py) covers it separately.

We correlated serial, non-overlapping intervals, the single ingress entry, requested model, group order and the isolated ledger. The fixture was run from Singapore. Route labels A and B are local to a request. Billing rows were checked against the balance change, counting distinct settlements and outstanding holds. [The offline checker](verify_reviewer.py) recomputes body hashes, tests the reported argument pairs, and reconciles the disclosed rows. It cannot authenticate the operator logs. No performance or population success rate follows from these small diagnostic samples.

## What the routing evidence covers

| Question | Documented scope |
| --- | --- |
| When can a retry happen? | An eligible failure or unusable output before delivery, with a second eligible route available. [Routing guide](https://routara.ai/guides/openai-sdk-provider-failover) |
| Does the model change? | These checks use a fixed requested model and no fallback model list. A model change is a separate option. [Compare routing controls](https://routara.ai/guides/compare-llm-gateways) |
| What about streaming? | This fixture is JSON only. The earlier case covers selected SSE tool calls before delivery. No midstream recovery guarantee. |
| Whose key is used? | Client requests use a Routara API key. This test makes no BYOK claim. [Developer documentation](https://routara.ai/docs) |
| What evidence is available for cost? | Settlements and released holds for this isolated batch. No claim about concurrent hard caps. |
| Where does it run? | Routara hosts the API endpoint. The caller controls the client. |
| Can a user attach a private model host? | Unverified in this experiment. |
