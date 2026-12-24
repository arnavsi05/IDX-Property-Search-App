import operator

from pydantic import Field, ValidationError

from .schema import Home, State, Strict


class Listing(Strict):
    L_ListingID: str = Field(pattern=r"^SYN\d{6}$")
    L_City: str
    L_Zip: str
    L_Address: str
    L_SystemPrice: int = Field(ge=0)
    L_Keyword2: int | None
    LM_Dec_3: float | None
    LM_Int2_3: int | None
    YearBuilt: int | None
    GarageYN: int | None = Field(ge=0, le=1)
    L_Type_: Home
    LotSizeAcres: float | None
    StandardStatus: str


CHECKS = {
    "city": ("L_City", operator.eq),
    "zipcode": ("L_Zip", operator.eq),
    "minPrice": ("L_SystemPrice", operator.ge),
    "maxPrice": ("L_SystemPrice", operator.le),
    "beds": ("L_Keyword2", operator.ge),
    "baths": ("LM_Dec_3", operator.ge),
    "minSqft": ("LM_Int2_3", operator.ge),
    "maxSqft": ("LM_Int2_3", operator.le),
    "minYear": ("YearBuilt", operator.ge),
    "maxYear": ("YearBuilt", operator.le),
    "garage": ("GarageYN", operator.eq),
    "propertyType": ("L_Type_", operator.eq),
    "excludeType": ("L_Type_", operator.ne),
    "status": ("StandardStatus", operator.eq),
}
RANKS = {
    "newer": "YearBuilt",
    "larger": "LM_Int2_3",
    "garage": "GarageYN",
    "lot": "LotSizeAcres",
    "cheaper": "L_SystemPrice",
}


def verify(row, state: State, check=True):
    if not isinstance(row, dict):
        return None
    try:
        # Deliberately discard all free text including L_Remarks before processing.
        facts = Listing.model_validate({k: row.get(k) for k in Listing.model_fields}).model_dump()
    except ValidationError:
        return None
    reasons = {}
    if check:
        for key, wanted in state.hard.compact().items():
            column, compare = CHECKS[key]
            value = facts[column]
            if value is None or not compare(value, wanted):
                return None
            reasons[key] = value
    return {"property": facts, "matched": reasons}


def rank(rows, state):
    def score(item):
        facts = item["property"]
        order = []
        prefs = {}
        if state.preferCity:
            prefs["preferredCity"] = facts["L_City"] == state.preferCity
            order.append(not prefs["preferredCity"])
        for key in state.prefer:
            value = facts[RANKS[key]]
            prefs[key] = value
            order.append(float("inf") if value is None else value if key == "cheaper" else -value)
        item["preferences"] = prefs
        return (*order, facts["L_ListingID"])

    return sorted(rows, key=score)[:5]
