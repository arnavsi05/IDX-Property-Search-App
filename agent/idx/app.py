import asyncio
import logging
import os
import secrets
from contextlib import asynccontextmanager
from time import monotonic

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .backend import Backend, inventory
from .engine import Engine
from .offline import Offline
from .provider import ChatProvider
from .schema import Query, State

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
BASE = "http://127.0.0.1:5051"


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(base_url=BASE, timeout=3, trust_env=False) as client:
        providers = {"offline": Offline, "local": lambda: ChatProvider(client)}
        provider = providers[os.getenv("IDX_PROVIDER", "offline")]()
        app.state.engine = Engine(provider, Backend(client), await inventory(client))
        app.state.sessions = {}
        yield


app = FastAPI(lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"error": "invalid_request", "message": "Send one message of 1 to 1000 characters."}, 422
    )


@app.post("/api/agent")
async def search(
    query: Query, request: Request, response: Response, x_session: str | None = Header(None)
):
    sessions = request.app.state.sessions
    now = monotonic()
    for key, entry in list(sessions.items()):
        if entry["expires"] < now and not entry["lock"].locked():
            del sessions[key]
    if x_session is None:
        if len(sessions) >= 1000:
            raise HTTPException(429, "Session capacity reached")
        x_session = secrets.token_urlsafe(32)
        sessions[x_session] = {"expires": now + 1800, "state": State(), "lock": asyncio.Lock()}
    if x_session not in sessions:
        raise HTTPException(401, "Start a new session")
    entry = sessions[x_session]
    if entry["lock"].locked():
        raise HTTPException(409, "Search already in progress")
    async with entry["lock"]:
        result = await request.app.state.engine.run(query.message, entry["state"])
        entry.update(expires=monotonic() + 1800, state=State.model_validate(result["state"]))
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Session"] = x_session
        return result
