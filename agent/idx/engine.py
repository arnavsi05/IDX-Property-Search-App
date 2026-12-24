import asyncio
import json
import logging
import os
from time import perf_counter
from uuid import uuid4

import httpx
from pydantic import ValidationError

from .backend import ToolFailure
from .policy import BLOCKED, NeedsInput, merge
from .provider import VERSION
from .schema import TOOLS, Call, Clarification, Details, InventoryRequest, State
from .verify import rank, verify

MESSAGES = {
    "unsupported": "I can only search objective listing attributes. Try a city, price or size.",
    "location": "Check the city or ZIP against the available locations. I cannot verify a radius.",
    "ambiguous": "Please specify a city, budget, or another concrete listing requirement.",
    "missing_budget": "What maximum price should I use as the starting budget?",
    "contradiction": "Those requirements conflict. Which limit or property type should change?",
    "empty": "No listings match all requirements. Would you like to change a specific constraint?",
    "results": "Here are the top verified matches.",
    "details": "Here are the verified listing facts.",
    "filters": "These filters and locations are available.",
    "not_found": "That listing ID was not found.",
    "error": "I could not verify the search. Your previous filters are unchanged. Please try again.",
}


def budget(key, default, ceiling):
    return max(1, min(ceiling, int(os.getenv(key, str(default)))))


class Engine:
    def __init__(self, provider, backend, inventory):
        self.provider = provider
        self.backend = backend
        self.inventory = inventory
        self.deadline = budget("IDX_SECONDS", 15, 120)
        self.model_limit = budget("IDX_MODEL_CALLS", 3, 5)
        self.tool_limit = budget("IDX_TOOL_CALLS", 5, 10)

    async def run(self, text, prior=None, mode="final"):
        prior = prior or State()
        started = perf_counter()
        stats = {
            "request_id": uuid4().hex,
            "model": self.provider.name,
            "prompt": VERSION,
            "mode": mode,
            "models": 0,
            "tools": 0,
            "invalid": 0,
            "retries": 0,
            "tool_limit": self.tool_limit,
            "rejected": 0,
            "tokens": 0,
            "usd": 0,
            "events": [],
            "calls": [],
            "errors": [],
        }

        def answer(reason, state=prior, **extra):
            action = (
                "clarify"
                if reason
                in {"unsupported", "location", "ambiguous", "contradiction", "missing_budget"}
                else reason
            )
            stats.update(action=action, ms=round(1000 * (perf_counter() - started), 2))
            logging.getLogger("idx").info(json.dumps(stats))
            return {
                "action": action,
                "reason": reason,
                "message": MESSAGES[reason],
                "state": state.model_dump(),
                "results": [],
                "synthetic": True,
                "stats": stats,
            } | extra

        try:
            async with asyncio.timeout(self.deadline):
                if BLOCKED.search(text):
                    return answer("unsupported")
                return await self.loop(text, prior, mode, stats, answer)
        except NeedsInput as exc:
            return answer(str(exc))
        except ToolFailure as exc:
            stats["errors"].append(str(exc))
            return answer("not_found" if str(exc) == "not_found" else "error")
        except (TimeoutError, httpx.HTTPError):
            stats["errors"].append("timeout_or_provider_error")
            return answer("error")

    async def loop(self, text, prior, mode, stats, answer):
        seen = set()
        feedback = None
        attempts = 1 if mode in ("A", "B", "no_recovery") else self.model_limit
        for i in range(attempts):
            stats["models"] += 1
            if i and feedback and "error" in feedback:
                stats["retries"] += 1
            try:
                raw = await self.provider.propose(
                    text, prior, self.inventory, feedback, mode, stats
                )
                call = Call.model_validate(raw)
                stats["calls"].append(call.name if call.name in TOOLS else "unknown")
                fingerprint = json.dumps(call.model_dump(), sort_keys=True)
                if fingerprint in seen:
                    raise ValueError("duplicate")
                seen.add(fingerprint)
                if call.name not in TOOLS:
                    raise ValueError("unknown_tool")
                args = TOOLS[call.name].model_validate(call.arguments)
                if isinstance(args, Details) and args.id.lower() not in text.lower():
                    raise ValueError("ungrounded_id")
            except (ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
                code = (
                    str(exc)
                    if str(exc) in {"duplicate", "unknown_tool", "ungrounded_id"}
                    else "malformed_call"
                )
                feedback = {"error": code, "tools": list(TOOLS)}
                if isinstance(exc, ValidationError):
                    feedback = {
                        "error": "invalid_fields",
                        "issues": [
                            {"field": ".".join(map(str, e["loc"]))[:60], "type": e["type"]}
                            for e in exc.errors(include_input=False)[:5]
                        ],
                    }
                stats["invalid"] += 1
                stats["errors"].append(feedback["error"])
                if code == "duplicate":
                    break
                continue
            if isinstance(args, Clarification):
                return answer(args.reason)
            if isinstance(args, InventoryRequest):
                data = await self.backend.get("/filters", {}, stats)
                if data != self.inventory:
                    raise ToolFailure("inventory_changed")
                if args.continue_search:
                    feedback = {"observation": data, "next": "search_properties or clarify"}
                    continue
                return answer("filters", filters=data)
            if isinstance(args, Details):
                row = await self.backend.get("/" + args.id, {}, stats)
                item = verify(row, State())
                if not item or item["property"]["L_ListingID"] != args.id:
                    raise ToolFailure("invalid_detail")
                return answer("details", results=[item])
            state = merge(prior, args, text, self.inventory)
            return await self.retrieve(state, args.unverified, mode, stats, answer)
        return answer("error")

    async def retrieve(self, state, unverified, mode, stats, answer):
        query = State(hard=state.hard) if mode == "no_rank" else state
        accepted = {}
        offset = 0
        while True:
            page = await self.backend.search(query, stats, offset)
            if not offset and not page["total"]:
                return answer("empty", state, total=0, unverified=unverified)
            for row in page["results"]:
                item = verify(row, state, check=mode != "no_verify")
                if item and item["property"]["L_ListingID"] not in accepted:
                    accepted[item["property"]["L_ListingID"]] = item
                else:
                    stats["rejected"] += 1
            offset += len(page["results"])
            if len(accepted) >= 5 or offset >= page["total"]:
                break
            # A fresh page is the only automatic refinement. Hard filters never change.
        if not accepted:
            raise ToolFailure("unverifiable_rows")
        return answer(
            "results",
            state,
            total=page["total"],
            unverified=unverified,
            results=rank(accepted.values(), query),
        )
