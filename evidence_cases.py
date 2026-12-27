"""Offline counterexamples for a same-model provider failover claim. Python 3.10+."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from check_trace import classify

# Single changes to a *synthetic* attempt, attempt, settlement sequence.
# These are inputs to an evidence checker, not a list of retryable HTTP statuses.
EDITS = [
    ("reference", (), "provider_changed"),
    ("initial_429", ((0, "status", 429),), "provider_changed"),
    ("two_client_requests", ((0, "request", "another-id"),), "inconclusive"),
    ("same_route", ((0, "provider", "B"),), "same_provider_retry"),
    ("different_model", ((0, "model", "other-model"),), "model_changed"),
    ("partial_output", ((0, "output_started", True),), "unsafe_replay"),
    ("output_unknown", ((0, "output_started", None),), "inconclusive"),
    ("unvalidated_200", ((1, "checked_text", False),), "inconclusive"),
    ("no_200", ((1, "status", 503),), "inconclusive"),
    ("wrong_provider_billed", ((2, "provider", "A"),), "inconclusive"),
    ("wrong_model_billed", ((2, "model", "other-model"),), "inconclusive"),
    ("unknown_provider", ((0, "provider", ""),), "inconclusive"),
    ("unrelated_bill", ((2, "request", "another-id"),), "inconclusive"),
]


def inputs(seed):
    for name, edits, expected in EDITS:
        rows = deepcopy(seed)
        for index, field, value in edits:
            rows[index][field] = value
        yield name, rows, expected
    yield "missing_bill", seed[:2], "inconclusive"
    yield "duplicate_bill_row", seed + [deepcopy(seed[-1])], "inconclusive"
    yield "order_lost", [seed[0], seed[2], seed[1]], "inconclusive"


def run():
    seed = json.loads(Path(__file__).with_name("trace-example.json").read_text(encoding="utf-8"))
    cases = []
    for name, rows, expected in inputs(seed):
        observed = classify(rows)
        cases.append(dict(case=name, observed=observed, expected=expected, passed=observed == expected))
    return cases


if __name__ == "__main__":
    rows = run()
    print(json.dumps(dict(fixture="synthetic", cases=rows), indent=2))
    sys.exit(0 if all(row["passed"] for row in rows) else 1)
