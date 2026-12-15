"""Self-contained Python receiver. Graftcode discovers the public static methods."""

import hashlib
import hmac
import json
import math
import os
import random
import sqlite3
import time

_CASES = {
    "database_failure": (
        "Database connection failure",
        "PostgreSQL",
        "Critical",
        "Connection pool exhausted. All 100 connections are busy.",
        "recycle_pool",
    ),
    "memory_leak": (
        "Worker memory leak",
        "Job worker",
        "High",
        "Heap remains above 90% after garbage collection.",
        "rotate_worker",
    ),
    "cpu_overload": (
        "CPU overload",
        "API gateway",
        "Critical",
        "Worker threads saturated. Request queue at capacity.",
        "scale_gateway",
    ),
    "cache_failure": (
        "Cache unavailable",
        "Redis cache",
        "High",
        "Primary cache timed out. Hit rate dropped to 0%.",
        "promote_replica",
    ),
}
_SERVICES = ["API gateway", "PostgreSQL", "Redis cache", "Auth service", "Job worker"]


def _db():
    db = sqlite3.connect(os.environ["OPSPILOT_DB"], timeout=4)
    db.row_factory = sqlite3.Row
    db.execute("BEGIN IMMEDIATE")
    db.execute(
        "CREATE TABLE IF NOT EXISTS faults(id INTEGER PRIMARY KEY, kind TEXT, start REAL, end REAL)"
    )
    if not db.execute("SELECT 1 FROM faults LIMIT 1").fetchone():
        db.execute(
            "INSERT INTO faults VALUES(1001,'database_failure',?,NULL)",
            (time.time() - 490,),
        )
    return db


def _history(db):
    return [
        dict(r) for r in db.execute("SELECT * FROM faults ORDER BY id DESC LIMIT 100")
    ]


def _sample(t, fault):
    # Reproducible synthetic measurements anchored to the wall clock.
    i = int(t // 5)
    r = random.Random(i)
    cpu = 34 + 8 * math.sin(i / 6) + r.uniform(-7, 7)
    mem = 56 + 4 * math.sin(i / 10) + r.uniform(-3, 3)
    latency = 92 + 17 * math.sin(i / 3) + r.uniform(-16, 16)
    errors = r.uniform(0.05, 0.35)
    if fault:
        kind = fault["kind"]
        extra, rate = {
            "database_failure": (535, 8.4),
            "memory_leak": (245, 2.8),
            "cpu_overload": (610, 6.2),
            "cache_failure": (320, 3.6),
        }[kind]
        cpu = r.uniform(91, 99) if kind == "cpu_overload" else cpu + 12
        mem = r.uniform(91, 98) if kind == "memory_leak" else mem + 6
        latency += extra * r.uniform(0.83, 1.17)
        errors += rate * r.uniform(0.84, 1.16)
    return [int(t), round(cpu), round(mem), round(latency), round(errors, 2)]


def _snapshot():
    db = _db()
    history = _history(db)
    db.commit()
    db.close()
    now = time.time()
    active = history[0] if not history[0]["end"] else None
    services = []
    logs = []
    affected = _CASES[active["kind"]][1] if active else None
    for n, name in enumerate(_SERVICES):
        status = "Healthy"
        if name == affected:
            status = (
                "Down"
                if active["kind"] in ("database_failure", "cache_failure")
                else "Degraded"
            )
        elif active and name == "API gateway":
            status = "Degraded"
        ms = [44, 12, 4, 27, 19][n] + int(now // 5 + n) % 4
        if status == "Down":
            ms = None
        elif status == "Degraded":
            ms = _sample(now, active)[3]
        services.append(dict(name=name, status=status, ms=ms))
    for fault in history:
        title, service, severity, msg, _ = _CASES[fault["kind"]]
        fault.update(title=title, service=service, severity=severity)
        logs.append([fault["start"], "ERROR", service, msg])
        if fault["end"]:
            logs.append(
                [
                    fault["end"],
                    "INFO",
                    service,
                    "Recovery applied. Health probe passed.",
                ]
            )
        else:
            elapsed = now - fault["start"]
            for j in range(min(3, int(elapsed // 60))):
                logs.append(
                    [
                        fault["start"] + (int(elapsed // 60) - j) * 60,
                        "WARN",
                        service,
                        [
                            "Health probe failed. Retrying in 60 seconds.",
                            "Response time above 200 ms.",
                            "Error budget threshold exceeded.",
                        ][j],
                    ]
                )
    logs.append([int(now // 30) * 30, "INFO", "Monitor", "Service checks completed."])
    return dict(
        now=now,
        active=active,
        history=history,
        services=services,
        sample=_sample(now, active),
        logs=sorted(logs, reverse=True)[:14],
    )


class Operations:
    @staticmethod
    def list_incident_types() -> str:
        return json.dumps(
            [
                dict(kind=k, title=v[0], service=v[1], severity=v[2])
                for k, v in _CASES.items()
            ]
        )

    @staticmethod
    def simulate_incident(kind: str) -> str:
        if kind not in _CASES:
            return json.dumps({"error": "Unknown scenario."})
        db = _db()
        try:
            if db.execute("SELECT id FROM faults WHERE end IS NULL").fetchone():
                return json.dumps({"error": "Resolve the current incident first."})
            row = db.execute(
                "INSERT INTO faults(kind,start) VALUES(?,?)", (kind, time.time())
            )
            db.commit()
            return json.dumps({"id": row.lastrowid, "kind": kind})
        finally:
            db.close()

    @staticmethod
    def simulate_random_incident() -> str:
        return Operations.simulate_incident(random.choice(list(_CASES)))

    @staticmethod
    def get_system_snapshot() -> str:
        state = _snapshot()
        for key, step in [("15m", 10), ("1h", 40), ("6h", 240)]:
            series = []
            for j in range(90, -1, -1):
                timestamp = state["now"] - j * step
                fault = next(
                    (
                        f
                        for f in state["history"]
                        if f["start"] <= timestamp
                        and (not f["end"] or f["end"] > timestamp)
                    ),
                    None,
                )
                series.append(_sample(timestamp, fault))
            state[key] = series
        return json.dumps(state)

    @staticmethod
    def get_system_health() -> str:
        state = _snapshot()
        return json.dumps(
            dict(
                healthy=not state["active"],
                latency_ms=state["sample"][3],
                error_percent=state["sample"][4],
            )
        )

    @staticmethod
    def get_cpu_usage() -> str:
        return json.dumps({"cpu_percent": _snapshot()["sample"][1]})

    @staticmethod
    def get_memory_usage() -> str:
        return json.dumps({"memory_percent": _snapshot()["sample"][2]})

    @staticmethod
    def get_service_status() -> str:
        return json.dumps(_snapshot()["services"])

    @staticmethod
    def get_error_logs() -> str:
        return json.dumps([l for l in _snapshot()["logs"] if l[1] == "ERROR"][:4])

    @staticmethod
    def execute_recovery(incident: int, action: str, signature: str) -> str:
        proof = hmac.new(
            os.environ["OPS_SIGNING_KEY"].encode(),
            f"{incident}:{action}".encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(proof, signature):
            return json.dumps({"error": "Approval signature required."})
        db = _db()
        try:
            row = db.execute("SELECT * FROM faults WHERE id=?", (incident,)).fetchone()
            if not row or _CASES[row["kind"]][4] != action:
                return json.dumps({"error": "Recovery does not match incident."})
            if not row["end"]:
                db.execute(
                    "UPDATE faults SET end=? WHERE id=?", (time.time(), incident)
                )
            db.commit()
            return json.dumps(dict(applied=True, incident=incident, action=action))
        finally:
            db.close()

    @staticmethod
    def verify_recovery(incident: int) -> str:
        state = _snapshot()
        closed = any(f["id"] == incident and f["end"] for f in state["history"])
        checks = {
            "incident_closed": closed,
            "services_healthy": all(
                s["status"] == "Healthy" for s in state["services"]
            ),
            "latency_below_200ms": state["sample"][3] < 200,
            "errors_below_1pct": state["sample"][4] < 1,
        }
        return json.dumps(
            dict(verified=all(checks.values()), checks=checks, sample=state["sample"])
        )
