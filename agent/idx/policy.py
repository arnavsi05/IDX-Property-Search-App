import re

from .schema import Search, State

# Only property attributes can reach the API. This additional input guard is
# intentionally conservative. It is not a complete fair housing classifier.
BLOCKED = re.compile(
    r"\b(race|racial|ethnic\w*|religio\w*|christian\w*|muslim\w*|jewish|white\w*|black\w*|"
    r"asian\w*|hispanic\w*|immigrant\w*|national origin|gender|sex\w*|gay|straight|"
    r"disab\w*|handicap\w*|famil\w* status|kids|children|childless|adults only|"
    r"demographics|safe\w*|crime|school ratings?|people like me)\b",
    re.IGNORECASE,
)
FIELDS = {
    "city": r"\b(in|city|location|instead|move to)\b",
    "zipcode": r"zip|\b\d{5}\b",
    "beds": "bed| br\\b",
    "baths": "bath",
    "garage": "garage",
    "propertyType": "house|condo|townhouse|type",
    "excludeType": "house|condo|townhouse|type",
    "status": "status|active|closed|pending",
    "minPrice": "min|floor|above|over|between|from|lower bound",
    "maxPrice": r"max|cap|budget|below|under|cheaper|between|up to|at most|less|price",
    "minSqft": "sq|square|size|area",
    "maxSqft": "sq|square|size|area",
    "minYear": "built|year|construction",
    "maxYear": "built|year|construction",
}
REMOVAL = (
    r"\b(remove|drop|clear|forget|ignore|without|any|no longer|don't need|no minimum|no maximum)\b"
)


class NeedsInput(Exception):
    pass


def merge(old: State, patch: Search, text: str, inventory: dict) -> State:
    hard = old.hard.compact()
    edits = patch.hard.compact()
    for key in patch.remove:
        if not re.search(REMOVAL, text, re.IGNORECASE) or not re.search(
            FIELDS.get(key, "prefer"), text, re.IGNORECASE
        ):
            raise NeedsInput("ambiguous")
        hard.pop(key, None)
    for key, value in edits.items():
        if key in hard and hard[key] != value and not re.search(FIELDS[key], text, re.IGNORECASE):
            raise NeedsInput("ambiguous")
        hard[key] = value
    prefs = list(dict.fromkeys(([] if "prefer" in patch.remove else old.prefer) + patch.prefer))
    preferred = patch.preferCity or (None if "preferCity" in patch.remove else old.preferCity)
    cities = {row["city"].casefold(): row["city"] for row in inventory["locations"]}

    def canonical(value):
        if value.strip().casefold() not in cities:
            raise NeedsInput("location")
        return cities[value.strip().casefold()]

    if preferred:
        preferred = canonical(preferred)
    if "city" in hard:
        hard["city"] = canonical(hard["city"])
    if "zipcode" in hard and not any(
        row["zipcode"] == hard["zipcode"] and row["city"] == hard.get("city", row["city"])
        for row in inventory["locations"]
    ):
        raise NeedsInput("location")
    state = State(hard=hard, prefer=prefs, preferCity=preferred)
    if state.hard.conflict():
        raise NeedsInput("contradiction")
    if not hard and not prefs and not preferred and not patch.remove:
        raise NeedsInput("ambiguous")
    return state
