from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

City = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z .'-]{0,49}$")]
Home = Literal["House", "Condo", "Townhouse"]
Rank = Literal["newer", "larger", "garage", "cheaper", "lot"]
Price = Annotated[int, Field(ge=0, le=2147483647)]
Area = Annotated[int, Field(ge=1, le=1000000)]
Year = Annotated[int, Field(ge=1000, le=2100)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Constraints(Strict):
    """All ranges inclusive. Omit unknown fields. Bedrooms and baths are minima."""

    city: City | None = Field(None, description="Exact city in the inventory")
    zipcode: str | None = Field(None, pattern=r"^\d{5}$")
    minPrice: Price | None = Field(None, description="Minimum whole dollars")
    maxPrice: Price | None = Field(None, description="Maximum whole dollars")
    beds: int | None = Field(None, ge=1, le=100, description="Minimum bedroom count")
    baths: float | None = Field(None, ge=0, le=100, multiple_of=0.1)
    minSqft: Area | None = None
    maxSqft: Area | None = None
    minYear: Year | None = Field(None, description="Earliest year built")
    maxYear: Year | None = Field(None, description="Latest year built")
    garage: bool | None = None
    propertyType: Home | None = None
    excludeType: Home | None = None
    status: Literal["Active", "Pending", "Closed"] | None = None

    def compact(self):
        return self.model_dump(exclude_none=True)

    def conflict(self):
        for name in ("Price", "Sqft", "Year"):
            lo, hi = getattr(self, "min" + name), getattr(self, "max" + name)
            if lo is not None and hi is not None and lo > hi:
                return name
        if self.propertyType and self.propertyType == self.excludeType:
            return "property type"


class State(Strict):
    hard: Constraints = Field(default_factory=Constraints)
    prefer: list[Rank] = Field(default_factory=list, max_length=5, description="Priority order")
    preferCity: City | None = Field(None, description="Exact city boost only, no radius")

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len(set(self.prefer)) != len(self.prefer):
            raise ValueError("Duplicate preference")
        return self


class Search(State):
    """Patch current state. Omitted fields persist. Remove only on explicit request."""

    remove: list[str] = Field(
        default_factory=list,
        json_schema_extra={
            "items": {"type": "string", "enum": [*Constraints.model_fields, "prefer", "preferCity"]}
        },
    )
    unverified: list[Literal["backyard", "distance", "amenity"]] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_patch(self) -> Self:
        changed = self.hard.compact()
        if self.hard.model_fields_set != set(changed):
            raise ValueError("Omit null filters")
        for key in self.remove:
            if key not in {*Constraints.model_fields, "prefer", "preferCity"} or key in changed:
                raise ValueError("Invalid removal")
        return self


class Details(Strict):
    id: str = Field(pattern=r"^SYN\d{6}$", description="Explicit synthetic listing ID")


class InventoryRequest(Strict):
    continue_search: bool = Field(
        False, description="Set only to consult inventory before planning a search."
    )


class Clarification(Strict):
    reason: Literal["ambiguous", "unsupported", "contradiction", "location", "missing_budget"]


TOOLS = {
    "search_properties": Search,
    "get_property_details": Details,
    "get_available_filters": InventoryRequest,
    "clarify": Clarification,
}


class Call(Strict):
    name: str
    arguments: dict


class Query(Strict):
    message: str = Field(min_length=1, max_length=1000, pattern=r"\S")
