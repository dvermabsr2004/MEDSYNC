"""
database.py
-----------
SQLite data layer for the Medical Store Management System.

* Creates `medical_store.db` automatically on first run.
* Seeds a default admin user and realistic sample medicines.
* Exposes small, well-named functions so the GUI files never write raw SQL.
"""

import hashlib
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "medical_store.db")

LOW_STOCK_THRESHOLD = 10    # quantity below this is "low stock"
EXPIRY_ALERT_DAYS = 30      # expiring within this many days is "expiring soon"


# --------------------------------------------------------------------------
# Connection helper
# --------------------------------------------------------------------------
@contextmanager
def connect():
    """Yield a connection that commits on success, rolls back on error and
    always closes. Rows behave like dicts (row["name"])."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def hash_password(password):
    """Return a SHA-256 hex digest so passwords are not stored as plain text."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Schema + seed data
# --------------------------------------------------------------------------
def init_db():
    """Create tables (if missing) and insert default data on a fresh database."""
    with connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                   id       INTEGER PRIMARY KEY AUTOINCREMENT,
                   username TEXT NOT NULL UNIQUE,
                   password TEXT NOT NULL,
                   role     TEXT NOT NULL CHECK (role IN ('Admin', 'Staff'))
               )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS medicines (
                   med_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                   name        TEXT NOT NULL,
                   company     TEXT NOT NULL,
                   batch_no    TEXT NOT NULL,
                   expiry_date TEXT NOT NULL,              -- YYYY-MM-DD
                   price       REAL NOT NULL CHECK (price > 0),
                   quantity    INTEGER NOT NULL CHECK (quantity >= 0),
                   UNIQUE (name, batch_no)
               )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS sales (
                   bill_id        INTEGER PRIMARY KEY AUTOINCREMENT,
                   customer_name  TEXT NOT NULL,
                   customer_phone TEXT,
                   date           TEXT NOT NULL,           -- YYYY-MM-DD HH:MM:SS
                   total_amount   REAL NOT NULL,
                   items_summary  TEXT
               )"""
        )

        # Default users (only on a brand-new database)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                [
                    ("admin", hash_password("admin123"), "Admin"),
                    ("staff", hash_password("staff123"), "Staff"),
                ],
            )

        # Sample medicines (dates are relative to today so alerts always show)
        if conn.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] == 0:
            today = date.today()

            def d(days):
                return (today + timedelta(days=days)).strftime("%Y-%m-%d")

            conn.executemany(
                """INSERT INTO medicines
                   (name, company, batch_no, expiry_date, price, quantity)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    ("Paracetamol 500mg", "Micro Labs", "PCM2401", d(420), 30.00, 150),
                    ("Amoxicillin 500mg", "Cipla", "AMX2312", d(12), 85.50, 60),     # expiring
                    ("Cetirizine 10mg", "Sun Pharma", "CTZ2309", d(25), 22.00, 80),  # expiring
                    ("Azithromycin 500mg", "Zydus", "AZT2402", d(300), 120.00, 6),   # low stock
                    ("Pantoprazole 40mg", "Alkem", "PNT2405", d(520), 95.00, 200),
                    ("Cough Syrup 100ml", "Dabur", "CSY2211", d(-5), 68.00, 25),     # expired
                ],
            )


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
def authenticate(username, password):
    """Return {'id', 'username', 'role'} if credentials are valid, else None."""
    with connect() as conn:
        row = conn.execute(
            "SELECT id, username, role FROM users WHERE username = ? AND password = ?",
            (username, hash_password(password)),
        ).fetchone()
    return dict(row) if row else None


# --------------------------------------------------------------------------
# Medicine status helper (shared by dashboard / inventory / billing)
# --------------------------------------------------------------------------
def medicine_status(expiry_date, quantity):
    """
    Return (tag, label) describing a medicine's alert state.

    tag   : 'expired' | 'expiring' | 'low' | ''   (used to colour table rows)
    label : human readable text such as 'Expires in 12 day(s) + Low stock'
    """
    try:
        expiry = datetime.strptime(expiry_date, "%Y-%m-%d").date()
    except ValueError:
        return "", "Invalid date"

    days_left = (expiry - date.today()).days
    tag, parts = "", []

    if days_left < 0:
        tag = "expired"
        parts.append(f"EXPIRED ({abs(days_left)} day(s) ago)")
    elif days_left <= EXPIRY_ALERT_DAYS:
        tag = "expiring"
        parts.append(f"Expires in {days_left} day(s)")

    if quantity < LOW_STOCK_THRESHOLD:
        tag = tag or "low"
        parts.append(f"Low stock ({quantity} left)")

    return tag, " + ".join(parts) if parts else "OK"


# --------------------------------------------------------------------------
# Medicines (CRUD + search)
# --------------------------------------------------------------------------
def add_medicine(name, company, batch_no, expiry_date, price, quantity):
    """Insert a medicine and return its new id. Raises sqlite3.IntegrityError
    if the same name + batch already exists."""
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO medicines (name, company, batch_no, expiry_date, price, quantity)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, company, batch_no, expiry_date, price, quantity),
        )
        return cur.lastrowid


def update_medicine(med_id, name, company, batch_no, expiry_date, price, quantity):
    with connect() as conn:
        conn.execute(
            """UPDATE medicines
               SET name = ?, company = ?, batch_no = ?, expiry_date = ?, price = ?, quantity = ?
               WHERE med_id = ?""",
            (name, company, batch_no, expiry_date, price, quantity, med_id),
        )


def delete_medicine(med_id):
    with connect() as conn:
        conn.execute("DELETE FROM medicines WHERE med_id = ?", (med_id,))


def get_medicine(med_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM medicines WHERE med_id = ?", (med_id,)).fetchone()


def get_all_medicines():
    with connect() as conn:
        return conn.execute("SELECT * FROM medicines ORDER BY name COLLATE NOCASE").fetchall()


def search_medicines(keyword=""):
    """Search by medicine name or batch number (partial, case-insensitive)."""
    keyword = keyword.strip()
    if not keyword:
        return get_all_medicines()
    like = f"%{keyword}%"
    with connect() as conn:
        return conn.execute(
            """SELECT * FROM medicines
               WHERE name LIKE ? OR batch_no LIKE ?
               ORDER BY name COLLATE NOCASE""",
            (like, like),
        ).fetchall()


def get_sellable_medicines(keyword=""):
    """Medicines that can be billed: in stock AND not expired."""
    like = f"%{keyword.strip()}%"
    today = date.today().strftime("%Y-%m-%d")
    with connect() as conn:
        return conn.execute(
            """SELECT * FROM medicines
               WHERE quantity > 0 AND expiry_date >= ?
                 AND (name LIKE ? OR batch_no LIKE ?)
               ORDER BY name COLLATE NOCASE""",
            (today, like, like),
        ).fetchall()


# --------------------------------------------------------------------------
# Dashboard helpers
# --------------------------------------------------------------------------
def get_alerts():
    """Return a list of (tag, label, row) for expired / expiring / low-stock
    medicines, ordered by severity (expired first)."""
    alerts = []
    for row in get_all_medicines():
        tag, label = medicine_status(row["expiry_date"], row["quantity"])
        if tag:
            alerts.append((tag, label, row))
    severity = {"expired": 0, "expiring": 1, "low": 2}
    alerts.sort(key=lambda a: (severity[a[0]], a[2]["expiry_date"]))
    return alerts


def get_alert_groups():
    """
    Group medicines for the dashboard's "Urgent Alerts" card.

    Returns {'expired': [...], 'expiring': [...], 'low': [...]} where each item
    is a tuple (row, days_left). A medicine can appear in more than one group
    (e.g. expiring AND low stock).
    """
    groups = {"expired": [], "expiring": [], "low": []}
    today = date.today()

    for m in get_all_medicines():
        try:
            days = (datetime.strptime(m["expiry_date"], "%Y-%m-%d").date() - today).days
        except ValueError:
            days = None
        if days is not None:
            if days < 0:
                groups["expired"].append((m, days))
            elif days <= EXPIRY_ALERT_DAYS:
                groups["expiring"].append((m, days))
        if m["quantity"] < LOW_STOCK_THRESHOLD:
            groups["low"].append((m, days))

    groups["expired"].sort(key=lambda x: x[1])            # longest expired first
    groups["expiring"].sort(key=lambda x: x[1])           # soonest first
    groups["low"].sort(key=lambda x: x[0]["quantity"])    # lowest stock first
    return groups


def get_recent_sales(limit=5):
    """Latest bills, newest first (for 'Recent Sales Activity')."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM sales ORDER BY bill_id DESC LIMIT ?", (limit,)
        ).fetchall()


def get_dashboard_stats():
    """Numbers for the four summary cards (plus the expired count)."""
    medicines = get_all_medicines()
    today = date.today()
    low = expiring = expired = 0

    for m in medicines:
        if m["quantity"] < LOW_STOCK_THRESHOLD:
            low += 1
        try:
            days = (datetime.strptime(m["expiry_date"], "%Y-%m-%d").date() - today).days
        except ValueError:
            continue
        if days < 0:
            expired += 1
        elif days <= EXPIRY_ALERT_DAYS:
            expiring += 1

    with connect() as conn:
        revenue = conn.execute(
            "SELECT COALESCE(SUM(total_amount), 0) FROM sales WHERE substr(date, 1, 10) = ?",
            (today.strftime("%Y-%m-%d"),),
        ).fetchone()[0]

    return {
        "total": len(medicines),
        "low_stock": low,
        "expiring": expiring,
        "expired": expired,
        "revenue": revenue,
    }


# --------------------------------------------------------------------------
# Sales
# --------------------------------------------------------------------------
def create_sale(customer_name, customer_phone, items, total_amount):
    """
    Save a bill and deduct stock in ONE transaction.

    items : list of dicts with keys 'med_id', 'name', 'qty'
    Returns (bill_id, sale_date_string).
    Raises ValueError (and changes nothing) if any item lacks stock or is expired.
    """
    if not items:
        raise ValueError("The cart is empty.")

    now = datetime.now()
    sale_date = now.strftime("%Y-%m-%d %H:%M:%S")
    today = now.strftime("%Y-%m-%d")
    summary = "; ".join(f"{i['name']} x{i['qty']}" for i in items)

    with connect() as conn:
        for item in items:
            cur = conn.execute(
                """UPDATE medicines SET quantity = quantity - ?
                   WHERE med_id = ? AND quantity >= ? AND expiry_date >= ?""",
                (item["qty"], item["med_id"], item["qty"], today),
            )
            if cur.rowcount == 0:
                raise ValueError(
                    f"'{item['name']}' has insufficient stock or is expired. "
                    "No changes were made."
                )
        cur = conn.execute(
            """INSERT INTO sales (customer_name, customer_phone, date, total_amount, items_summary)
               VALUES (?, ?, ?, ?, ?)""",
            (customer_name, customer_phone, sale_date, total_amount, summary),
        )
        bill_id = cur.lastrowid

    return bill_id, sale_date


def get_sales(keyword="", date_from="", date_to=""):
    """Filter bills by customer name / phone / bill id and an optional date range
    (dates as YYYY-MM-DD, inclusive). Newest first."""
    query = "SELECT * FROM sales WHERE 1 = 1"
    params = []

    keyword = keyword.strip()
    if keyword:
        query += " AND (customer_name LIKE ? OR customer_phone LIKE ? OR CAST(bill_id AS TEXT) = ?)"
        params += [f"%{keyword}%", f"%{keyword}%", keyword]
    if date_from:
        query += " AND substr(date, 1, 10) >= ?"
        params.append(date_from)
    if date_to:
        query += " AND substr(date, 1, 10) <= ?"
        params.append(date_to)

    query += " ORDER BY bill_id DESC"
    with connect() as conn:
        return conn.execute(query, params).fetchall()
