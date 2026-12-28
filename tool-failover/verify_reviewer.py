"""Offline consistency checks for the supplied, operator-reported samples."""
from collections import Counter
import hashlib
from decimal import Decimal
import json
from pathlib import Path

from reviewer import MODELS, inspect_reply, request


def require(condition, row):
    if not condition:
        raise ValueError("inconsistent evidence in " + str(row))


def validate(evidence):
    counts = Counter()
    refs = set()
    total = Decimal(0)
    explicit = evidence.get("fixture") == "explicit"
    paired = explicit or evidence.get("fixture") == "paired"
    rows = evidence["requests"]
    require(len(rows) == evidence["count"] and len(rows) > 0, "request total")
    for n, item in enumerate(rows, 1):
        checks = item["unsuccessful"]
        bill = item["settlements"]
        resp = item["client"]
        require(item["n"] == n and item["model"] in MODELS, n)
        digest = hashlib.sha256(json.dumps(request(item["model"], paired, explicit)).encode()).hexdigest()
        require(item["request_body_sha256"] == digest, n)
        require(item["ingress"] == 1 and item["holds"] == 1 and item["all_same_model_route_ids"] is True, n)
        groups = [x["group"] for x in checks] + [x["group"] for x in bill]
        require(groups in (["A"], ["A", "B"]), n)
        for attempt in checks:
            require(attempt["before_delivery"] is True, n)
            require((attempt["status"], attempt["rejection"]) in [(200, "not"), (400, None), (200, "unspecified_unusable")], n)
        if resp["status"] == 200:
            args = resp["validated_arguments"]
            # Recheck the redacted argument pair under the exact same fixture.
            tool = {"type": "function", "function": {"name": "weather", "arguments": json.dumps(args)}}
            choice = {"finish_reason": "tool_calls", "message": {"tool_calls": [tool]}}
            require(args is not None and inspect_reply({"choices": [choice]}, paired) == args, n)
            require(len(bill) == 1 and item["reconciles"] == 1, n)
            ref = bill[0]["reference"]
            charge = Decimal(bill[0]["usd"])
            require(ref and ref not in refs and charge > 0, n)
            refs.add(ref)
            total += charge
            category = ("schema_recovery" if checks[0]["status"] == 200 else "http_recovery") if checks else "direct"
        else:
            require(resp == {"status": 503, "validated_arguments": None}, n)
            require(len(checks) == 2 and all(x["status"] == 200 for x in checks), n)
            require(not bill and item["reconciles"] == 0, n)
            require(checks[0]["rejection"] == "not", n)
            category = "both_rejected" if checks[1]["rejection"] == "not" else "second_unclassified"
        require(category == item["outcome"], n)
        counts[category] += 1
    ledger = evidence["ledger"]
    require(ledger["posted"] == ledger["distinct_settlements"] == len(refs), "posted count")
    require(Decimal(ledger["settled_usd"]) == total, "total charges")
    require(Decimal(ledger["opening_usd"]) - Decimal(ledger["closing_usd"]) == total, "balance")
    require(Decimal(ledger["frozen_usd"]) == 0, "holds")
    require(dict(counts) == evidence["outcomes"], "outcomes")
    return {"outcomes": dict(counts), "charges": len(refs), "usd": str(total)}


def compare(before, after):
    a = validate(before)
    b = validate(after)
    require([t["request_body_sha256"] for t in before["requests"]] ==
            [t["request_body_sha256"] for t in after["requests"]], "identical request order")
    return {"first_batch": a, "replay": b}


if __name__ == "__main__":
    def read(path):
        return json.loads(Path(__file__).with_name(path).read_text(encoding="utf-8"))
    outcome = compare(read("reviewer-traces.json"), read("reviewer-replay.json"))
    joint = read("reviewer-paired.json")
    require(joint["fixture"] == "paired", "paired fixture")
    outcome["paired"] = validate(joint)
    last = read("reviewer-explicit.json")
    require(last["fixture"] == "explicit", "explicit fixture")
    outcome["explicit"] = validate(last)
    require([r["model"] for r in joint["requests"]] == [r["model"] for r in last["requests"]], "matched model order")
    print(json.dumps(outcome, sort_keys=True))
