"""Check the saved operator observations with the Python 3.11+ standard library.

The validator below implements only the subset of JSON Schema in this experiment.
It cannot fetch private logs, authenticate providers or infer a recovery rate.
"""
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import json

MODELS = {
    "openai-gpt-5-4-mini": "Paris",
    "anthropic-claude-sonnet-4-6": "Oslo",
    "google-gemini-3-5-flash": "Oslo",
}


def validate_city(schema, obj):
    assert set(schema) <= {"type", "properties", "required", "additionalProperties", "not"}
    assert schema["type"] == "object" and schema["required"] == ["city"]
    assert schema["additionalProperties"] is False and set(schema["properties"]) == {"city"}
    assert isinstance(obj, dict) and set(obj) == {"city"} and isinstance(obj["city"], str)
    field = schema["properties"]["city"]
    assert field["type"] == "string" and set(field) <= {"type", "enum", "maxLength"}
    assert obj["city"] in field["enum"]
    if "maxLength" in field:
        assert field["maxLength"] == 5 and len(obj["city"]) <= 5
    else:
        blocked = schema["not"]["properties"]["city"]["enum"]
        assert schema["not"] == {"properties": {"city": {"enum": blocked}}}
        assert blocked and obj["city"] not in blocked


def check_case(c, r):
    bill, origin, result = c["billing"], c["primary"], c["backup"]
    req, frames = c["request"], c["response"]
    stream = r["transport"] == "SSE"
    assert req["stream"] is stream and req["parallel_tool_calls"] is False
    assert req["model"] == origin["requested_model"] == result["requested_model"] == r["model"]
    assert req["tool_choice"] == {"type": "function", "function": {"name": "weather"}}
    assert c["client_retries"] == 0 and c["ingress_posts"] == 1
    assert origin["group"] != result["group"] and origin["http"] == 200
    assert origin["output_committed"] is False and origin["rejection"] == "tool_argument_schema"
    timeline = [datetime.fromisoformat(c[k]) for k in (
        "utc_start", "hold_at", "rejected_at", "retry_at", "settled_at", "reconciled_at", "utc_end")]
    assert all(t.tzinfo for t in timeline)
    assert all(t < u for t, u in zip(timeline, timeline[1:]))
    assert abs((timeline[-1] - timeline[0]).total_seconds() * 1000 - r["elapsed_ms"]) < 2
    if stream:
        assert c["done"] is True and c["errors"] == 0 and len(frames) > 1
    else:
        assert len(frames) == 1
    pieces, finishes, usage = [], [], []
    for frame in frames:
        assert frame["object"] == ("chat.completion.chunk" if stream else "chat.completion")
        if frame.get("usage"):
            usage.append(frame["usage"])
        for choice in frame["choices"]:
            assert choice["index"] == 0 and not finishes
            message = choice["delta" if stream else "message"]
            assert not message.get("content")
            pieces.extend(message.get("tool_calls", []))
            if choice.get("finish_reason"):
                finishes.append(choice["finish_reason"])
    assert pieces[0]["type"] == "function" and pieces[0]["id"]
    assert all(part.get("index", 0) == 0 and part.get("type") in ("function", None) for part in pieces)
    assert len({part["id"] for part in pieces if part.get("id")}) == result["calls"] == 1
    assert finishes == [result["finish"]] == ["tool_calls"]
    tool, = req["tools"]
    assert tool["type"] == "function" and tool["function"]["name"] == "weather"
    assert "".join(part["function"].get("name") or "" for part in pieces) == "weather"
    obj = json.loads("".join(part["function"].get("arguments") or "" for part in pieces))
    validate_city(tool["function"]["parameters"], obj)
    assert obj["city"] == r["delivered_city"] == result["validated_city"] == MODELS[r["model"]]
    u, = usage
    assert u["prompt_tokens"] == bill["input_tokens"] and u["completion_tokens"] == bill["output_tokens"]
    assert u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"]
    assert bill["holds"] == bill["settlements"] == 1 and bill["alias"] == r["settlement"]
    assert Decimal(bill["held_after_usd"]) == 0
    assert Decimal(r["usd"]) == Decimal(bill["wallet_debit_usd"]) > 0
    return timeline[0], timeline[-1]


def verify(dataset):
    if not __debug__:
        raise ValueError("Run without -O")
    rows = dataset["requests"]
    assert [r["n"] for r in rows] == list(range(1, 30))
    assert Counter(r["result"] for r in rows) == dataset["counts"] == {
        "first_route": 12, "schema_retry": 6, "http_retry": 2, "both_rejected": 9}
    pattern = {"first_route": (200, [], 0), "schema_retry": (200, [200], 1),
               "http_retry": (200, [400], 0), "both_rejected": (503, [200, 200], 2)}
    settlements = set()
    for r in rows:
        assert (r["client_status"], r["unsuccessful_route_statuses"], r["rejected_arguments"]) == pattern[r["result"]]
        if r["client_status"] == 503:
            assert Decimal(r["usd"]) == 0 and r["settlement"] is None and r["delivered_city"] is None
        else:
            assert r["settlement"] and r["settlement"] not in settlements
            assert Decimal(r["usd"]) > 0 and r["delivered_city"]
            settlements.add(r["settlement"])
    assert len(settlements) == 20
    assert sum(Decimal(r["usd"]) for r in rows) == Decimal(dataset["settled_usd"]) == Decimal("0.032660775")
    cases = dataset["recoveries"]
    assert [c["request_number"] for c in cases] == [r["n"] for r in rows if r["result"] == "schema_retry"]
    pairs, last = set(), None
    for c in cases:
        r = rows[c["request_number"] - 1]
        begin, end = check_case(c, r)
        assert last is None or last < begin
        last = end
        pairs.add((r["model"], r["transport"]))
    assert pairs == {(m, t) for m in MODELS for t in ("JSON", "SSE")}


if __name__ == "__main__":
    verify(json.loads(Path(__file__).with_name("three-models.json").read_text(encoding="utf-8")))
    print("PASS: 29 requests, 6 schema recoveries, 2 HTTP retries, 20 settlements, 9 failures without a debit.")
