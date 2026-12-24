import asyncio
from time import perf_counter

import httpx

from .schema import State


class ToolFailure(Exception):
    pass


class Backend:
    def __init__(self, client: httpx.AsyncClient, retries=2):
        self.client = client
        self.retries = retries

    async def get(self, path, params, stats):
        for attempt in range(self.retries + 1):
            if stats["tools"] >= stats["tool_limit"]:
                raise ToolFailure("tool_budget")
            stats["tools"] += 1
            start = perf_counter()
            event = {"name": "filters" if path == "/filters" else "details" if path else "search"}
            stats["events"].append(event)
            try:
                r = await self.client.get(
                    "/api/properties" + path,
                    params=params,
                    headers={"x-request-id": stats["request_id"]},
                )
                event["status"] = r.status_code
                if r.status_code == 200:
                    try:
                        return r.json()
                    except ValueError:
                        raise ToolFailure("invalid_response") from None
                if r.status_code == 404:
                    raise ToolFailure("not_found")
                if r.status_code not in (408, 429, 500, 502, 503, 504):
                    raise ToolFailure("backend_rejected")
            except httpx.TransportError:
                event["status"] = "transport"
            finally:
                event["ms"] = round(1000 * (perf_counter() - start), 2)
            if attempt == self.retries:
                raise ToolFailure("unavailable")
            stats["retries"] += 1
            await asyncio.sleep(0.05 * 2**attempt)

    async def search(self, state: State, stats, offset=0):
        params = dict(state.hard.compact(), limit=10, offset=offset)
        if state.prefer:
            params["prefer"] = ",".join(state.prefer)
        if state.preferCity:
            params["preferCity"] = state.preferCity
        page = await self.get("", params, stats)
        if (
            not isinstance(page, dict)
            or type(page.get("total")) is not int
            or page["total"] < 0
            or not isinstance(page.get("results"), list)
            or len(page["results"]) != min(10, max(0, page["total"] - offset))
        ):
            raise ToolFailure("invalid_response")
        return page


async def inventory(client):
    r = await client.get("/api/properties/filters")
    r.raise_for_status()
    data = r.json()
    if data.get("synthetic") is not True:
        raise RuntimeError("Start the synthetic backend with npm run demo")
    return data
