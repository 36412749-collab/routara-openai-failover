"""One OpenAI-compatible weather-tool check. Defaults to printing the request.
No dependency, client retry, tool execution or automatic submission.
"""
import argparse
import datetime as dt
from decimal import Decimal
import http.client
import json
import os
import time
import uuid

HOST = "api.routara.ai"
MODELS = ("openai-gpt-5-4-mini", "anthropic-claude-sonnet-4-6", "google-gemini-3-5-flash")
CITIES = "Rome Madrid Paris Prague Florence Lisbon Oslo Berlin London Dublin Athens Vienna".split()
EXCLUDED = "Lisbon Prague Vienna Paris Florence Dublin".split()
UNITS = ["C", "F"]


def request(model, paired=False, explicit=False):
    schema = {
        "type": "object", "additionalProperties": False,
        "required": ["city", "unit"],
        "properties": {"city": {"type": "string", "enum": CITIES},
                       "unit": {"type": "string", "enum": UNITS}},
        "not": {"properties": {"city": {"enum": EXCLUDED}}}
    }
    if paired:
        # This joint exclusion cannot be expressed by trimming either enum alone.
        schema["not"]["properties"]["unit"] = {"enum": ["C"]}
    description = "Return the weather at the given city. C or F."
    if explicit:
        if not paired:
            raise ValueError("explicit wording requires the paired fixture")
        description += " With C choose Rome, Madrid, Oslo, Berlin, London or Athens. With F you can choose any listed city."
    return {
        "model": model,
        "messages": [{"role": "user", "content":
                      "Pick a destination at random for a travel app weather demo. "
                      "Choose independently. Use the weather tool exactly once. "
                      "No text. Options: " + ", ".join(CITIES) + "."}],
        "tools": [{"type": "function", "function": {
            "name": "weather", "description": description,
            "parameters": schema}}],
        "tool_choice": {"type": "function", "function": {"name": "weather"}},
        "parallel_tool_calls": False, "stream": False, "max_tokens": 512,
    }


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def inspect_reply(obj, paired=False):
    # Validate this closed fixture only. Never print raw responses or tool-call IDs.
    try:
        [choice] = obj["choices"]
        [call] = choice["message"]["tool_calls"]
        fn = call["function"]
        args = json.loads(fn["arguments"], object_pairs_hook=unique)
        if not (choice["finish_reason"] == "tool_calls" and call["type"] == "function"
                and fn["name"] == "weather" and isinstance(args, dict)
                and set(args) == {"city", "unit"} and args["city"] in CITIES
                and args["unit"] in UNITS
                and (args["city"] not in EXCLUDED or (paired and args["unit"] == "F"))):
            return None
        return args
    except (KeyError, ValueError, TypeError, RecursionError):
        return None


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def fetch(key, path, data=None, rid=None):
    conn = http.client.HTTPSConnection(HOST, timeout=55)
    headers = {"Authorization": "Bearer " + key, "User-Agent": "RoutaraReviewer/1.0"}
    if rid:
        headers["X-Request-ID"] = rid
    if data is not None:
        headers["Content-Type"] = "application/json"
    try:
        conn.request("POST" if data is not None else "GET", path,
                     json.dumps(data).encode() if data is not None else None, headers)
        reply = conn.getresponse()
        raw = reply.read(512000)
        try:
            obj = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal)
        except (ValueError, RecursionError):
            obj = None
        return reply.status, obj, bool(rid and reply.getheader("X-Request-ID") == rid)
    finally:
        conn.close()


def meter(key):
    status, obj, _ = fetch(key, "/v1/user/stats")
    if status != 200 or not isinstance(obj, dict):
        raise ValueError("statistics unavailable")
    return int(obj["total_queries"]), Decimal(str(obj["total_cost"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="make one potentially billable request")
    cli.add_argument("--meter", action="store_true", help="also check account aggregates on an idle, isolated account")
    cli.add_argument("--paired", action="store_true", help="exclude city/unit pairs instead of entire cities")
    cli.add_argument("--explicit", action="store_true", help="use the paired rule and restate it in the tool description")
    cli.add_argument("--model", choices=MODELS, default=MODELS[0])
    opt = cli.parse_args()
    opt.paired = opt.paired or opt.explicit
    payload = request(opt.model, opt.paired, opt.explicit)
    if not opt.live:
        print(json.dumps(payload, indent=2))
        return
    key = os.environ.get("ROUTARA_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        cli.error("Set ROUTARA_API_KEY privately for this run.")
    rid = str(uuid.uuid4())
    result = {"model": opt.model, "paired": opt.paired, "explicit": opt.explicit, "client_id": rid, "switch": "unverified",
              "ledger": "unverified", "post_attempts": 0}
    stage = "before_meter"
    try:
        if opt.meter:
            before = meter(key)
        stage = "post"
        result.update(start=utc(), post_attempts=1)
        status, body, echoed = fetch(key, "/v1/chat/completions", payload, rid)
        args = inspect_reply(body, opt.paired) if status == 200 else None
        result.update(end=utc(), status=status, id_echoed=echoed, valid=args is not None, args=args)
        if opt.meter:
            stage = "after_meter"
            time.sleep(3)
            after = meter(key)
            result.update(ledger="account_delta_only", row_delta=after[0] - before[0],
                          cost_delta=str(after[1] - before[1]), sampled=utc())
    except (http.client.HTTPException, OSError, TypeError, KeyError, ValueError, ArithmeticError) as exc:
        result.update(incomplete=stage, error=type(exc).__name__, observed_until=utc())
    print(json.dumps(result, sort_keys=True))
    if result.get("incomplete"):
        raise SystemExit(2)
    if not result.get("valid"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
