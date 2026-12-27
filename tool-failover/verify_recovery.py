"""Check the consistency of two operator-supplied observations, offline.

Run with Python 3.11+. This checks the public records, not private systems.
"""
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def verify(data):
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions")
    session = data["session"]
    assert sum(session["http_" + s] for s in ("200", "400", "402", "503")) == session["requests"] == 32
    assert session["settlements"] == session["distinct_settlement_ids"] == session["http_200"] == 20
    assert session["incomplete_client_capture"] == 1
    rows = data["attempts"]
    assert [r["sequence"] for r in rows] == list(range(1, 33))
    for code in (200, 400, 402, 503):
        assert sum(row["http"] == code for row in rows) == session[f"http_{code}"]
    for row in rows:
        assert row["settlements"] == int(row["http"] == 200)
        assert (Decimal(row["usd"]) > 0) == (row["settlements"] == 1)
        assert Decimal(row["usd"]) >= 0
    assert sum(Decimal(row["usd"]) for row in rows) == Decimal(session["settled_test_usd"])
    assert [r["sequence"] for r in rows if r["outcome"] == "recovered"] == [31, 32]
    assert [r["sequence"] for r in rows if r["outcome"] == "response capture incomplete"] == [1]
    cases = data["cases"]
    assert set(cases) == {"json", "sse"} and session["recovered_examples"] == 2
    ids = set()
    previous_end = previous_params = None
    for mode in ("json", "sse"):
        streaming = mode == "sse"
        c = cases[mode]
        params = c["request"].copy()
        assert params.pop("stream") is streaming
        assert params.pop("stream_options", None) == ({"include_usage": True} if streaming else None)
        if previous_params is not None:
            assert params == previous_params
        previous_params = params
        assert params["parallel_tool_calls"] is False
        assert params["tool_choice"] == {"type": "function", "function": {"name": "weather"}}
        tool, = params["tools"]
        assert tool["type"] == "function" and tool["function"]["name"] == "weather"
        schema = tool["function"]["parameters"]
        assert schema["type"] == "object" and schema["required"] == ["city"]
        assert schema["additionalProperties"] is False and set(schema["properties"]) == {"city"}
        city = schema["properties"]["city"]
        assert city["type"] == "string" and city["maxLength"] == 5
        assert len(city["enum"]) == 12
        assert {v for v in city["enum"] if len(v) <= city["maxLength"]} == {"Oslo", "Rome", "Paris"}

        times = [datetime.fromisoformat(c[key]) for key in (
            "utc_start", "hold_at", "rejection_at", "retry_logged_at", "settled_at",
            "reconcile_at", "utc_end")]
        assert all(t.tzinfo is not None for t in times)
        assert all(t1 < t2 for t1, t2 in zip(times, times[1:]))
        assert previous_end is None or previous_end < times[0]
        previous_end = times[-1]
        assert abs((times[-1] - times[0]).total_seconds() * 1000 - c["elapsed_ms"]) < 2
        assert c["access_log_requests"] == 1 and c["client_retries"] == 0
        first, second = c["primary"], c["backup"]
        assert c["access_log_status"] == first["http_status"] == 200
        assert first["schema_rejected"] is True and first["output_committed"] is False
        assert first["argument_value"] is None
        assert first["group"] == "A" and second["group"] == "B"
        assert first["model_id"] == second["model_id"] == params["model"] == "alibaba-qwen-plus"
        assert second["billed_model"] == "qwen-plus"

        frames = c["response"]
        assert len(frames) == second["chunks"] == (8 if streaming else 1)
        if streaming:
            assert second["sse_done"] is True and second["stream_errors"] == 0
            assert frames[-1]["choices"] == []
        calls, finishes, usage = [], [], []
        for i, frame in enumerate(frames):
            assert frame["object"] == ("chat.completion.chunk" if streaming else "chat.completion")
            assert frame["model"] == (second["billed_model"] if streaming else params["model"])
            if "usage" in frame:
                assert i == len(frames) - 1
                usage.append(frame["usage"])
            for choice in frame["choices"]:
                assert choice["index"] == 0 and not finishes
                msg = choice["delta" if streaming else "message"]
                assert not msg.get("content")
                calls.extend(msg.get("tool_calls", []))
                if choice.get("finish_reason"):
                    finishes.append(choice["finish_reason"])
        assert finishes == [second["finish"]] == ["tool_calls"]
        assert all(p["index"] == 0 and p["type"] == "function" for p in calls)
        assert sum(bool(p.get("id")) for p in calls) == second["tool_calls"] == 1
        fn = "".join(p["function"].get("name", "") for p in calls)
        assert fn == second["function"] == "weather"
        args = json.loads("".join(p["function"].get("arguments", "") for p in calls))
        assert set(args) == {"city"} and isinstance(args["city"], str)
        assert args["city"] in city["enum"] and len(args["city"]) <= city["maxLength"]
        assert args == c["delivered"] == {"city": "Rome"}

        bill = c["settlement"]
        row = rows[-1 if streaming else -2]
        assert row["transport"].lower() == mode and row["model"] == params["model"]
        assert Decimal(row["usd"]) == Decimal(bill["cash_usd"])
        assert bill["holds"] == bill["new_records"] == bill["distinct_ids"] == 1
        assert bill["alias"] not in ids
        ids.add(bill["alias"])
        assert Decimal(bill["cash_usd"]) == Decimal(bill["wallet_delta_usd"]) == Decimal("0.000062204")
        assert Decimal(bill["frozen_after_usd"]) == 0
        u, = usage
        assert u["prompt_tokens"] == bill["input_tokens"] == 243
        assert u["completion_tokens"] == bill["output_tokens"] == 11
        assert u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"]
    assert ids == {"S1", "S2"}


if __name__ == "__main__":
    verify(json.loads(Path(__file__).with_name("recovery.json").read_text(encoding="utf-8")))
    print("PASS: JSON and SSE each contain one weather call for Rome and one reported settlement.")
