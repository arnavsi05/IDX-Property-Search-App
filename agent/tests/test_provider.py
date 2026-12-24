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


def test_local_tool_loop_observes_catalog_then_corrects(monkeypatch):
    from test_faults import CAT, PAGE

    from idx.backend import Backend
    from idx.engine import Engine
    from idx.provider import ChatProvider

    monkeypatch.setenv("IDX_MODEL", "test-local")
    monkeypatch.setenv("IDX_LOCAL_PORT", "8080")
    calls = iter(
        [
            ("get_available_filters", {"continue_search": True}),
            ("search_properties", {"hard": {"beds": "three", "city": "Detroit"}}),
            ("search_properties", {"hard": {"beds": 3, "city": "Detroit"}}),
        ]
    )
    feedback = []

    def handler(request):
        if request.url.host == "127.0.0.1":
            assert request.url.port == 8080 and "authorization" not in request.headers
            body = json.loads(request.content)
            feedback.append(json.loads(body["messages"][1]["content"])["feedback"])
            name, args = next(calls)
            msg = {"tool_calls": [{"function": {"name": name, "arguments": json.dumps(args)}}]}
            return httpx.Response(200, json={"choices": [{"message": msg}]})
        assert request.method == "GET"
        return httpx.Response(200, json=CAT if request.url.path.endswith("filters") else PAGE)

    async def execute():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler)
        ) as client:
            engine = Engine(ChatProvider(client), Backend(client), CAT)
            return await engine.run("Detroit three beds")

    result = asyncio.run(execute())
    assert result["action"] == "results"
    assert feedback[1]["observation"] == CAT
    assert feedback[2]["issues"] == [{"field": "hard.beds", "type": "int_type"}]
    assert result["stats"]["tools"] == 2 and result["stats"]["retries"] == 1
