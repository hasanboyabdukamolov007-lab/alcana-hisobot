"""SQLite ombori. Bitta fayl, server kerak emas."""
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    username TEXT,
    role TEXT NOT NULL,
    dept TEXT NOT NULL,
    start_day TEXT NOT NULL,
    end_day TEXT,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    day TEXT NOT NULL,
    answers TEXT NOT NULL,
    percent INTEGER NOT NULL,
    submitted_at TEXT NOT NULL,
    late INTEGER NOT NULL DEFAULT 0,
    group_msg_id INTEGER,
    UNIQUE(employee_id, day)
);
CREATE TABLE IF NOT EXISTS day_overrides (
    day TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('dam', 'ish')),
    note TEXT
);
CREATE TABLE IF NOT EXISTS excuses (
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    day TEXT NOT NULL,
    note TEXT,
    PRIMARY KEY (employee_id, day)
);
CREATE TABLE IF NOT EXISTS pending (
    tg_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    username TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sent_log (key TEXT PRIMARY KEY, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS group_members (
    tg_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    username TEXT,
    last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS onec_sent (key TEXT PRIMARY KEY, digest TEXT NOT NULL, payload TEXT NOT NULL, at TEXT NOT NULL);
"""


@dataclass
class Employee:
    id: int
    tg_id: int
    full_name: str
    username: str | None
    role: str
    dept: str
    start_day: date
    end_day: date | None
    active: bool
    tabel: str | None = None
    off_weekdays: frozenset[int] = frozenset()  # har hafta hisobot talab qilinmaydigan kunlar (0=du)
    off_note: str | None = None
    off_since: date | None = None  # istisno shu kundan amal qiladi


@dataclass
class Report:
    id: int
    employee_id: int
    day: date
    answers: dict
    percent: int
    submitted_at: datetime
    late: bool
    group_msg_id: int | None


def _emp(r) -> Employee:
    return Employee(
        r["id"], r["tg_id"], r["full_name"], r["username"], r["role"], r["dept"],
        date.fromisoformat(r["start_day"]),
        date.fromisoformat(r["end_day"]) if r["end_day"] else None,
        bool(r["active"]), r["tabel"],
        frozenset(int(x) for x in (r["off_weekdays"] or "").split(",") if x), r["off_note"],
        date.fromisoformat(r["off_since"]) if r["off_since"] else None,
    )


def _rep(r) -> Report:
    return Report(
        r["id"], r["employee_id"], date.fromisoformat(r["day"]), json.loads(r["answers"]),
        r["percent"], datetime.fromisoformat(r["submitted_at"]), bool(r["late"]), r["group_msg_id"],
    )


class DB:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(employees)")}
        if "tabel" not in cols:
            self.conn.execute("ALTER TABLE employees ADD COLUMN tabel TEXT")
        if "off_weekdays" not in cols:
            self.conn.execute("ALTER TABLE employees ADD COLUMN off_weekdays TEXT")
            self.conn.execute("ALTER TABLE employees ADD COLUMN off_note TEXT")
        if "off_since" not in {r["name"] for r in self.conn.execute("PRAGMA table_info(employees)")}:
            self.conn.execute("ALTER TABLE employees ADD COLUMN off_since TEXT")
        self.conn.commit()

    def _x(self, sql: str, args=()) -> sqlite3.Cursor:
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur

    # --- sozlamalar ---
    def get_setting(self, key: str) -> str | None:
        r = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None

    def set_setting(self, key: str, value: str) -> None:
        self._x("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def mark_sent(self, key: str, at: datetime) -> bool:
        """Bir martalik yuborishlar uchun. Avval yuborilgan bo'lsa False."""
        try:
            self._x("INSERT INTO sent_log(key, at) VALUES(?, ?)", (key, at.isoformat()))
            return True
        except sqlite3.IntegrityError:
            return False

    def was_sent(self, key: str) -> bool:
        return self.conn.execute("SELECT 1 FROM sent_log WHERE key=?", (key,)).fetchone() is not None

    # --- xodimlar ---
    def add_pending(self, tg_id: int, full_name: str, username: str | None, at: datetime) -> None:
        self._x(
            "INSERT INTO pending(tg_id, full_name, username, created_at) VALUES(?,?,?,?) "
            "ON CONFLICT(tg_id) DO UPDATE SET full_name=excluded.full_name, username=excluded.username",
            (tg_id, full_name, username, at.isoformat()),
        )

    def get_pending(self, tg_id: int):
        return self.conn.execute("SELECT * FROM pending WHERE tg_id=?", (tg_id,)).fetchone()

    def drop_pending(self, tg_id: int) -> None:
        self._x("DELETE FROM pending WHERE tg_id=?", (tg_id,))

    def add_employee(self, tg_id: int, full_name: str, username: str | None, role: str, dept: str, start: date) -> Employee:
        existing = self.employee_by_tg(tg_id)
        if existing:
            self._x(
                "UPDATE employees SET full_name=?, username=?, role=?, dept=?, active=1, end_day=NULL WHERE id=?",
                (full_name, username, role, dept, existing.id),
            )
            return self.employee(existing.id)
        cur = self._x(
            "INSERT INTO employees(tg_id, full_name, username, role, dept, start_day) VALUES(?,?,?,?,?,?)",
            (tg_id, full_name, username, role, dept, start.isoformat()),
        )
        return self.employee(cur.lastrowid)

    def employee(self, emp_id: int) -> Employee | None:
        r = self.conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
        return _emp(r) if r else None

    def employee_by_tg(self, tg_id: int) -> Employee | None:
        r = self.conn.execute("SELECT * FROM employees WHERE tg_id=?", (tg_id,)).fetchone()
        return _emp(r) if r else None

    def employees(self, active_only: bool = True) -> list[Employee]:
        sql = "SELECT * FROM employees" + (" WHERE active=1" if active_only else "") + " ORDER BY dept, full_name"
        return [_emp(r) for r in self.conn.execute(sql)]

    def update_employee(self, emp_id: int, **fields) -> None:
        allowed = {"full_name", "username", "role", "dept", "start_day", "end_day", "active", "tabel", "off_weekdays", "off_note", "off_since"}
        sets = []
        args = []
        for k, v in fields.items():
            if k not in allowed:
                raise ValueError(k)
            sets.append(f"{k}=?")
            args.append(v.isoformat() if isinstance(v, date) else v)
        self._x(f"UPDATE employees SET {', '.join(sets)} WHERE id=?", (*args, emp_id))

    # --- hisobotlar ---
    def save_report(self, emp_id: int, day: date, answers: dict, percent: int, at: datetime, late: bool) -> Report:
        self._x(
            "INSERT INTO reports(employee_id, day, answers, percent, submitted_at, late) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(employee_id, day) DO UPDATE SET answers=excluded.answers, percent=excluded.percent, "
            "submitted_at=excluded.submitted_at, late=excluded.late",
            (emp_id, day.isoformat(), json.dumps(answers, ensure_ascii=False), percent, at.isoformat(), int(late)),
        )
        return self.report(emp_id, day)

    def set_report_msg(self, report_id: int, msg_id: int | None) -> None:
        self._x("UPDATE reports SET group_msg_id=? WHERE id=?", (msg_id, report_id))

    def report(self, emp_id: int, day: date) -> Report | None:
        r = self.conn.execute("SELECT * FROM reports WHERE employee_id=? AND day=?", (emp_id, day.isoformat())).fetchone()
        return _rep(r) if r else None

    def reports_between(self, start: date, end: date) -> list[Report]:
        rows = self.conn.execute(
            "SELECT * FROM reports WHERE day BETWEEN ? AND ? ORDER BY day, submitted_at",
            (start.isoformat(), end.isoformat()),
        )
        return [_rep(r) for r in rows]

    # --- kunlar ---
    def set_override(self, day: date, kind: str, note: str | None) -> None:
        self._x(
            "INSERT INTO day_overrides(day, kind, note) VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET kind=excluded.kind, note=excluded.note",
            (day.isoformat(), kind, note),
        )

    def drop_override(self, day: date) -> None:
        self._x("DELETE FROM day_overrides WHERE day=?", (day.isoformat(),))

    def overrides(self) -> dict[date, tuple[str, str | None]]:
        return {date.fromisoformat(r["day"]): (r["kind"], r["note"]) for r in self.conn.execute("SELECT * FROM day_overrides")}

    def set_excuse(self, emp_id: int, day: date, note: str | None) -> None:
        self._x(
            "INSERT INTO excuses(employee_id, day, note) VALUES(?,?,?) ON CONFLICT(employee_id, day) DO UPDATE SET note=excluded.note",
            (emp_id, day.isoformat(), note),
        )

    def drop_excuse(self, emp_id: int, day: date) -> None:
        self._x("DELETE FROM excuses WHERE employee_id=? AND day=?", (emp_id, day.isoformat()))

    def excuses(self) -> dict[tuple[int, date], str | None]:
        return {(r["employee_id"], date.fromisoformat(r["day"])): r["note"] for r in self.conn.execute("SELECT * FROM excuses")}

    # --- guruh a'zolari (bot ko'rganlari) ---
    def upsert_member(self, tg_id: int, full_name: str, username: str | None, at: datetime) -> None:
        self._x(
            "INSERT INTO group_members(tg_id, full_name, username, last_seen) VALUES(?,?,?,?) "
            "ON CONFLICT(tg_id) DO UPDATE SET full_name=excluded.full_name, username=excluded.username, last_seen=excluded.last_seen",
            (tg_id, full_name, username, at.isoformat()))

    def remove_member(self, tg_id: int) -> None:
        self._x("DELETE FROM group_members WHERE tg_id=?", (tg_id,))

    def members(self) -> list[tuple[int, str, str | None]]:
        return [(r["tg_id"], r["full_name"], r["username"]) for r in
                self.conn.execute("SELECT * FROM group_members ORDER BY full_name")]

    # --- 1C ---
    def onec_sent(self) -> dict[str, tuple[str, str]]:
        return {r["key"]: (r["digest"], r["payload"]) for r in self.conn.execute("SELECT * FROM onec_sent")}

    def onec_mark(self, items: list[tuple[str, str, str]], at: datetime) -> None:
        self.conn.executemany(
            "INSERT INTO onec_sent(key, digest, payload, at) VALUES(?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET digest=excluded.digest, payload=excluded.payload, at=excluded.at",
            [(k, d, p, at.isoformat()) for k, d, p in items])
        self.conn.commit()

    def backup(self, target: str) -> None:
        """Ishlab turgan bazaning to'liq nusxasi (sqlite backup API — yozuv paytida ham xavfsiz)."""
        dest = sqlite3.connect(target)
        with closing(dest):
            self.conn.backup(dest)

    def close(self) -> None:
        with closing(self.conn):
            pass
