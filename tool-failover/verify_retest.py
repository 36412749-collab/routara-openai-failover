"""Check the published December 27 snapshot offline with Python 3.11+.

This checks the supplied observations and their internal consistency.
It does not contact a model, access a customer ledger or run a private gateway.
"""
from collections import Counter
from pathlib import Path
import json


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def main():
    data = json.loads(Path(__file__).with_name("retest.json").read_text("utf-8"))
    cases = data["local_replay"]
    check(len(cases) == 8 and len({x["fixture"] for x in cases}) == 8, "fixture count")
    for x in cases:
        if x["fixture"] in {"wrong", "missing"}:
            old = x["original"]
            check(old["attempts"] == ["A"] and old["http"] == 200
                  and old["bill_jobs"] == 1, "original invalid argument")
        for backup in ("backup_oslo", "backup_lima"):
            r = x[backup]
            ok = x["fixture"] == "good" or backup == "backup_oslo"
            path = ["A"] if x["fixture"] == "good" else ["A", "B"]
            if x["fixture"] == "429" and backup == "backup_lima":
                path.append("A")  # One more primary attempt after a rejected backup.
            check(r["attempts"] == path, "attempt order")
            check((r["http"], r["bill_jobs"], r["city"]) ==
                  ((200, 1, "Oslo") if ok else (503, 0, None)), "replay verdict")

    live = data["live_test"]["requests"]
    keys = {(x["model"], x["transport"], x["test"]) for x in live}
    models = {"openai-gpt-5-4-mini", "anthropic-claude-sonnet-4-6", "google-gemini-3-5-flash"}
    expected = {(m, t, c) for m in models for t in ("JSON", "SSE")
                for c in ("valid", "unsatisfiable")}
    expected |= {("openai-gpt-5-4-mini", t, "bad_definition") for t in ("JSON", "SSE")}
    check(keys == expected and len(live) == len(keys), "coverage")
    for x in live:
        ok = x["test"] == "valid"
        status, result = {
            "valid": (200, "weather(Oslo)"),
            "bad_definition": (400, "invalid_tools"),
            "unsatisfiable": (503, "no_usable_response"),
        }[x["test"]]
        check((x["http"], x["result"]) == (status, result), "response")
        check(x["billing_rows_added"] == x["distinct_settlements_added"] == int(ok),
              "unexpected charge count")
        check(x["hold_released"] and x["balance_changed"] is ok, "wallet result")
    print(f"{len(cases)} local fixtures, two backup responses")
    print("Live HTTP counts", dict(sorted(Counter(r["http"] for r in live).items())))
    print("Live settlements", sum(r["distinct_settlements_added"] for r in live))


if __name__ == "__main__":
    main()
