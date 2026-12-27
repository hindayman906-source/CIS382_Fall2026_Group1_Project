import os
import importlib.util
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("leave_backend", os.path.join(BASE_DIR, "code.py"))
backend = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backend)


def d(offset):
    return str(date.today() + timedelta(days=offset))


def submit(emp_id, reason, start, end):
    emp = backend.get_employee(emp_id)
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    ok, msg = backend.add_leave_request(emp_id, emp["name"], reason, start, end, days)
    print(f"  {emp_id}: {msg}")


def last_id():
    return int(backend.fetch_all_requests().iloc[0]["id"])


if os.path.exists(backend.DB_PATH):
    os.remove(backend.DB_PATH)
backend.init_database()

print("Adding demo requests...")
submit("1003", "Family wedding in Irbid", d(5), d(6))
backend.decide_request(last_id(), "approved", "Approved - congratulations!")

submit("1004", "Annual family vacation", d(14), d(20))
backend.decide_request(last_id(), "approved", "Approved")

submit("1005", "Personal matters", d(2), d(2))
backend.decide_request(last_id(), "rejected", "Quarter-end closing - please choose another date")

submit("1002", "Travel to Amman for a family event", d(7), d(9))
submit("1006", "Medical appointment and recovery", d(3), d(4))
submit("1007", "Moving to a new apartment", d(10), d(12))

submit("1002", "Short break", d(25), d(25))
backend.cancel_request(last_id(), "1002")

print("Done:", backend.get_dashboard_statistics())
