"""SQLite-Grundgerüst für Bots. Zeitstempel liegen als ISO-Text in UTC vor und sind
so sortierbar. Domänen erweitern CoreDatabase um eigene Tabellen und Methoden."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

CORE_SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    timestamp TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sent (       -- verschickte Nachrichten samt Feedback
    id INTEGER PRIMARY KEY,
    message_id INTEGER,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    template TEXT,
    auto INTEGER NOT NULL DEFAULT 0,
    timestamp TEXT NOT NULL,
    vote INTEGER NOT NULL DEFAULT 0,    -- 1 oder -1
    reason TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,                 -- fakt (immer bekannt), thema (im Wechsel) oder regel
    text TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS meta (       -- was heute schon gelaufen ist
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_queue (  -- verpasste oder fehlgeschlagene Job-Läufe
    id TEXT PRIMARY KEY,
    job TEXT NOT NULL,
    run_at TEXT NOT NULL,               -- UTC, geplanter Ausführungszeitpunkt
    since TEXT NOT NULL DEFAULT '',     -- optionaler Catch-up Beginn
    done INTEGER NOT NULL DEFAULT 0
);
"""


def to_db(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def title_key(title: str) -> str:
    return " ".join(title.casefold().split())


class CoreDatabase:
    """Basisklasse mit den domänenfreien Tabellen. Aufrufer reichen eigenes
    Schema und Migrationen nach: super().__init__(path, SCHEMA, MIGRATIONS)."""

    def __init__(self, path: str, schema: str = "",
                 migrations: tuple[tuple[str, dict[str, str]], ...] = (),
                 *, check_same_thread: bool = True):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path, isolation_level=None,  # Autocommit
                                   check_same_thread=check_same_thread)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(CORE_SCHEMA + schema)
        for table, columns in migrations:
            self.ensure_columns(table, columns)

    def ensure_columns(self, table: str, columns: dict[str, str]) -> None:
        """Fehlende Spalten nachtragen, z. B. {"lat": "REAL"} für alte Datenbanken."""
        existing = {r["name"] for r in self.con.execute(f"PRAGMA table_info({table})")}
        for name, ddl in columns.items():
            if name not in existing:
                self.con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    @contextmanager
    def _transaction(self):
        self.con.execute("BEGIN")
        try:
            yield
        except BaseException:
            self.con.execute("ROLLBACK")
            raise
        self.con.execute("COMMIT")

    # --- meta ---
    def get(self, key: str) -> str | None:
        row = self.con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set(self, key: str, value: str) -> None:
        self.con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    # --- job queue ---
    def enqueue_job(self, job: str, run_at: datetime, since: datetime | None = None,
                    refresh: bool = False) -> None:
        """Eindeutig pro geplantem Lauf; refresh wiederholt einen Catch-up nach Sync."""
        id_ = (f"catchup:{job}:{to_db(since)}" if since else f"job:{job}:{to_db(run_at)}")
        values = (id_, job, to_db(run_at), to_db(since) if since else "", 0)
        if refresh:
            self.con.execute(
                """INSERT INTO job_queue (id, job, run_at, since, done) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET run_at = excluded.run_at, done = 0""",
                values,
            )
        else:
            self.con.execute(
                """INSERT INTO job_queue (id, job, run_at, since, done) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET run_at = excluded.run_at
                   WHERE job_queue.done = 0""",
                values,
            )

    def pending_jobs(self) -> list[sqlite3.Row]:
        return self.con.execute(
            "SELECT * FROM job_queue WHERE done = 0 ORDER BY run_at, rowid"
        ).fetchall()

    def has_pending_jobs(self) -> bool:
        return self.con.execute("SELECT 1 FROM job_queue WHERE done = 0 LIMIT 1").fetchone() is not None

    def has_pending_job(self, job: str) -> bool:
        return self.con.execute(
            "SELECT 1 FROM job_queue WHERE job = ? AND done = 0 LIMIT 1", (job,)
        ).fetchone() is not None

    def pending_since(self, job: str) -> str | None:
        """Frühester noch offener Catch-up-Zeitpunkt für einen Job."""
        row = self.con.execute(
            """SELECT since FROM job_queue
               WHERE job = ? AND done = 0 AND since <> ''
               ORDER BY since LIMIT 1""",
            (job,),
        ).fetchone()
        return row["since"] if row else None

    def mark_job_done(self, job_id: str) -> None:
        self.con.execute("UPDATE job_queue SET done = 1 WHERE id = ?", (job_id,))

    def prune_done_jobs(self, before: datetime) -> None:
        self.con.execute("DELETE FROM job_queue WHERE done = 1 AND run_at < ?", (to_db(before),))

    # --- history ---
    def add_message(self, role: str, content: str, now: datetime) -> None:
        self.con.execute(
            "INSERT INTO history (role, content, timestamp) VALUES (?, ?, ?)",
            (role, content, to_db(now)),
        )

    def recent_messages(self, limit: int = 20) -> list[sqlite3.Row]:
        rows = self.con.execute(
            "SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return rows[::-1]

    # --- verschickte Nachrichten und Feedback ---
    def add_sent(self, kind: str, content: str, now: datetime, template: str | None = None,
                 auto: bool = False) -> int:
        return self.con.execute(
            "INSERT INTO sent (kind, content, template, auto, timestamp) VALUES (?, ?, ?, ?, ?)",
            (kind, content, template, int(auto), to_db(now)),
        ).lastrowid

    def delete_sent(self, sent_id: int) -> None:
        self.con.execute("DELETE FROM sent WHERE id = ?", (sent_id,))

    def set_sent_message(self, sent_id: int, message_id: int) -> None:
        self.con.execute("UPDATE sent SET message_id = ? WHERE id = ?", (message_id, sent_id))

    def sent_by_message(self, message_id: int) -> sqlite3.Row | None:
        return self.con.execute(
            "SELECT * FROM sent WHERE message_id = ? ORDER BY id DESC", (message_id,)).fetchone()

    def vote(self, sent_id: int, vote: int, reason: str | None = None) -> None:
        self.con.execute(
            "UPDATE sent SET vote = ?, reason = ? WHERE id = ?", (vote, reason, sent_id))

    def note(self, sent_id: int, note: str) -> None:
        self.con.execute("UPDATE sent SET note = ? WHERE id = ?", (note, sent_id))

    def votes_since(self, since: datetime) -> list[sqlite3.Row]:
        return self.con.execute(
            "SELECT * FROM sent WHERE vote != 0 AND timestamp >= ? ORDER BY id", (to_db(since),)
        ).fetchall()

    # --- Profil ---
    def add_profile(self, kind: str, text: str) -> int:
        self.con.execute("INSERT OR IGNORE INTO profile (kind, text) VALUES (?, ?)", (kind, text))
        return self.con.execute("SELECT id FROM profile WHERE text = ?", (text,)).fetchone()["id"]

    def profile(self) -> list[sqlite3.Row]:
        return self.con.execute("SELECT * FROM profile ORDER BY kind, id").fetchall()

    def delete_profile(self, entry_id: int) -> str | None:
        rows = self.con.execute(
            "DELETE FROM profile WHERE id = ? RETURNING text", (entry_id,)
        ).fetchall()
        return rows[0]["text"] if rows else None
