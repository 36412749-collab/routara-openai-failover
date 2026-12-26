"""Inspect OpenAI SDK cross-model fallback. The default is fully offline."""
import argparse
import json
import os
import sys

import httpx2
from openai import APIConnectionError, APIStatusError, OpenAI

PRIMARY = "deepseek-deepseek-r1-0528-qwen3-8b"
BACKUP = "openai-gpt-5-4-mini"
BASE = "https://api.routara.ai/v1"
PROMPT = "Reply only with ROUTE_OK"


def simulate(req):
    """Two illustrative HTTP fixtures. No network traffic or inference."""
    original = json.loads(req.content)["model"]
    alternate = req.headers.get("X-Fallback-Models")
    if not alternate:
        return httpx2.Response(503, json={"error": {
            "message": "Fixture: no eligible route", "type": "model_not_available",
            "code": "model_not_available"}})
    return httpx2.Response(
        200, headers={"x-routara-requested-model": original,
                      "x-routara-routed-model": alternate},
        json={"id": "fixture", "object": "chat.completion", "created": 0,
              "model": alternate, "choices": [{"index": 0, "finish_reason": "stop",
              "message": {"role": "assistant", "content": "ROUTE_OK"}}]})


def attempt(client, primary, fallback=None):
    headers = {"X-Fallback-Models": fallback} if fallback else {}
    try:
        raw = client.chat.completions.with_raw_response.create(
            model=primary, messages=[{"role": "user", "content": PROMPT}],
            extra_headers=headers, stream=False, max_tokens=128)
        body = raw.parse()
    except APIStatusError as exc:
        # Echo neither the error payload nor the request headers.
        return {"status": exc.status_code,
                "error": "model_not_available" if exc.code == "model_not_available" else "other"}
    except APIConnectionError:
        return {"status": None, "error": "connection_failed"}
    text = body.choices[0].message.content if body.choices else None
    return {"status": raw.status_code, "requested": primary,
            "request_header": raw.headers.get("x-routara-requested-model"),
            "route_header": raw.headers.get("x-routara-routed-model"),
            "returned": body.model, "expected_text": (text or "").strip() == "ROUTE_OK"}


def compare(client, primary=PRIMARY, backup=BACKUP):
    first = attempt(client, primary)
    result = {"A": first, "outcome": "inconclusive"}
    if first != {"status": 503, "error": "model_not_available"}:
        return result
    second = attempt(client, primary, backup)
    result["B"] = second
    if (second["status"] == 200 and second["expected_text"]
            and second["request_header"] == primary
            and second["route_header"] == second["returned"] == backup):
        result["outcome"] = "fallback_observed"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Make up to two real, potentially billable requests")
    parser.add_argument("--primary", default=PRIMARY)
    parser.add_argument("--backup", default=BACKUP)
    args = parser.parse_args()
    if args.primary == args.backup:
        parser.error("Choose two different model IDs")
    for value in (args.primary, args.backup):
        if not value or not value.isascii() or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_/" for c in value):
            parser.error("Provide a single catalog ID per flag")
    key = os.environ.get("ROUTARA_API_KEY") if args.live else "offline-fixture"
    if not key:
        parser.error("Set ROUTARA_API_KEY for live mode")
    # No redirects, no automatic credential discovery and no SDK retries.
    mode = "live" if args.live else "offline-fixtures"
    http = httpx2.Client(transport=None if args.live else httpx2.MockTransport(simulate),
                         follow_redirects=False, timeout=45.0)
    with OpenAI(api_key=key, base_url=BASE, timeout=45.0, max_retries=0, http_client=http) as client:
        result = compare(client, args.primary, args.backup)
    print(json.dumps({"mode": mode, **result}, indent=2))
    return 0 if result["outcome"] == "fallback_observed" else 2


if __name__ == "__main__":
    sys.exit(main())
