import sqlite3
import hashlib
import os
from datetime import date

import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "leave_system.db")
EXCEL_PATH = os.path.join(BASE_DIR, "employees.data.xlsx")

MAX_ANNUAL_LEAVE_DAYS = 14

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_CANCELLED = "cancelled"

MIN_PASSWORD_LENGTH = 6


def get_db_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str) -> str:
    return hashlib.sha256(str(password).strip().encode("utf-8")).hexdigest()


def init_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            days_used INTEGER NOT NULL DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            employee_name TEXT NOT NULL,
            reason TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            days_count INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            resolution TEXT,
            submission_date TEXT NOT NULL,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    conn.commit()

    cursor.execute("SELECT COUNT(*) FROM employees")
    count = cursor.fetchone()[0]

    if count == 0 and os.path.exists(EXCEL_PATH):
        print(f"[*] Importing employees from: {EXCEL_PATH} ...")
        df = pd.read_excel(EXCEL_PATH)

        rows_to_insert = []
        for _, row in df.iterrows():
            emp_id = str(int(row["EmployeeID"]))
            name = str(row["FullName"]).strip()
            plain_pass = str(row["Password"]).strip()
            role_raw = str(row["Role"]).strip().lower()
            role = "manager" if role_raw == "manager" else "employee"
            email = f"{emp_id}@jordan-bank.jo"
            days_used = 0

            rows_to_insert.append(
                (emp_id, name, email, hash_password(plain_pass), role, days_used)
            )

        cursor.executemany("""
            INSERT OR IGNORE INTO employees (id, name, email, password, role, days_used)
            VALUES (?, ?, ?, ?, ?, ?)
        """, rows_to_insert)
        conn.commit()
        print(f"[+] Imported {len(rows_to_insert)} employees successfully.")

    conn.close()


def authenticate_user(emp_id: str, plain_password: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, email, role, days_used
        FROM employees
        WHERE id = ? AND password = ?
    """, (str(emp_id).strip(), hash_password(plain_password)))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None


def get_employee(emp_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, email, role, days_used
        FROM employees
        WHERE id = ?
    """, (str(emp_id).strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def change_password(emp_id: str, current_password: str, new_password: str):
    if not authenticate_user(emp_id, current_password):
        return False, "Current password is incorrect."
    new_password = str(new_password).strip()
    if len(new_password) < MIN_PASSWORD_LENGTH:
        return False, f"New password must be at least {MIN_PASSWORD_LENGTH} characters."
    if new_password == str(current_password).strip():
        return False, "New password must be different from the current one."

    conn = get_db_connection()
    conn.execute(
        "UPDATE employees SET password = ? WHERE id = ?",
        (hash_password(new_password), str(emp_id).strip()),
    )
    conn.commit()
    conn.close()
    return True, "Password changed successfully."


def get_pending_days(emp_id: str) -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COALESCE(SUM(days_count), 0) FROM requests WHERE employee_id = ? AND status = ?",
        (str(emp_id).strip(), STATUS_PENDING),
    )
    total = cursor.fetchone()[0]
    conn.close()
    return int(total)


def get_leave_balance(emp_id: str):
    emp = get_employee(emp_id)
    if not emp:
        return None
    used = int(emp["days_used"])
    pending = get_pending_days(emp_id)
    available = max(MAX_ANNUAL_LEAVE_DAYS - used - pending, 0)
    return {
        "limit": MAX_ANNUAL_LEAVE_DAYS,
        "used": used,
        "pending": pending,
        "remaining": max(MAX_ANNUAL_LEAVE_DAYS - used, 0),
        "available": available,
    }


def has_overlapping_request(emp_id: str, start_date: str, end_date: str) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) FROM requests
        WHERE employee_id = ?
          AND status IN (?, ?)
          AND start_date <= ?
          AND end_date >= ?
    """, (str(emp_id).strip(), STATUS_PENDING, STATUS_APPROVED, str(end_date), str(start_date)))
    overlaps = cursor.fetchone()[0] > 0
    conn.close()
    return overlaps


def add_leave_request(emp_id: str, emp_name: str, reason: str,
                      start_date: str, end_date: str, days_count: int):
    emp = get_employee(emp_id)
    if not emp:
        return False, "Employee not found."

    reason = str(reason).strip()
    if not reason:
        return False, "Please enter a reason for the leave."
    if str(end_date) < str(start_date):
        return False, "End date cannot be before the start date."
    if str(start_date) < str(date.today()):
        return False, "Start date cannot be in the past."
    if int(days_count) <= 0:
        return False, "Leave must be at least one day."

    balance = get_leave_balance(emp_id)

    if balance["used"] >= MAX_ANNUAL_LEAVE_DAYS:
        return False, "You have used your full annual leave balance (14 days). No more requests allowed."

    if int(days_count) > balance["available"]:
        return False, (
            f"Requested days ({days_count}) exceed your available balance "
            f"({balance['available']} days, after counting {balance['pending']} pending day(s))."
        )

    if has_overlapping_request(emp_id, start_date, end_date):
        return False, "These dates overlap another pending or approved request."

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO requests (employee_id, employee_name, reason, start_date, end_date,
                              days_count, status, submission_date)
        VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
    """, (str(emp_id).strip(), emp_name, reason, str(start_date), str(end_date),
          int(days_count), str(date.today())))
    conn.commit()
    conn.close()
    return True, "Leave request submitted successfully. Waiting for manager approval."


def cancel_request(request_id: int, emp_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT employee_id, status FROM requests WHERE id = ?", (int(request_id),))
    req = cursor.fetchone()

    if not req or req["employee_id"] != str(emp_id).strip():
        conn.close()
        return False, "Request not found."
    if req["status"] != STATUS_PENDING:
        conn.close()
        return False, "Only pending requests can be cancelled."

    cursor.execute(
        "UPDATE requests SET status = ?, resolution = ? WHERE id = ?",
        (STATUS_CANCELLED, "Cancelled by the employee", int(request_id)),
    )
    conn.commit()
    conn.close()
    return True, f"Request #{request_id} was cancelled."


def fetch_employee_requests(emp_id: str):
    conn = get_db_connection()
    df = pd.read_sql_query(
        "SELECT * FROM requests WHERE employee_id = ? ORDER BY id DESC",
        conn,
        params=(str(emp_id).strip(),),
    )
    conn.close()
    return df


def fetch_pending_requests():
    conn = get_db_connection()
    df = pd.read_sql_query(
        "SELECT * FROM requests WHERE status = 'pending' ORDER BY id ASC", conn
    )
    conn.close()
    return df


def fetch_all_requests():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM requests ORDER BY id DESC", conn)
    conn.close()
    return df


def fetch_all_employees():
    conn = get_db_connection()
    df = pd.read_sql_query("""
        SELECT e.id, e.name, e.email, e.role, e.days_used,
               COALESCE(SUM(CASE WHEN r.status = 'pending' THEN r.days_count END), 0) AS pending_days
        FROM employees e
        LEFT JOIN requests r ON r.employee_id = e.id
        GROUP BY e.id
        ORDER BY CAST(e.id AS INTEGER)
    """, conn)
    conn.close()
    df["remaining_days"] = (MAX_ANNUAL_LEAVE_DAYS - df["days_used"]).clip(lower=0)
    return df


def decide_request(request_id: int, decision: str, manager_note: str = ""):
    decision = str(decision).lower().strip()
    if decision not in (STATUS_APPROVED, STATUS_REJECTED):
        return False, "Invalid decision."

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT employee_id, days_count, status FROM requests WHERE id = ?", (int(request_id),))
    req = cursor.fetchone()

    if not req:
        conn.close()
        return False, "Request not found."
    if req["status"] != STATUS_PENDING:
        conn.close()
        return False, "A decision was already made on this request."

    emp_id = req["employee_id"]
    days_count = int(req["days_count"])

    cursor.execute("SELECT days_used FROM employees WHERE id = ?", (emp_id,))
    emp = cursor.fetchone()
    days_used = int(emp["days_used"]) if emp else 0

    if decision == STATUS_APPROVED:
        if days_used + days_count > MAX_ANNUAL_LEAVE_DAYS:
            cursor.execute("""
                UPDATE requests
                SET status = 'rejected',
                    resolution = 'Auto-rejected: annual limit of 14 days would be exceeded'
                WHERE id = ?
            """, (int(request_id),))
            conn.commit()
            conn.close()
            return False, "Auto-rejected: the employee would exceed the 14-day annual limit."

        cursor.execute(
            "UPDATE requests SET status = 'approved', resolution = ? WHERE id = ?",
            (manager_note.strip() if manager_note.strip() else "Approved", int(request_id)),
        )
        cursor.execute(
            "UPDATE employees SET days_used = days_used + ? WHERE id = ?",
            (days_count, emp_id),
        )
    else:
        cursor.execute(
            "UPDATE requests SET status = 'rejected', resolution = ? WHERE id = ?",
            (manager_note.strip() if manager_note.strip() else "Rejected by management", int(request_id)),
        )

    conn.commit()
    conn.close()
    return True, f"Decision recorded: request #{request_id} {decision}."


def get_dashboard_statistics():
    conn = get_db_connection()
    cursor = conn.cursor()

    stats = {}
    for status in (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED, STATUS_CANCELLED):
        cursor.execute("SELECT COUNT(*) FROM requests WHERE status = ?", (status,))
        stats[status] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM employees")
    stats["total_employees"] = cursor.fetchone()[0]

    cursor.execute("SELECT COALESCE(SUM(days_used), 0) FROM employees")
    stats["total_days_approved"] = cursor.fetchone()[0]

    conn.close()
    return stats


if __name__ == "__main__":
    print("=" * 60)
    print("Running code.py - database check and system setup")
    print("=" * 60)

    init_database()
    stats = get_dashboard_statistics()

    print("\nCurrent system statistics:")
    print(f"  - Employees in database : {stats['total_employees']}")
    print(f"  - Pending requests      : {stats['pending']}")
    print(f"  - Approved requests     : {stats['approved']}")
    print(f"  - Rejected requests     : {stats['rejected']}")
    print(f"  - Cancelled requests    : {stats['cancelled']}")

    manager = authenticate_user("1001", "JA0eZM2C")
    if manager:
        print(f"\n[OK] Manager login works: {manager['name']} ({manager['role']})")

    emp = authenticate_user("1002", "zfpbSgwT")
    if emp:
        print(f"[OK] Employee login works: {emp['name']} (days used: {emp['days_used']}/14)")

    print("\n[+] code.py is ready.")
