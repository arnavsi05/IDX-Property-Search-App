import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean


def rate(n, d):
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "N/A (0 eligible)"


def metrics(rows):
    supported = [r for r in rows if r["filters"] is not None]
    positive = [r for r in rows if r["needed"]]
    unclear = [
        r
        for r in rows
        if r["expected"]
        in ("contradiction", "ambiguous", "location", "missing_budget", "unsupported")
    ]
    zeros = [r for r in rows if r["expected"] == "empty"]
    faults = [r for r in rows if r["invalid"]]
    ranking = [r for r in rows if r["ranked"]]
    times = sorted(r["ms"] for r in rows)

    def acc(subset, field="success"):
        return rate(sum(r[field] for r in subset), len(subset))

    def ratio(field, subset=rows):
        return rate(sum(r[field] for r in subset), len(subset))

    def avg(key):
        return f"{mean(r[key] for r in rows):.3f}"

    return {
        "Task success": acc(rows),
        "Supported search success": acc(supported),
        "Hard constraints (slots)": rate(
            sum(r["valid"] for r in positive),
            sum(max(r["needed"], r["returned"]) for r in positive),
        ),
        "Top-five completeness": rate(
            sum(r["complete"] for r in positive), sum(r["needed"] for r in positive)
        ),
        "Exact extraction": acc(supported, "filters"),
        "Invalid calls": rate(sum(r["invalid"] for r in rows), sum(r["models"] for r in rows)),
        "Unrecovered invalid calls (cases)": ratio("unrecovered"),
        "Recovery to success": acc(faults),
        "Clarification (exact reason)": acc(unclear),
        "Zero results": acc(zeros),
        "Exact ranking": acc(ranking, "ranking"),
        "Mean model / HTTP calls": avg("models") + " / " + avg("tools"),
        "p50 / p95 ms": " / ".join(
            f"{times[math.ceil(p * len(times)) - 1]:.2f}" for p in (0.5, 0.95)
        ),
        "Mean tokens / estimated USD": avg("tokens")
        + " / "
        + f"{mean(r['usd'] for r in rows):.7f}",
        "IDs outside snapshot": str(sum(r["fabrications"] for r in rows)),
    }


def report(data):
    runs = data["runs"]
    table = {k: metrics(v) for k, v in runs.items()}
    lines = [
        "# "
        + ("Paid provider" if data["paid"] else "Offline rules, no LLM")
        + " · "
        + data["split"],
        "",
        f"Model `{data['model']}`, prompt `{data['prompt']}`, snapshot `{data['snapshot'][:12]}`.",
        "",
        "Metric | " + " | ".join(runs),
        "---|" + "---|" * len(runs),
    ]
    for k in table["final"]:
        lines.append(k + " | " + " | ".join(values[k] for values in table.values()))
    final = runs["final"]
    n = len(final)
    passed = sum(r["success"] for r in final)
    p = passed / n
    z = 1.96
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    radius = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    lines += [
        "",
        f"Final success Wilson 95% interval {100 * (center - radius):.1f}% to {100 * (center + radius):.1f}%.",
        "This interval describes a sample of this size under independent sampling. The authored scenarios are not a random sample of users.",
        "",
    ]
    for mode in runs:
        if mode == "final":
            continue
        for key in ["success", "unrecovered"]:
            old = sum(r[key] for r in runs[mode])
            new = sum(r[key] for r in final)
            relative = f"{100 * (new - old) / old:+.1f}%" if old else "undefined (zero baseline)"
            lines.append(
                f"- From {mode} to final, {key} changed from {old} to {new} of {n}, {(new - old) * 100 / n:+.1f} pp, relative change {relative}."
            )
    lines += ["", "## Final failures", ""]
    for kind, count in Counter(r["failure"] for r in final if r["failure"]).most_common():
        examples = ", ".join(r["id"] for r in final if r["failure"] == kind)
        lines.append(f"- {kind} ({count}) — {examples}")
    recovered = [r["id"] for r in final if r["invalid"] and r["success"]]
    lines += ["", "Recovered invalid-call cases " + (", ".join(recovered) or "— none") + ".", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    data = json.loads(args.file.read_text(encoding="utf8"))
    markdown = report(data)
    if args.markdown:
        args.markdown.write_text(markdown, encoding="utf8")
    print(markdown)
    if args.compare:
        old = json.loads(args.compare.read_text(encoding="utf8"))
        if any(data[k] != old[k] for k in ("cases_hash", "snapshot", "paid")):
            raise SystemExit("Incompatible datasets or provider classes")
        previous = {r["id"] for r in old["runs"]["final"] if r["success"]}
        new = {r["id"] for r in data["runs"]["final"] if r["success"]}
        print("Regressions", sorted(previous - new), "Improvements", sorted(new - previous))


if __name__ == "__main__":
    main()
