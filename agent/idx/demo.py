"""Offline walkthrough against the running synthetic Express API."""

import asyncio

import httpx

from .backend import Backend, inventory
from .engine import Engine
from .offline import Offline
from .schema import State


class InjectOnce(Offline):
    name = "demo-invalid-first-call"

    async def propose(self, text, state, inventory, feedback, mode, stats):
        call = await super().propose(text, state, inventory, feedback, mode, stats)
        if feedback is None:
            call["arguments"]["hard"]["beds"] = "three"
        else:
            print("Correction requested", feedback)
        return call


async def main():
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:5051", trust_env=False, timeout=3
    ) as client:
        catalog = await inventory(client)
        agent = Engine(Offline(), Backend(client), catalog)
        state = State()
        for text in [
            "Three-bedroom houses in Ann Arbor under $550000 with two baths and a garage",
            "Find me something similar but $50,000 cheaper.",
            "Under $300000 but above $500000",
            "At least 40000 square feet",
        ]:
            reply = await agent.run(text, state)
            state = State.model_validate(reply["state"])
            print(
                text,
                reply["message"],
                state.hard.compact(),
                [r["property"]["L_ListingID"] for r in reply["results"]],
            )
        print("Injected invalid bedroom type, separate from natural evaluation")
        for mode in ("B", "final"):
            result = await Engine(InjectOnce(), Backend(client), catalog).run(
                "Detroit three beds", mode=mode
            )
            print(
                mode,
                result["action"],
                result["stats"]["errors"],
                result["stats"]["models"],
                "model calls",
            )


if __name__ == "__main__":
    asyncio.run(main())
