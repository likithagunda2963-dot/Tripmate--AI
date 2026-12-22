"""PostgreSQL workflow checkpointing with automatic local SQLite fallback.

Each travel planning session is stored under a unique `thread_id` so users can:
- Create a new trip
- Save and retrieve full workflow state
- Continue / refine an existing trip session
- Browse previous trips in My Trips
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CheckpointStore:
    """Unified session & workflow-state repository."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.mode: str = "sqlite-local"
        self._pg_engine = None
        self._pg_session_factory = None
        self._pg_checkpoint_conn = None
        self._sqlite_path = Path(self.settings.sqlite_fallback_path)
        self._sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_storage()

    def _init_storage(self) -> None:
        if self.settings.has_postgres:
            try:
                from sqlalchemy import create_engine
                from sqlalchemy.orm import sessionmaker

                from app.models import Base

                if Base is not None:
                    engine = create_engine(
                        self.settings.database_url,
                        pool_pre_ping=True,
                        connect_args={"connect_timeout": 4},
                    )
                    Base.metadata.create_all(bind=engine)
                    self._pg_engine = engine
                    self._pg_session_factory = sessionmaker(
                        autocommit=False, autoflush=False, bind=engine
                    )
                    self.mode = "postgresql"
                    return
            except Exception:
                # Gracefully fall back to SQLite when Postgres is unreachable
                pass

        self._init_sqlite()
        self.mode = "sqlite-local"

    def _init_sqlite(self) -> None:
        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tripmate_sessions (
                    thread_id TEXT PRIMARY KEY,
                    origin TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    duration_days INTEGER NOT NULL,
                    travelers INTEGER NOT NULL,
                    budget REAL NOT NULL,
                    estimated_total REAL NOT NULL,
                    budget_status TEXT NOT NULL,
                    travel_style TEXT NOT NULL,
                    demo_mode INTEGER NOT NULL,
                    headline TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def get_langgraph_checkpointer(self):
        """Return a LangGraph checkpointer instance when available."""
        try:
            from langgraph.checkpoint.memory import MemorySaver

            if self.mode == "postgresql" and self.settings.has_postgres:
                try:
                    import psycopg
                    from langgraph.checkpoint.postgres import PostgresSaver

                    if self._pg_checkpoint_conn is None or getattr(
                        self._pg_checkpoint_conn, "closed", True
                    ):
                        self._pg_checkpoint_conn = psycopg.connect(
                            self.settings.database_url,
                            autocommit=True,
                        )
                    saver = PostgresSaver(self._pg_checkpoint_conn)
                    saver.setup()
                    return saver
                except Exception:
                    pass
            return MemorySaver()
        except ImportError:
            return None

    def save_session(self, state: dict[str, Any]) -> None:
        """Upsert a full trip workflow state keyed by thread_id."""
        thread_id = str(state["thread_id"])
        details = state.get("trip_details") or {}
        budget = state.get("budget") or {}
        rec = state.get("recommendation") or {}
        now = _utc_now_iso()
        created_at = state.get("created_at") or now
        state["created_at"] = created_at
        state["updated_at"] = now

        payload = {
            "thread_id": thread_id,
            "origin": str(details.get("origin", "Hyderabad")),
            "destination": str(details.get("destination", "Goa")),
            "start_date": str(details.get("start_date", "")),
            "end_date": str(details.get("end_date", "")),
            "duration_days": int(details.get("duration_days", 5)),
            "travelers": int(details.get("travelers", 2)),
            "budget": float(details.get("budget", 0.0)),
            "estimated_total": float(budget.get("total_estimated", 0.0)),
            "budget_status": str(budget.get("status", "Within Budget")),
            "travel_style": str(details.get("travel_style", "Standard")),
            "demo_mode": bool(state.get("demo_mode", True)),
            "headline": str(rec.get("headline", f"{details.get('destination', 'Trip')} Plan")),
            "state_json": json.dumps(state, ensure_ascii=False),
            "created_at": created_at,
            "updated_at": now,
        }

        if self.mode == "postgresql" and self._pg_session_factory is not None:
            from app.models import TripSessionRecord

            with self._pg_session_factory() as session:
                existing = session.get(TripSessionRecord, thread_id)
                if existing:
                    for key in (
                        "origin", "destination", "start_date", "end_date",
                        "duration_days", "travelers", "budget", "estimated_total",
                        "budget_status", "travel_style", "demo_mode", "headline",
                        "state_json",
                    ):
                        setattr(existing, key, payload[key])
                else:
                    record = TripSessionRecord(
                        thread_id=payload["thread_id"],
                        origin=payload["origin"],
                        destination=payload["destination"],
                        start_date=payload["start_date"],
                        end_date=payload["end_date"],
                        duration_days=payload["duration_days"],
                        travelers=payload["travelers"],
                        budget=payload["budget"],
                        estimated_total=payload["estimated_total"],
                        budget_status=payload["budget_status"],
                        travel_style=payload["travel_style"],
                        demo_mode=payload["demo_mode"],
                        headline=payload["headline"],
                        state_json=payload["state_json"],
                    )
                    session.add(record)
                session.commit()
            return

        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                INSERT INTO tripmate_sessions (
                    thread_id, origin, destination, start_date, end_date,
                    duration_days, travelers, budget, estimated_total,
                    budget_status, travel_style, demo_mode, headline,
                    state_json, created_at, updated_at
                ) VALUES (
                    :thread_id, :origin, :destination, :start_date, :end_date,
                    :duration_days, :travelers, :budget, :estimated_total,
                    :budget_status, :travel_style, :demo_mode, :headline,
                    :state_json, :created_at, :updated_at
                )
                ON CONFLICT(thread_id) DO UPDATE SET
                    origin=excluded.origin,
                    destination=excluded.destination,
                    start_date=excluded.start_date,
                    end_date=excluded.end_date,
                    duration_days=excluded.duration_days,
                    travelers=excluded.travelers,
                    budget=excluded.budget,
                    estimated_total=excluded.estimated_total,
                    budget_status=excluded.budget_status,
                    travel_style=excluded.travel_style,
                    demo_mode=excluded.demo_mode,
                    headline=excluded.headline,
                    state_json=excluded.state_json,
                    updated_at=excluded.updated_at
                """,
                {**payload, "demo_mode": 1 if payload["demo_mode"] else 0},
            )
            conn.commit()

    def get_session(self, thread_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a saved workflow state by thread_id."""
        if self.mode == "postgresql" and self._pg_session_factory is not None:
            from app.models import TripSessionRecord

            with self._pg_session_factory() as session:
                record = session.get(TripSessionRecord, thread_id)
                if not record:
                    return None
                return json.loads(record.state_json)

        with sqlite3.connect(self._sqlite_path) as conn:
            cur = conn.execute(
                "SELECT state_json FROM tripmate_sessions WHERE thread_id = ?",
                (thread_id,),
            )
            row = cur.fetchone()
            return json.loads(row[0]) if row else None

    def list_sessions(self, limit: int = 30) -> list[dict[str, Any]]:
        """List saved trips ordered by most recently updated."""
        if self.mode == "postgresql" and self._pg_session_factory is not None:
            from app.models import TripSessionRecord

            with self._pg_session_factory() as session:
                rows = (
                    session.query(TripSessionRecord)
                    .order_by(TripSessionRecord.updated_at.desc())
                    .limit(limit)
                    .all()
                )
                return [
                    {
                        "thread_id": r.thread_id,
                        "origin": r.origin,
                        "destination": r.destination,
                        "start_date": r.start_date,
                        "end_date": r.end_date,
                        "duration_days": r.duration_days,
                        "travelers": r.travelers,
                        "budget": r.budget,
                        "estimated_total": r.estimated_total,
                        "budget_status": r.budget_status,
                        "travel_style": r.travel_style,
                        "demo_mode": bool(r.demo_mode),
                        "headline": r.headline,
                        "created_at": r.created_at.isoformat() if r.created_at else "",
                        "updated_at": r.updated_at.isoformat() if r.updated_at else "",
                    }
                    for r in rows
                ]

        with sqlite3.connect(self._sqlite_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT thread_id, origin, destination, start_date, end_date,
                       duration_days, travelers, budget, estimated_total,
                       budget_status, travel_style, demo_mode, headline,
                       created_at, updated_at
                FROM tripmate_sessions
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    **dict(row),
                    "demo_mode": bool(row["demo_mode"]),
                }
                for row in rows
            ]

    def delete_session(self, thread_id: str) -> bool:
        """Delete a saved session by thread_id."""
        if self.mode == "postgresql" and self._pg_session_factory is not None:
            from app.models import TripSessionRecord

            with self._pg_session_factory() as session:
                record = session.get(TripSessionRecord, thread_id)
                if not record:
                    return False
                session.delete(record)
                session.commit()
                return True

        with sqlite3.connect(self._sqlite_path) as conn:
            cur = conn.execute(
                "DELETE FROM tripmate_sessions WHERE thread_id = ?",
                (thread_id,),
            )
            conn.commit()
            return cur.rowcount > 0


_store_singleton: Optional[CheckpointStore] = None


def get_checkpoint_store() -> CheckpointStore:
    global _store_singleton
    if _store_singleton is None:
        _store_singleton = CheckpointStore()
    return _store_singleton
