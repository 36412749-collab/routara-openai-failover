"""Reconcile two published snapshots with Python 3.11+. No network or keys."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(value, message):
    if not value:
        raise ValueError(message)


def verify(trace, baseline):
    live = baseline["live_test"]
    rows = live["requests"]
    check(len(rows) == 14 and baseline["date_utc"] == trace["date_utc"], "snapshot mismatch")
    schema = live["parameters"]
    check("city" in schema["required"] and live["variations"]["unsatisfiable"]["maxProperties"] == 0,
          "the negative control must be unsatisfiable")
    expected = {i for i, r in enumerate(rows, 1) if r["test"] == "unsatisfiable"}
    seen = set()
    modes = set()
    models = {"google-gemini-3-5-flash", "openai-gpt-5-4-mini", "anthropic-claude-sonnet-4-6"}
    for t in trace["records"]:
        i = t["retest_row"]
        check(type(i) is int and i in expected and i not in seen, "unexpected or repeated input row")
        seen.add(i)
        row = rows[i-1]
        label = (t["requested_model"], t["transport"])
        check(label == (row["model"], row["transport"]), "request differs from retest")
        modes.add(label)
        attempts = t["attempts"]
        check(len(attempts) == 2, "expected two upstream attempts")
        check(len({a["route"] for a in attempts}) == 2 and all(a["route"] for a in attempts),
              "expected two distinct route labels")
        last = 0
        for ordinal, a in enumerate(attempts, 1):
            check(a["attempt"] == ordinal and a["model"] == row["model"], "changed model or order")
            check(a["status"] == 200 and a["unusable"] is True and a["committed"] is False,
                  "unexpected upstream status or response already committed")
            check(last < a["schema_rejection_ms"] <= a["attempt_end_ms"] <= t["client_ms"],
                  "events out of order or outside request")
            last = a["attempt_end_ms"]
        check(t["client_http"] == row["http"] == 503 and
              t["client_error"] == row["result"] == "no_usable_response" and
              t["tool_calls_delivered"] == 0, "unexpected client outcome")
        check(t["billing_rows_added"] == row["billing_rows_added"] == 0 and
              t["settlements_added"] == row["distinct_settlements_added"] == 0 and
              t["balance_changed"] is row["balance_changed"] is False and
              t["hold_released"] is row["hold_released"] is True, "wallet inconsistency")
    check(len(seen) == 6 and seen == expected and modes == {(m,t) for m in models for t in ("JSON","SSE")},
          "missing input, model or transport")
    return len(seen)


if __name__ == "__main__":
    def read(path):
        return json.loads((ROOT / path).read_text(encoding="utf8"))

    count = verify(read("rejected_routes.json"), read("retest.json"))
    print(f"{count} matched cases, {count * 2} upstream 200 responses. Each case kept one model across two routes.")
    print("All six ended in 503 with zero new settlements. Successful live recovery was not tested.")
    print("Checks supplied records only. No access to private logs or billing systems.")
