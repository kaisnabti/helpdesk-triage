"""SQLite storage for the ticket queue."""
import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester TEXT NOT NULL,
    text TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    confidence REAL NOT NULL,
    reasons TEXT NOT NULL,
    reply TEXT NOT NULL,
    created TEXT NOT NULL,
    due TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    duplicate_of INTEGER,
    needs_review INTEGER NOT NULL DEFAULT 0
);
"""


def connect(path="tickets.db"):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def open_texts(db):
    return [(r["id"], r["text"]) for r in db.execute("SELECT id, text FROM tickets WHERE status='open'")]


def add(db, requester, text, result, created):
    cur = db.execute(
        "INSERT INTO tickets (requester, text, category, priority, confidence, reasons, reply,"
        " created, due, duplicate_of, needs_review) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (requester, text, result.category, result.priority, result.confidence,
         "; ".join(result.reasons), result.reply, created.isoformat(timespec="seconds"),
         result.due.isoformat(timespec="seconds"), result.duplicate_of, int(result.needs_review)),
    )
    db.commit()
    return cur.lastrowid


def queue(db):
    """Open tickets, most urgent deadline first."""
    return db.execute("SELECT * FROM tickets WHERE status='open' ORDER BY due").fetchall()


def get(db, ticket_id):
    return db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()


def update(db, ticket_id, **fields):
    allowed = {"status", "category", "priority", "due", "needs_review"}
    for key, value in fields.items():
        if key in allowed:
            db.execute(f"UPDATE tickets SET {key}=? WHERE id=?", (value, ticket_id))
    db.commit()


def stats(db):
    now = datetime.now().isoformat(timespec="seconds")
    one = lambda q, *a: db.execute(q, a).fetchone()[0]
    return {
        "open": one("SELECT COUNT(*) FROM tickets WHERE status='open'"),
        "late": one("SELECT COUNT(*) FROM tickets WHERE status='open' AND due < ?", now),
        "p1": one("SELECT COUNT(*) FROM tickets WHERE status='open' AND priority='P1'"),
        "closed": one("SELECT COUNT(*) FROM tickets WHERE status='closed'"),
    }
