import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def connect():
    db = sqlite3.connect(Path(os.environ["OPSPILOT_DB"]).with_name("console.sqlite"))
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY, payload TEXT)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS audit(
                        seq INTEGER PRIMARY KEY, at REAL, name TEXT, outcome TEXT,
                        elapsed INTEGER, incident INTEGER, source TEXT)""")
            yield db
    finally:
        db.close()


def event(name, outcome="OK", elapsed=0, incident=None, source="Operator"):
    with connect() as db:
        db.execute(
            "INSERT INTO audit VALUES(NULL,?,?,?,?,?,?)",
            (time.time(), name, outcome, elapsed, incident, source),
        )
        db.execute("DELETE FROM audit WHERE seq <= last_insert_rowid()-3000")


def save(plan):
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO plans VALUES(?,?)", (plan["id"], json.dumps(plan))
        )


def records():
    with connect() as db:
        return dict(
            plans=[
                json.loads(r[0])
                for r in db.execute(
                    "SELECT payload FROM plans ORDER BY id DESC LIMIT 100"
                )
            ],
            audit=[
                dict(r)
                for r in db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 200")
            ],
        )
