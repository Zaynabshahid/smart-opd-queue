"""SQLite storage for sessions, doctors, patients and follow up bookings.

Only what the queue needs is kept: a token number, a name and a department.
There is no medical history anywhere in the schema.

All timestamps inside a session are minutes since the OPD opened. The
session row remembers the wall clock moment it opened.
"""

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    opened_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS doctors (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT    NOT NULL,
    department         TEXT    NOT NULL,
    room               INTEGER NOT NULL UNIQUE,
    free_at            REAL    NOT NULL DEFAULT 0,
    current_patient_id INTEGER
);

CREATE TABLE IF NOT EXISTS patients (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id       INTEGER NOT NULL REFERENCES sessions(id),
    token            INTEGER NOT NULL,
    name             TEXT    NOT NULL,
    department       TEXT    NOT NULL,
    priority         INTEGER CHECK (priority BETWEEN 1 AND 5),
    arrival_time     REAL    NOT NULL,
    est_consult_mins REAL    NOT NULL CHECK (est_consult_mins > 0),
    status           TEXT    NOT NULL
        CHECK (status IN ('awaiting_triage', 'waiting', 'in_consult', 'done')),
    doctor_id        INTEGER REFERENCES doctors(id),
    called_at        REAL,
    finished_at      REAL,
    UNIQUE (session_id, token)
);

CREATE INDEX IF NOT EXISTS idx_patients_session_status ON patients(session_id, status);

CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    method     TEXT    NOT NULL,
    created_at REAL    NOT NULL,
    data       TEXT    NOT NULL
);
"""

# Doctors added the first time the database is created.
DEFAULT_DOCTORS = [
    ("Dr. Ayesha Khan", "medicine", 1),
    ("Dr. Imran Qureshi", "medicine", 2),
    ("Dr. Sana Malik", "eye", 3),
    ("Dr. Bilal Ahmed", "children", 4),
    ("Dr. Hina Siddiqui", "gynaecology", 5),
]

PATIENT_COLUMNS = (
    "id, session_id, token, name, department, priority, arrival_time, "
    "est_consult_mins, status, doctor_id, called_at, finished_at"
)


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._lock = threading.RLock()
        self._depth = 0  # how many transaction() blocks are open
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Group several writes so they are saved together or not at all.

        Blocks can be nested. Only the outermost one commits or rolls back.
        """
        with self._lock:
            self._depth += 1
            try:
                yield
            except BaseException:
                if self._depth == 1:
                    self._conn.rollback()
                raise
            else:
                if self._depth == 1:
                    self._conn.commit()
            finally:
                self._depth -= 1

    def _one(self, sql: str, args: tuple = ()) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    def _all(self, sql: str, args: tuple = ()) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, args).fetchall()]

    def _write(self, sql: str, args: tuple = ()) -> int:
        """Run one write. Inside transaction() the commit is left to it."""
        with self._lock:
            cur = self._conn.execute(sql, args)
            if self._depth == 0:
                self._conn.commit()
            return cur.lastrowid

    # ----- sessions ---------------------------------------------------------

    def open_session(self, now: float) -> Dict[str, Any]:
        """Return today's session, creating a fresh one on a new calendar day.

        A new day also puts every doctor back to idle.
        """
        latest = self._one("SELECT id, opened_at FROM sessions ORDER BY id DESC LIMIT 1")
        if latest and date.fromtimestamp(latest["opened_at"]) == date.fromtimestamp(now):
            return latest
        with self.transaction():
            sid = self._write("INSERT INTO sessions (opened_at) VALUES (?)", (now,))
            self._write("UPDATE doctors SET free_at = 0, current_patient_id = NULL")
        return {"id": sid, "opened_at": now}

    # ----- doctors ----------------------------------------------------------

    def seed_doctors(self) -> None:
        if self._one("SELECT id FROM doctors LIMIT 1") is None:
            with self.transaction():
                for name, department, room in DEFAULT_DOCTORS:
                    self._write(
                        "INSERT INTO doctors (name, department, room) VALUES (?, ?, ?)",
                        (name, department, room),
                    )

    def list_doctors(self) -> List[Dict[str, Any]]:
        return self._all("SELECT * FROM doctors ORDER BY room")

    def get_doctor(self, doctor_id: int) -> Optional[Dict[str, Any]]:
        return self._one("SELECT * FROM doctors WHERE id = ?", (doctor_id,))

    def set_doctor_state(self, doctor_id: int, current_patient_id: Optional[int], free_at: float) -> None:
        self._write(
            "UPDATE doctors SET current_patient_id = ?, free_at = ? WHERE id = ?",
            (current_patient_id, free_at, doctor_id),
        )

    # ----- patients ---------------------------------------------------------

    def insert_patient(
        self, session_id: int, name: str, department: str, arrival_time: float, est_consult_mins: float
    ) -> Dict[str, Any]:
        """Create a patient with the next token number of the session."""
        with self.transaction():
            row = self._one(
                "SELECT COALESCE(MAX(token), 0) + 1 AS next FROM patients WHERE session_id = ?",
                (session_id,),
            )
            pid = self._write(
                "INSERT INTO patients (session_id, token, name, department, arrival_time,"
                " est_consult_mins, status) VALUES (?, ?, ?, ?, ?, ?, 'awaiting_triage')",
                (session_id, row["next"], name, department, arrival_time, est_consult_mins),
            )
        return self.get_patient(pid)

    def get_patient(self, patient_id: int) -> Optional[Dict[str, Any]]:
        return self._one("SELECT %s FROM patients WHERE id = ?" % PATIENT_COLUMNS, (patient_id,))

    def get_patient_by_token(self, session_id: int, token: int) -> Optional[Dict[str, Any]]:
        return self._one(
            "SELECT %s FROM patients WHERE session_id = ? AND token = ?" % PATIENT_COLUMNS,
            (session_id, token),
        )

    def patients_with_status(self, session_id: int, status: str) -> List[Dict[str, Any]]:
        return self._all(
            "SELECT %s FROM patients WHERE session_id = ? AND status = ? ORDER BY arrival_time, id"
            % PATIENT_COLUMNS,
            (session_id, status),
        )

    def count_with_status(self, session_id: int, status: str) -> int:
        return self._one(
            "SELECT COUNT(*) AS n FROM patients WHERE session_id = ? AND status = ?",
            (session_id, status),
        )["n"]

    def recent_calls(self, session_id: int, limit: int) -> List[Dict[str, Any]]:
        return self._all(
            "SELECT %s FROM patients WHERE session_id = ? AND called_at IS NOT NULL"
            " ORDER BY called_at DESC, id DESC LIMIT ?" % PATIENT_COLUMNS,
            (session_id, limit),
        )

    def set_triage(self, patient_id: int, priority: int, est_consult_mins: float) -> None:
        self._write(
            "UPDATE patients SET priority = ?, est_consult_mins = ?, status = 'waiting' WHERE id = ?",
            (priority, est_consult_mins, patient_id),
        )

    def set_called(self, patient_id: int, doctor_id: int, now: float) -> None:
        self._write(
            "UPDATE patients SET status = 'in_consult', doctor_id = ?, called_at = ? WHERE id = ?",
            (doctor_id, now, patient_id),
        )

    def set_done(self, patient_id: int, now: float) -> None:
        self._write(
            "UPDATE patients SET status = 'done', finished_at = ? WHERE id = ?", (now, patient_id)
        )

    # ----- bookings ---------------------------------------------------------

    def insert_booking(self, session_id: int, method: str, created_at: float, data: Any) -> int:
        return self._write(
            "INSERT INTO bookings (session_id, method, created_at, data) VALUES (?, ?, ?, ?)",
            (session_id, method, created_at, json.dumps(data)),
        )

    def list_bookings(self, session_id: int) -> List[Dict[str, Any]]:
        rows = self._all("SELECT * FROM bookings WHERE session_id = ? ORDER BY id", (session_id,))
        for row in rows:
            row["data"] = json.loads(row["data"])
        return rows
