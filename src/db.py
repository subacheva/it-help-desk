"""Physical schema of Lab 2 and fictional, repeatable demo data."""
import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS support_engineers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS it_services (
    id INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    name TEXT NOT NULL UNIQUE,
    accepting_tickets INTEGER NOT NULL CHECK (accepting_tickets IN (0, 1))
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    service_id INTEGER NOT NULL REFERENCES it_services(id),
    engineer_id INTEGER REFERENCES support_engineers(id),
    subject TEXT NOT NULL CHECK (length(trim(subject)) BETWEEN 1 AND 120),
    description TEXT NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 2000),
    submitted_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN
        ('Submitted', 'InProgress', 'Resolved', 'Closed', 'Cancelled')),
    resolution TEXT,
    CHECK (status NOT IN ('InProgress', 'Resolved', 'Closed') OR engineer_id IS NOT NULL),
    CHECK (status NOT IN ('Resolved', 'Closed') OR
        (resolution IS NOT NULL AND length(trim(resolution)) > 0))
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent_at TEXT
);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def initialize(path):
    with closing(connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        try:
            db.executemany('INSERT OR IGNORE INTO employees VALUES (?, ?, ?)', [
                (1, 'Demo Employee A', 'employee-a@example.test'),
                (2, 'Demo Employee B', 'employee-b@example.test')])
            db.executemany('INSERT OR IGNORE INTO support_engineers VALUES (?, ?, ?)', [
                (1, 'Demo Engineer A', 'engineer-a@example.test'),
                (2, 'Demo Engineer B', 'engineer-b@example.test')])
            db.execute("INSERT OR IGNORE INTO categories VALUES (1, 'Infrastructure')")
            db.executemany('INSERT OR IGNORE INTO it_services VALUES (?, ?, ?, ?)', [
                (1, 1, 'Company VPN', 1), (2, 1, 'Retired Build Server', 0)])
            db.commit()
        except Exception:
            db.rollback()
            raise
