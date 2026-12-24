"""Reproduce offline comparisons or explicitly authorize a metered evaluation."""

import argparse
import asyncio
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

import httpx

from idx.backend import Backend, inventory
from idx.engine import Engine
from idx.offline import Offline
from idx.provider import VERSION, BudgetExceeded, Paid
from idx.schema import State

from .oracle import cases, reference, snapshot
from .report import report

MODES = ["A", "B", "final", "no_rank", "no_verify"]


def extracted(answer):
    state = answer["state"]
    return {
        **state,
        "hard": {k: v for k, v in state["hard"].items() if v is not None},
        "unverified": answer.get("unverified", []),
    }


def score(case, answers, matches, ids, ms):
    answer = answers[-1]
    stats = [a["stats"] for a in answers]
    expected = case.get("expected")
    actual = [r["property"]["L_ListingID"] for r in answer["results"]]
    top = matches[:5]
    valid = len(set(actual).intersection(matches))
    prior_ok = "prior" not in case or (
        answers[0]["action"] == "results" and extracted(answers[0]) == case["prior"]
    )
    filters = prior_ok and extracted(answer) == expected if expected else None
    reason = case["reason"]
    ranked = bool(expected and (expected["prefer"] or expected["preferCity"]) and top)
    correct = answer["reason"] == reason
    failure = None
    if any(a["action"] == "error" for a in answers):
        failure = "execution"
    elif not prior_ok:
        failure = "prior"
    elif not correct:
        failure = "action"
    elif filters is False:
        failure = "extraction"
    elif expected and answer.get("total") != len(matches):
        failure = "total"
    elif expected and actual != top:
        failure = "ranking" if valid == len(top) else "results"
    elif reason == "details" and actual != [case["expected_id"]]:
        failure = "details"
    elif not expected and reason != "details" and actual:
        failure = "unexpected_rows"

    def total(key):
        return sum(s[key] for s in stats)

    return {
        "id": case["id"],
        "category": case["category"],
        "success": failure is None,
        "failure": failure,
        "expected": reason,
        "actual": answer["reason"],
        "filters": filters,
        "needed": len(top),
        "returned": len(actual),
        "valid": valid,
        "complete": len(set(top).intersection(actual)),
        "ranked": ranked,
        "ranking": actual == top if ranked else None,
        "fabrications": sum(
            item["property"]["L_ListingID"] not in ids for a in answers for item in a["results"]
        ),
        "unrecovered": any(a["stats"]["invalid"] and a["action"] == "error" for a in answers),
        "models": total("models"),
        "tools": total("tools"),
        "invalid": total("invalid"),
        "retries": total("retries"),
        "tokens": total("tokens"),
        "usd": total("usd"),
        "ms": round(ms, 3),
        "trace": stats,
    }


async def run(args):
    dataset = cases(args.split)
    db, ids, fingerprint = snapshot()
    if fingerprint != "8c554ee98ff62b40bd2b7e8f1cb50003aeaf14e9e8a7bb88cb5922f9b9b29d79":
        raise SystemExit("Unexpected synthetic snapshot. Reseed or review the new snapshot.")
    modes = MODES[:3] if args.paid else MODES
    async with (
        httpx.AsyncClient(base_url="http://127.0.0.1:5051", trust_env=False, timeout=3) as client,
        httpx.AsyncClient(timeout=12, trust_env=False) as remote,
    ):
        catalog = await inventory(client)
        provider = Paid(remote, args.limit) if args.paid else Offline()
        engine = Engine(provider, Backend(client), catalog)
        run = {
            "model": provider.name,
            "prompt": VERSION,
            "paid": args.paid,
            "temperature": 0,
            "price_per_million": getattr(provider, "prices", None),
            "snapshot": fingerprint,
            "split": args.split,
            "cases_hash": hashlib.sha256(json.dumps(dataset).encode()).hexdigest(),
            "limits": [engine.model_limit, engine.tool_limit, engine.deadline],
            "runs": {mode: [] for mode in modes},
        }
        for i, case in enumerate(dataset):
            matches = reference(db, case["expected"]) if "expected" in case else []
            if "expected" in case and bool(matches) != (case["reason"] == "results"):
                raise ValueError(case["id"] + " ground truth mismatch")
            # Rotate order to distribute cold-cache effects across variants.
            pivot = i % len(modes)
            for mode in modes[pivot:] + modes[:pivot]:
                state = State()
                answers = []
                start = perf_counter()
                for text in case["turns"]:
                    answer = await engine.run(text, state, mode)
                    answers.append(answer)
                    state = State.model_validate(answer["state"])
                elapsed = 1000 * (perf_counter() - start)
                run["runs"][mode].append(score(case, answers, matches, ids, elapsed))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(run, indent=2), encoding="utf8")
    print(report(run))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "heldout"], default="heldout")
    parser.add_argument("--out", type=Path, default=Path("runs/offline.json"))
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--approve-charges", action="store_true")
    parser.add_argument("--limit", type=float)
    args = parser.parse_args()
    if args.paid:
        if (
            not args.approve_charges
            or not args.limit
            or not math.isfinite(args.limit)
            or args.limit <= 0
        ):
            parser.error("Paid evaluation requires --approve-charges and --limit USD")
        if args.out == Path("runs/offline.json"):
            args.out = Path("runs/paid.json")
    try:
        asyncio.run(run(args))
    except BudgetExceeded:
        raise SystemExit("Budget exhausted or usage outside configured limits. Stopped.") from None


if __name__ == "__main__":
    main()
