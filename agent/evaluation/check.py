"""CI regression check. Store only the reference outcomes, never local timing thresholds."""

import json
from pathlib import Path

from .oracle import COUNTS, HERE


def check():
    data = json.loads(Path("runs/offline.json").read_text(encoding="utf8"))
    reference = json.loads((HERE / "offline-reference.json").read_text(encoding="utf8"))
    assert not data["paid"] and data["model"] == "offline-rules-v1"
    assert data["cases_hash"] == reference["cases_hash"]
    assert data["snapshot"] == reference["snapshot"]
    for mode, rows in data["runs"].items():
        assert len(rows) == sum(COUNTS.values())
        assert all(not r["fabrications"] and not r["usd"] for r in rows)
        assert all(r["failure"] != "execution" for r in rows)
        failed = {r["id"] for r in rows if not r["success"]}
        regressions = failed - set(reference["failures"][mode])
        assert not regressions, (mode, sorted(regressions))
    print("Offline regression check passed")


if __name__ == "__main__":
    check()
