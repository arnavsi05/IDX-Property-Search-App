import asyncio
import json

import httpx
import pytest

from idx.provider import BudgetExceeded, Paid
from idx.schema import State


@pytest.mark.parametrize("mode", ["A", "B", "final"])
def test_protocol_and_reservation(monkeypatch, mode):
    for k, v in {
        "MODEL": "test",
        "COMPLETIONS_URL": "https://model.invalid/",
        "INPUT_PER_M": "1.0",
        "OUTPUT_PER_M": "2",
        "CONTEXT_TOKENS": "4096",
        "API_KEY": "placeholder",
    }.items():
        monkeypatch.setenv("IDX_" + k, v)
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body["temperature"] == 0
        if mode == "A":
            assert "tools" not in body
            msg = {"content": json.dumps({"name": "get_available_filters", "arguments": {}})}
        else:
            assert len(body["tools"]) == 4
            msg = {
                "tool_calls": [{"function": {"name": "get_available_filters", "arguments": "{}"}}]
            }
        return httpx.Response(
            200,
            json={
                "choices": [{"message": msg}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            },
        )

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = Paid(client, 0.00512)
            stats = {"usd": 0, "tokens": 0}
            args = ("Which cities?", State(), {"locations": []}, None, mode, stats)
            assert (await provider.propose(*args))["name"] == "get_available_filters"
            assert stats["usd"] == pytest.approx(0.00014) and stats["tokens"] == 120
            with pytest.raises(BudgetExceeded):
                await provider.propose(*args)
            assert len(calls) == 1

    asyncio.run(exercise())
