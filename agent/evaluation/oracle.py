"""Reference implementation. No agent, provider, or Express query-builder imports."""

import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE.parents[1] / "database" / "synthetic.sqlite"
COUNTS = {
    "simple": 40,
    "multiple": 40,
    "ambiguous": 25,
    "invalid": 20,
    "preference": 25,
    "zero": 20,
    "turn": 20,
    "unsupported": 10,
}
WHERE = {
    "city": "L_City =",
    "zipcode": "L_Zip =",
    "propertyType": "L_Type_ =",
    "excludeType": "L_Type_ !=",
    "status": "StandardStatus =",
    "beds": "L_Keyword2 >=",
    "baths": "LM_Dec_3 >=",
    "garage": "GarageYN =",
    "minYear": "YearBuilt >=",
    "maxYear": "YearBuilt <=",
    "minSqft": "LM_Int2_3 >=",
    "maxSqft": "LM_Int2_3 <=",
    "minPrice": "L_SystemPrice >=",
    "maxPrice": "L_SystemPrice <=",
}
ORDER = {
    "garage": "GarageYN DESC",
    "larger": "LM_Int2_3 DESC",
    "cheaper": "L_SystemPrice",
    "newer": "YearBuilt DESC",
    "lot": "LotSizeAcres DESC",
}


def cases(split):
    return [
        json.loads(line)
        for line in (HERE / (split + ".jsonl")).read_text(encoding="utf8").splitlines()
    ]


def reference(db, label):
    hard = label["hard"]
    sql = "SELECT L_ListingID FROM rets_property"
    params = list(hard.values())
    if hard:
        sql += " WHERE " + " AND ".join(WHERE[k] + " ?" for k in hard)
    order = []
    if label["preferCity"]:
        order.append("CASE WHEN L_City=? THEN 0 ELSE 1 END")
        params.append(label["preferCity"])
    order.extend(ORDER[k] for k in label["prefer"])
    sql += " ORDER BY " + ",".join([*order, "L_ListingID"])
    return [r[0] for r in db.execute(sql, params)]


def snapshot():
    db = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)
    digest = hashlib.sha256()
    ids = set()
    for row in db.execute("SELECT * FROM rets_property ORDER BY L_ListingID"):
        ids.add(row[0])
        digest.update(json.dumps(row).encode())
    assert len(ids) == 53000 and all(i.startswith("SYN") for i in ids)
    return db, ids, digest.hexdigest()


def validate(db, dataset):
    assert len({r["id"] for r in dataset}) == len(dataset)
    for case in dataset:
        assert ("prior" in case) == (len(case["turns"]) == 2)
        if "prior" in case:
            assert reference(db, case["prior"]), case
        if "expected" in case:
            ids = reference(db, case["expected"])
            assert bool(ids) == (case["reason"] == "results"), case


if __name__ == "__main__":
    db, ids, fingerprint = snapshot()
    print(fingerprint)
    held, dev = cases("heldout"), cases("dev")
    assert Counter(c["category"] for c in held) == COUNTS
    validate(db, held + dev)
    print("Validated", len(held), "held out and", len(dev), "dev cases")
