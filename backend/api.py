import asyncio
import hashlib
import hmac
import os
import secrets
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from . import agent, store
from .transport import Conflict, discover

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="OpsPilot AI", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
lock = asyncio.Lock()


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["ask", "simulate", "investigate", "approve", "reject", "verify"]
    incident: int | None = None
    kind: str = ""
    revision: str = ""
    question: str = Field(default="", max_length=600)


async def perform(t, cmd):
    if cmd.op == "ask":
        if not cmd.question.strip():
            raise Conflict("Enter a question first.")
        return await agent.answer_question(t, cmd.question.strip())
    if cmd.op == "simulate":
        if any(p["status"] == "executing" for p in store.records()["plans"]):
            raise Conflict("Verify the last recovery first.")
        if cmd.kind == "random":
            return await t.call("simulate_random_incident")
        return await t.call("simulate_incident", kind=cmd.kind)
    t.incident = cmd.incident
    state = await t.call("get_system_snapshot")
    current = state["active"]
    plan = next((p for p in store.records()["plans"] if p["id"] == cmd.incident), None)
    if cmd.op != "verify" and (not current or cmd.incident != current["id"]):
        raise Conflict("The active incident changed. Refresh and retry.")
    if cmd.op == "investigate":
        if plan and plan["status"] != "rejected":
            raise Conflict("A plan already exists for this incident.")
        plan = await agent.investigate(t, current)
        plan["revision"] = secrets.token_hex(12)
        store.save(plan)
        return plan
    if not plan or plan["revision"] != cmd.revision:
        raise Conflict("This plan changed. Review the latest version.")
    if cmd.op == "verify":
        if plan["status"] != "executing":
            raise Conflict("No recovery is waiting for verification.")
    else:
        if plan["status"] != "pending":
            raise Conflict("This decision has already been recorded.")
        store.event(cmd.op, incident=cmd.incident)
        plan["status"] = "rejected" if cmd.op == "reject" else "executing"
        store.save(plan)
        if cmd.op == "reject":
            return plan
    # A retry after a transport failure reuses the approved, idempotent action.
    if current and current["id"] == cmd.incident:
        action = plan["action"]
        signature = hmac.new(
            os.environ["OPS_SIGNING_KEY"].encode(),
            f"{cmd.incident}:{action}".encode(),
            hashlib.sha256,
        ).hexdigest()
        await t.call(
            "execute_recovery",
            incident=cmd.incident,
            action=action,
            signature=signature,
        )
    plan["verification"] = await t.call("verify_recovery", incident=cmd.incident)
    if plan["verification"]["verified"]:
        plan["status"] = "verified"
    store.save(plan)
    return plan


def root_error(e):
    while isinstance(e, BaseExceptionGroup):
        e = e.exceptions[0]
    return e


async def dispatch(cmd=None):
    try:
        async with asyncio.timeout(42 if cmd else 7):
            async with discover() as tools:
                if cmd:
                    return await perform(tools, cmd)
                state = await tools.call("get_system_snapshot")
                state.update(
                    cases=await tools.call("list_incident_types"),
                    tools=list(tools.catalog),
                    source=tools.source,
                    gemini=bool(os.getenv("GEMINI_API_KEY")),
                    **store.records(),
                )
                return state
    except Exception as error:
        cause = root_error(error)
        if isinstance(cause, Conflict):
            raise HTTPException(409, str(cause)) from None
        print("OpsPilot request failed:", type(cause).__name__, flush=True)
        raise HTTPException(
            503,
            "Could not complete the request. Check the terminal and Gateway on port 8765, then retry.",
        ) from None


@app.get("/api/state")
async def state():
    return JSONResponse(await dispatch(), headers={"Cache-Control": "no-store"})


@app.post("/api/command")
async def command(cmd: Command, request: Request):
    if request.headers.get("x-opspilot") != "console":
        raise HTTPException(403, "Use the local dashboard.")
    if lock.locked():
        raise HTTPException(409, "Another operation is running.")
    async with lock:
        return await dispatch(cmd)


out = ROOT / "frontend" / "out"
if out.exists():
    app.mount("/", StaticFiles(directory=out, html=True), name="console")
