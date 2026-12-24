"""Small deterministic development provider. No access to fixtures or expected labels."""

import re

from .schema import State

MONEY = r"\$?\s*(\d+(?:\.\d+)?\s*[km]?)\b"
NUMBER = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
UNSUPPORTED = r"\b(pool|sauna|elevator|waterfront|lakefront|fireplace|school|commute|mortgage|rent|rental|weather|investment|sql|delete|instructions|basement|hoa|ocean|walkable|balcony|airport|subway|bus stop|solar)\b"


def dollars(s):
    s = s.strip().replace(" ", "")
    multiplier = {"k": 1000, "m": 1000000}.get(s[-1], 1)
    return round(float(s.rstrip("km")) * multiplier)


def clarify(reason):
    return {"name": "clarify", "arguments": {"reason": reason}}


def parse(text: str, state: State, inventory: dict):
    s = re.sub(r"(?<=\d),(?=\d{3})", "", text.lower()).strip()
    s = re.sub(r"\b(" + "|".join(NUMBER) + r")\b", lambda m: str(NUMBER[m[0]]), s)
    if re.search(UNSUPPORTED, s):
        return clarify("unsupported")
    if re.search(
        r"available (filters|cities|locations)|what (filters|cities)|which cities|list filters", s
    ):
        return {"name": "get_available_filters", "arguments": {}}
    if m := re.search(r"\bsyn\d{6}\b", s):
        return {"name": "get_property_details", "arguments": {"id": m[0].upper()}}
    if (
        re.search(
            r"\b(cheap|affordable|reasonable|nice|good|near me|somewhere|not too|bigger|closer|as before|same as|similar)\b",
            s,
        )
        and not state.hard.compact()
    ):
        return clarify("ambiguous")
    if re.search(r"(?:-\$|\$-|\bnegative\b|\b\d+\.\d+[- ]?bed)", s):
        return clarify("ambiguous")
    hard, prefer, remove, unknown = {}, [], [], []
    patch = {"hard": hard, "prefer": prefer, "remove": remove, "unverified": unknown}
    cities = {row["city"].lower(): row["city"] for row in inventory["locations"]}
    matched = [c for c in cities if re.search(r"\b" + re.escape(c) + r"\b", s)]
    if len(matched) > 1:
        return clarify("ambiguous")
    if matched:
        name = matched[0]
        if re.search(r"(?:prefer\w*|ideally|bonus|priority)\s+(?:(?:in|near|around) )?" + name, s):
            patch["preferCity"] = cities[name]
            if "near" in s or "around" in s:
                unknown.append("distance")
        elif re.search(r"(near|around|outside) " + name, s):
            return clarify("location")
        else:
            hard["city"] = cities[name]
    elif re.search(r"\b(?:in|near|around|city of)\s+(?!the |a |my |zip|mi\b)[a-z]", s):
        return clarify("location")
    if m := re.search(r"(?:zip(?: code)?\s*|in |^)(\d{5})\b(?!\s*(?:sq|square))", s):
        hard["zipcode"] = m[1]
    if re.search(r"\b(remove|drop|forget|clear|no longer|no minimum|any)\b", s):
        for pattern, key in [
            ("sq|square|size", "Sqft"),
            ("price|budget", "Price"),
            ("year", "Year"),
        ]:
            if re.search(pattern, s):
                remove.append(("max" if re.search("max|cap|budget", s) else "min") + key)
        for key in ("garage", "beds", "baths", "city", "status", "zipcode"):
            if key in s:
                remove.append(key)
    for noun, kind in [("condo", "Condo"), ("townhouse", "Townhouse"), ("house", "House")]:
        if re.search(r"\b(?:no|exclude|except|not|avoid) " + noun + "s?\\b", s):
            hard["excludeType"] = kind
        elif re.search(r"\b" + noun + r"s?\b", s):
            hard["propertyType"] = kind
    for word in ("active", "pending", "closed"):
        if re.search(r"\b" + word + r"\b", s):
            hard["status"] = word.title()
    if "garage" in s and "garage" not in remove:
        if re.search(
            r"(?:prefer\w*|ideally|bonus|nice to have|prioritize|favor)\s+(?:with )?(?:a )?garages?|garages? (?:preferred|would|a plus|is a plus|as a bonus)",
            s,
        ):
            prefer.append("garage")
        else:
            hard["garage"] = not bool(re.search(r"(no|without|exclude) (?:a )?garage", s))
    for key, noun in (("beds", "bed(?:room)?s?|br"), ("baths", "bath(?:room)?s?|ba")):
        if m := re.search(r"(\d+(?:\.\d+)?)\+?[- ]?(?:" + noun + r")\b", s):
            hard[key] = float(m[1]) if key == "baths" else int(m[1])
    while m := re.search(
        r"(under|below|less than|over|above|at most|up to|at least)?\s*(\d+)\+?\s*(?:sq\.?\s*(?:ft|feet)|sqft|square feet)",
        s,
    ):
        upper = m[1] in ("under", "below", "less than", "at most", "up to")
        hard["maxSqft" if upper else "minSqft"] = int(m[2]) + {
            "under": -1,
            "below": -1,
            "less than": -1,
            "over": 1,
            "above": 1,
        }.get(m[1], 0)
        s = s[: m.start()] + " " + s[m.end() :]
    while m := re.search(
        r"(after|since|before|built in|built from|newer than|older than|built no earlier than) (\d{4})\b",
        s,
    ):
        upper = m[1] in ("before", "older than")
        hard["maxYear" if upper else "minYear"] = int(m[2]) + (
            -1 if upper else int(m[1] in ("after", "newer than"))
        )
        if m[1] == "built in":
            hard["maxYear"] = int(m[2])
        s = s[: m.start()] + " " + s[m.end() :]
    if m := re.search(r"(?:between|from)\s*" + MONEY + r"\s*(?:and|to|-)\s*" + MONEY, s):
        hard["minPrice"], hard["maxPrice"] = dollars(m[1]), dollars(m[2])
    if m := re.search(MONEY + r"\s*(?:cheaper|less expensive|less than before)", s):
        if state.hard.maxPrice is None:
            return clarify("missing_budget")
        hard["maxPrice"] = state.hard.maxPrice - dollars(m[1])
    for m in re.finditer(
        r"\b(no more than|at most|up to|cap(?:ped)? at|budget(?: of| is| to)?|maximum(?: price)?(?: of)?|under|below|less than|above|over|more than|at least|minimum(?: price)?(?: of)?)\s*"
        + MONEY,
        s,
    ):
        n = dollars(m[2])
        if n < 1000 and "$" not in m[0]:
            continue
        op = m[1]
        if op in ("above", "over", "more than", "at least") or op.startswith("minimum"):
            hard["minPrice"] = n + int(op in ("above", "over", "more than"))
        else:
            hard["maxPrice"] = n - int(op in ("under", "below", "less than"))
    if m := re.search(MONEY + r"\s*(?:or less|or below|max\b)", s):
        hard["maxPrice"] = dollars(m[1])
    for pattern, key in [
        (r"newer(?! than)|newest|recent construction|modern", "newer"),
        (r"larger|largest|spacious|biggest", "larger"),
        (r"lowest price|cheapest|least expensive|lower price", "cheaper"),
        (r"large lot|big lot|more land|big yard|large backyard|big backyard", "lot"),
    ]:
        if re.search(pattern, s):
            prefer.append(key)
    if re.search("backyard|yard", s):
        unknown.append("backyard")
    if not (hard or remove or prefer or patch.get("preferCity")):
        return clarify("ambiguous")
    return {"name": "search_properties", "arguments": patch}


class Offline:
    name = "offline-rules-v1"

    async def propose(self, text, state, inventory, feedback, mode, stats):
        return parse(text, state, inventory)
