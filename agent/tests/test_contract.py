import pytest
from pydantic import ValidationError

from idx.offline import parse
from idx.policy import NeedsInput, merge
from idx.schema import Search, State

CAT = {
    "locations": [
        {"city": "Ann Arbor", "zipcode": "48103"},
        {"city": "Detroit", "zipcode": "48201"},
    ]
}


@pytest.mark.parametrize(
    "patch",
    [
        {"hard": {"beds": "2"}},
        {"hard": {"pool": True}},
        {"hard": {"garage": 1}},
        {"hard": {"maxPrice": -2}},
        {"hard": {"beds": None}},
        {"remove": ["sql"]},
    ],
)
def test_invalid(patch):
    with pytest.raises(ValidationError):
        Search(**patch)


def apply(text, state=None):
    state = state or State()
    call = parse(text, state, CAT)
    assert call["name"] == "search_properties", call
    return merge(state, Search(**call["arguments"]), text, CAT)


def test_conversation():
    state = apply(
        "Find me a three-bedroom house in Ann Arbor under $550,000 with two bathrooms and a garage."
    )
    assert state.hard.compact() == {
        "beds": 3,
        "baths": 2,
        "city": "Ann Arbor",
        "garage": True,
        "propertyType": "House",
        "maxPrice": 549999,
    }
    updated = apply("Actually, increase my budget to $600,000.", state)
    assert updated.hard.compact() == state.hard.compact() | {"maxPrice": 600000}
    assert apply("Find me something similar but $50,000 cheaper.", updated).hard.maxPrice == 550000
    assert (
        apply(
            "Remove the minimum square footage requirement.",
            apply("at least 2000 square feet", state),
        )
        == state
    )


def test_build_year():
    assert apply(
        "Show me houses between $300,000 and $500,000 in Detroit that were built after 2010."
    ).hard.compact() == {
        "minPrice": 300000,
        "maxPrice": 500000,
        "city": "Detroit",
        "propertyType": "House",
        "minYear": 2011,
    }


def test_preference():
    state = apply(
        "I want a four-bedroom home with a large backyard, preferably near Ann Arbor. No condos."
    )
    assert state == State(
        hard={"beds": 4, "excludeType": "Condo"}, preferCity="Ann Arbor", prefer=["lot"]
    )


def test_contradiction():
    with pytest.raises(NeedsInput, match="contradiction"):
        apply("I want a house under $300,000 but above $500,000.")


def test_any_does_not_clear_filters():
    state = apply("Find homes with a garage in Detroit")
    assert apply("Any with garages and at least two baths?", state).hard.garage is True
