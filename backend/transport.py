"""One generic MCP client. No MCP server, registered tools or per-method adapters."""

import json
import os
import time
from contextlib import asynccontextmanager
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from . import store


class Conflict(Exception):
    pass


class Tools:
    def __init__(self, catalog, session=None):
        self.catalog = catalog
        self.session = session
        self.source = "Graftcode MCP" if session else "Local Python"
        self.incident = None

    async def call(self, name, **arguments):
        start = time.monotonic()
        status = "Failed"
        try:
            if name not in self.catalog:
                raise RuntimeError("Missing method " + name)
            if self.session:
                result = await self.session.call_tool(name, arguments)
                if result.isError:
                    raise RuntimeError("Gateway invocation failed")
                raw = (result.structuredContent or {}).get("value", None)
                if raw is None:
                    raw = json.loads(result.content[0].text)
            else:
                from .receiver.ops import Operations

                raw = getattr(Operations, name)(**arguments)
            value = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(value, dict) and value.get("error"):
                status = "Blocked"
                raise Conflict(value["error"])
            if name.startswith("simulate_"):
                self.incident = value["id"]
            status = "OK"
            return value
        finally:
            store.event(
                name,
                status,
                round((time.monotonic() - start) * 1000),
                self.incident,
                self.source,
            )


@asynccontextmanager
async def discover():
    if os.environ.get("OPS_MODE") == "local":
        from .receiver.ops import Operations

        yield Tools(
            [
                n
                for n, f in vars(Operations).items()
                if isinstance(f, staticmethod) and not n.startswith("_")
            ]
        )
        return
    url = os.environ.get("MCP_URL", "http://127.0.0.1:8765/mcp")
    async with httpx.AsyncClient(timeout=5, trust_env=False) as http:
        async with streamable_http_client(url, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                catalog = {t.name: t for t in (await session.list_tools()).tools}
                yield Tools(catalog, session)
