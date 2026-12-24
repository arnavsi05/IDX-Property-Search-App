from collections import Counter

from evaluation.oracle import COUNTS, cases
from evaluation.report import metrics


def test_splits():
    held, dev = cases("heldout"), cases("dev")
    assert Counter(r["category"] for r in held) == COUNTS
    assert not {s for r in held for s in r["turns"]}.intersection(
        s for r in dev for s in r["turns"]
    )


def test_empty_answer_does_not_pass():
    failed = {
        "success": False,
        "expected": "results",
        "actual": "empty",
        "needed": 5,
        "returned": 0,
        "valid": 0,
        "complete": 0,
        "filters": False,
        "ranked": False,
        "invalid": 0,
        "models": 1,
        "tools": 1,
        "unrecovered": False,
        "tokens": 0,
        "usd": 0,
        "ms": 10,
        "fabrications": 0,
    }
    m = metrics([failed])
    assert m["Hard constraints (slots)"] == "0/5 (0.0%)"
    assert m["Top-five completeness"] == "0/5 (0.0%)"
