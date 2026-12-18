"""SQLite-backed append-only registry for larger local ingest jobs (stdlib only)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..ids import canonical_json, content_hash


class SQLiteRegistryStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("""CREATE TABLE IF NOT EXISTS records (
                collection TEXT NOT NULL,
                record_id TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                PRIMARY KEY(collection, record_id)
            )""")

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=30)
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def append(self, collection: str, record: dict) -> bool:
        if not collection.replace("_", "").isalnum():
            raise ValueError("unsafe collection name")
        rid = record.get("record_id")
        if not rid:
            raise ValueError("record_id required")
        payload = canonical_json(record)
        digest = content_hash(payload)
        with self._connect() as con:
            row = con.execute(
                "SELECT payload_sha256 FROM records WHERE collection=? AND record_id=?",
                (collection, rid),
            ).fetchone()
            if row:
                if row[0] == digest:
                    return False
                raise ValueError(f"record_id collision with changed content: {rid}")
            con.execute(
                "INSERT INTO records(collection,record_id,payload_json,payload_sha256) "
                "VALUES(?,?,?,?)",
                (collection, rid, payload, digest),
            )
        return True

    def read(self, collection: str) -> list[dict]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT payload_json FROM records WHERE collection=? ORDER BY rowid", (collection,)
            ).fetchall()
        return [json.loads(x[0]) for x in rows]
