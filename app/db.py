"""SQLite storage."""

import sqlite3

from flask import current_app, g

from .money import split

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    group_id INTEGER NOT NULL REFERENCES groups(id),
    name TEXT NOT NULL COLLATE NOCASE,
    UNIQUE (group_id, name)
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY,
    group_id INTEGER NOT NULL REFERENCES groups(id),
    payer_id INTEGER NOT NULL REFERENCES members(id),
    description TEXT NOT NULL,
    cents INTEGER NOT NULL CHECK (cents > 0)
);
CREATE TABLE IF NOT EXISTS shares (
    expense_id INTEGER NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
    member_id INTEGER NOT NULL REFERENCES members(id),
    cents INTEGER NOT NULL,
    PRIMARY KEY (expense_id, member_id)
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    get_db().executescript(SCHEMA)


def members(group_id):
    return get_db().execute(
        "SELECT id, name FROM members WHERE group_id = ? ORDER BY id", (group_id,)
    ).fetchall()


def expenses(group_id):
    return get_db().execute(
        """SELECT e.id, e.description, e.cents, p.name AS payer,
                  group_concat(m.name, ', ') AS participants
           FROM expenses e
           JOIN members p ON p.id = e.payer_id
           JOIN shares s ON s.expense_id = e.id
           JOIN members m ON m.id = s.member_id
           WHERE e.group_id = ?
           GROUP BY e.id ORDER BY e.id DESC""",
        (group_id,),
    ).fetchall()


def add_expense(group_id, payer_id, description, cents, participant_ids):
    db = get_db()
    with db:  # one transaction: the expense and its shares, or neither
        expense_id = db.execute(
            "INSERT INTO expenses (group_id, payer_id, description, cents)"
            " VALUES (?, ?, ?, ?)",
            (group_id, payer_id, description, cents),
        ).lastrowid
        db.executemany(
            "INSERT INTO shares (expense_id, member_id, cents) VALUES (?, ?, ?)",
            [(expense_id, m, c) for m, c in split(cents, participant_ids).items()],
        )


def balances(group_id):
    """{member_id: cents}; positive means the member is owed money."""
    result = {m["id"]: 0 for m in members(group_id)}
    db = get_db()
    for row in db.execute(
        "SELECT payer_id, cents FROM expenses WHERE group_id = ?", (group_id,)
    ):
        result[row["payer_id"]] += row["cents"]
    for row in db.execute(
        "SELECT s.member_id, s.cents FROM shares s"
        " JOIN expenses e ON e.id = s.expense_id WHERE e.group_id = ?",
        (group_id,),
    ):
        result[row["member_id"]] -= row["cents"]
    return result
