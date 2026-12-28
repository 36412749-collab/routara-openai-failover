"""Offline consistency checks for the operator's published sample, plus optional local comparisons."""
import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

base = Path(__file__).resolve().parent


def read(name):
    return json.loads((base / name).read_text(encoding="utf-8"))


def clock(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def check_args(args, rule):
    return (isinstance(args, dict) and set(args) == {"city", "unit"}
            and all(args[k] in v["enum"] for k, v in rule["properties"].items())
            and not all(args[k] in v["enum"] for k, v in rule["not"]["properties"].items()))


def live():
    rule = read("fixture.json")["tools"][0]["function"]["parameters"]
    data = read("live.json")
    rows = data["rows"]
    assert len(rows) == 9 and len(data["recheck"]) == 2
    charges = set()
    totals = {}
    for i, x in enumerate(rows):
        assert x["n"] == i + 1
        assert x["model"] == ("openai-gpt-5-4-mini", "anthropic-claude-sonnet-4-6", "google-gemini-3-5-flash")[i % 3]
        assert x["posts"] == x["ingress"] == x["holds_started"] == 1 and x["echoed"]
        start, end = clock(x["utc"]), clock(x["end"])
        assert start < end and (i == 0 or clock(rows[i-1]["end"]) < start)
        ok = x["http"] == 200
        assert check_args(x["args"], rule) == ok and (ok or x["args"] is None)
        failures, bills = x["failed_before_delivery"], x["settlements"]
        assert len(bills) == int(ok)
        assert x["distinct_route_groups"] == len(failures) + len(bills) <= 2
        assert x["requested_model_preserved"] and (ok or len(failures) == 2)
        events = [clock(t["utc"]) for t in failures + bills]
        assert events == sorted(events) and all(start <= t <= end for t in events)
        assert all((f["http"] == 200) == f["rejected_200"] for f in failures)
        assert x["rules"] == ["not" for f in failures if f["rejected_200"]]
        for bill in bills:
            assert bill["ref_hash"] not in charges and Decimal(bill["usd"]) > 0
            charges.add(bill["ref_hash"])
        result = ("failed" if not ok else "direct" if not failures else
                  "schema recovery" if x["rules"] else "HTTP recovery")
        totals[result] = totals.get(result, 0) + 1
        print(x["n"], x["model"], x["http"], result, len(bills), "debit(s)")
    assert totals == {"direct": 3, "failed": 3, "HTTP recovery": 2, "schema recovery": 1}
    usd = Decimal(0)
    for subset, check in zip((rows[:1], rows[1:]), data["recheck"]):
        bills = [b for x in subset for b in x["settlements"]]
        assert len(bills) == check["settled"] == check["distinct_sid"]
        assert clock(check["rechecked"]) > clock(subset[-1]["end"]) and Decimal(check["held"]) == 0
        total = sum((Decimal(b["usd"]) for b in bills), Decimal(0))
        assert total == Decimal(check["usd"])
        usd += total
    assert len(charges) == 6 and usd == Decimal("0.0188055")
    print("Live sample:", len(charges), "distinct reference hashes, USD", usd)


def local():
    data = read("local.json")
    for route, rows in data["runs"].items():
        assert len(rows) == 9
        assert {x["case"] for x in rows} == {"good","503","429","400","empty","missing","wrong","malformed","both"}
        for x in rows:
            case, trace = x["case"], x["trace"]
            assert all(t["schema"] and t["choice"] and t.get("expectedAlias", True) for t in trace)
            assert trace[0]["http"] == (int(case) if case.isdigit() else 200)
            if len(trace) > 1:
                assert trace[1]["http"] == 200
            if case == "good":
                want = "A", 200, "valid"
            elif case == "400" and route == "portkey":
                want = "A", 400, "HTTP error"
            elif case.isdigit():
                want = "AB", 200, "valid"
            elif route == "routara":
                want = ("AB", 503, "HTTP error") if case == "both" else ("AB", 200, "valid")
            else:
                want = "A", 200, {"empty": "no call", "malformed": "unparseable"}.get(case, "invalid args")
            got = "".join(t["target"] for t in trace), x["http"], x["verdict"]
            assert got == want, (route, case, got, want)
            if route == "routara":
                assert x["queue"] == int(x["http"] == 200)
    for filename in sys.argv[1:]:
        own = json.loads(Path(filename).read_text(encoding="utf-8"))
        extra = own.get("portkey_fallback_codes") == [400, 429, 503]
        assert len(own["runs"]) == (9 if extra else 18)
        assert own["litellm"] == data["litellm"] and own["portkey"] == data["portkey"]
        for key in (["portkey"] if extra else ["portkey","litellm"]):
            found = [{k:v for k,v in r.items() if k != "route"} for r in own["runs"] if r["route"] == key]
            assert found == data["runs"]["portkey_400" if extra else key], (filename, key, "difference")
        print("Matched local run:", filename)
    print("Published local traces consistent. Provenance and live billing require an external check.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions.")
    live()
    local()
