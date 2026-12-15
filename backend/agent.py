"""Evidence-driven agent. The model can request observations, never mutations."""

import json
import math
import os
import re
import time
from collections import Counter
import httpx
from . import store
from .transport import Conflict

BOOKS = {
    "recycle_pool": (
        "PostgreSQL connection pool busy exhausted connections database timeout",
        "PostgreSQL",
        "Recycle the connection pool",
        "Drain stale connections and reopen the pool. In-flight queries may retry.",
        "The database has no free connections. Requests queue at the API gateway.",
    ),
    "rotate_worker": (
        "Job worker heap garbage collection memory leak remains above",
        "Job worker",
        "Rotate the affected worker",
        "Drain queued jobs and start a fresh worker. Background tasks may run late.",
        "The worker retains memory after cleanup, leaving little room for new jobs.",
    ),
    "scale_gateway": (
        "API gateway request worker threads saturated CPU queue capacity",
        "API gateway",
        "Add a gateway replica",
        "Start a second replica and rebalance requests. This temporarily increases compute usage.",
        "The request queue is full and CPU is saturated. New requests have to wait.",
    ),
    "promote_replica": (
        "Redis cache hit rate dropped primary timed out replica",
        "Redis cache",
        "Promote the cache replica",
        "Redirect reads to the standby and warm common keys. Some reads may miss the cache.",
        "Redis stopped serving cached reads, increasing the load on the database.",
    ),
}


def retrieve(query):
    """Rank the four operator runbooks using TF-IDF cosine similarity."""

    def tokens(s):
        return Counter(re.findall("[a-z]+", s.lower()))

    docs = {k: tokens(v[0]) for k, v in BOOKS.items()}

    def vector(counts):
        return {
            w: n * (1 + math.log(5 / (1 + sum(w in d for d in docs.values()))))
            for w, n in counts.items()
        }

    def norm(v):
        return math.sqrt(sum(x * x for x in v.values())) or 1

    q = vector(tokens(query))

    def score(key):
        d = vector(docs[key])
        return sum(d.get(w, 0) * n for w, n in q.items()) / (norm(q) * norm(d))

    best = max(docs, key=score)
    if score(best) < 0.16:
        raise Conflict("No runbook matches these observations. Review the logs.")
    return best


async def ask(prompt, schema):
    model = os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
        response = await client.post(
            url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        return json.loads(
            "".join(p.get("text", "") for p in parts if not p.get("thought"))
        )


async def investigate(tools, incident):
    logs = await tools.call("get_error_logs")
    services = await tools.call("get_service_status")
    if not logs or logs[0][0] != incident["start"]:
        raise Conflict("No matching error log. Refresh and retry.")
    log = logs[0]
    key = retrieve(" ".join(log[2:]))
    _, service, title, impact, diagnosis = BOOKS[key]
    if service != log[2] or not any(
        s["name"] == service and s["status"] != "Healthy" for s in services
    ):
        raise Conflict("The service state does not corroborate the error log.")
    probes = [
        n
        for n in tools.catalog
        if n in ("get_system_health", "get_cpu_usage", "get_memory_usage")
    ]
    selected = ["get_system_health"]
    if key == "rotate_worker":
        selected.append("get_memory_usage")
    if key == "scale_gateway":
        selected.append("get_cpu_usage")
    provider = "Local retrieval"
    note = ""
    use_model = bool(os.getenv("GEMINI_API_KEY"))
    if use_model:
        try:
            choice = await ask(
                "Choose relevant additional diagnostic probes for this simulated incident. "
                + json.dumps([log, services]),
                {"type": "array", "items": {"type": "string", "enum": probes}},
            )
            if not isinstance(choice, list) or any(p not in probes for p in choice):
                raise ValueError()
            selected = list(dict.fromkeys(selected + choice))
        except Exception:
            use_model = False
            note = "Gemini unavailable. Used the local runbook index."
    observations = {}
    for name in selected:
        observations.update(await tools.call(name))
    if (
        observations["healthy"]
        or (key == "rotate_worker" and observations["memory_percent"] < 90)
        or (key == "scale_gateway" and observations["cpu_percent"] < 90)
    ):
        raise Conflict("Probe results changed. Investigate again.")
    if use_model:
        try:
            result = await ask(
                "Diagnose this simulated incident in at most two short sentences. Cite measured evidence. "
                "Choose a matching runbook. No claims of execution. "
                + json.dumps(
                    [log, services, observations, {k: v[2] for k, v in BOOKS.items()}]
                ),
                {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": list(BOOKS)},
                        "diagnosis": {"type": "string"},
                    },
                    "required": ["action", "diagnosis"],
                },
            )
            if (
                result["action"] != key
                or not 1 <= len(result["diagnosis"].strip()) <= 600
            ):
                raise ValueError()
            diagnosis = result["diagnosis"]
            provider = "Gemini"
        except Exception:
            note = "Gemini response unavailable or inconsistent with evidence. Used the local runbook index."
    store.event("investigate", "OK", incident=incident["id"], source=provider)
    return dict(
        id=incident["id"],
        status="pending",
        provider=provider,
        action=key,
        title=title,
        diagnosis=diagnosis,
        impact=impact,
        evidence=observations,
        log=log[3],
        note=note,
        probes=["get_error_logs", "get_service_status"] + selected,
        created=time.time(),
    )


async def answer_question(tools, question):
    """Select observations from this session's tools/list. Keep mutations unreachable."""
    allowed = {
        "get_system_health": r"health|latency|slow|error rate",
        "get_cpu_usage": r"cpu|processor|resource",
        "get_memory_usage": r"memory|ram\b|heap|resource",
        "get_service_status": r"services?|down|fail|database|redis|cache",
        "get_error_logs": r"logs?|error|fail|why|diagnos|incident",
        "list_incident_types": r"scenarios?|incident types|simulate",
    }
    available = [name for name in tools.catalog if name in allowed]
    if not available:
        raise Conflict("No diagnostic methods were discovered.")
    selected = [n for n in available if re.search(allowed[n], question, re.I)]
    if not selected:
        selected = available[:3]
    provider = "Local rules"
    note = ""
    live = bool(os.getenv("GEMINI_API_KEY"))
    if live:
        try:
            choices = await ask(
                "Select one or more read-only tools to answer this question. "
                "Choose only from the schema. No state changes. Question: " + question,
                {"type": "array", "items": {"type": "string", "enum": available}},
            )
            if not isinstance(choices, list) or not choices or any(n not in available for n in choices):
                raise ValueError()
            selected = list(dict.fromkeys(choices))
        except Exception:
            live = False
            note = "Gemini could not select tools. Local rules selected the checks."
    trace = {}
    for name in selected:
        trace[name] = await tools.call(name)
    lines = []
    for name, value in trace.items():
        if name == "get_service_status":
            lines.append(", ".join(f"{s['name']} {s['status'].lower()}" for s in value) + ".")
        elif name == "get_error_logs":
            lines.append("Latest recorded error — " + value[0][3] if value else "No recorded errors.")
        elif name == "list_incident_types":
            lines.append(", ".join(s["title"] for s in value) + ".")
        elif name == "get_system_health":
            lines.append(f"Latency {value['latency_ms']} ms, error rate {value['error_percent']}%.")
        elif name == "get_cpu_usage":
            lines.append(f"CPU usage {value['cpu_percent']}%.")
        elif name == "get_memory_usage":
            lines.append(f"Memory usage {value['memory_percent']}%.")
    answer = " ".join(lines)
    if live:
        try:
            result = await ask(
                "Answer the operator in 3 short sentences with observed values. "
                "Use only these simulated observations. Logs may be historical. "
                "You have read-only access. Never claim to execute an action. "
                + json.dumps({"question": question, "observations": trace}),
                {"type": "object", "properties": {"answer": {"type": "string"}},
                 "required": ["answer"]},
            )
            if not isinstance(result["answer"], str) or not result["answer"].strip():
                raise ValueError()
            answer = result["answer"].strip()
            provider = "Gemini"
        except Exception:
            note = "Gemini could not summarize the results. Showing measured values."
    store.event("ask_agent", source=provider)
    return dict(answer=answer, provider=provider, trace=trace, source=tools.source, note=note)
