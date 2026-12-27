# CIS382_Fall2026_Group1_Project
### Employee Leave Management System — Bank of Jordan

A cloud-ready web application where employees request annual leave and a manager approves or rejects it, enforcing the 14-day annual limit of the Jordanian Labour Law.

**Stack:** Python 3.10+ · Streamlit (web front end) · SQLite (database) · pandas / openpyxl (Excel import)

## Project structure

```
CIS382_Fall2026_Group1_Project/
├── UI.py                  # Web front end: all forms + navigation (Streamlit)
├── code.py                # Backend: database layer + business rules
├── employees.data.xlsx    # Source data: 100 employees (1 manager, 99 employees)
├── leave_system.db        # SQLite database (created automatically if missing)
├── seed_demo_data.py      # Resets the DB and loads sample requests for the demo
├── requirements.txt       # Python packages
├── tests/
│   └── test_backend.py    # 16 automated test cases (TC-01 … TC-16)
├── .streamlit/config.toml # Theme + server settings
└── .vscode/launch.json    # One-click run configurations for VS Code
```

## How to run (VS Code)

1. Open the folder in VS Code: **File → Open Folder → CIS382_Fall2026_Group1_Project**
2. Open a terminal (**Terminal → New Terminal**) and install the packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Start the app:
   ```bash
   streamlit run UI.py
   ```
   or press **F5** and choose **"Run Leave System (Streamlit)"**.
4. The browser opens at http://localhost:8501

## Demo accounts

| Role     | Employee ID | Password  |
|----------|-------------|-----------|
| Manager  | 1001        | JA0eZM2C  |
| Employee | 1002        | zfpbSgwT  |
| Employee | 1003        | AM2GdAUI  |

## Useful commands

```bash
python code.py                               # backend self-test (DB + logins)
python -m unittest discover -s tests -v      # run the 16 test cases
python seed_demo_data.py                     # reset DB with fresh demo data
```

## Forms and navigation

| Role     | Pages (sidebar menu)                                                     |
|----------|---------------------------------------------------------------------------|
| All      | Login                                                                     |
| Employee | Dashboard · New Leave Request · My Requests · My Profile                  |
| Manager  | Dashboard · Pending Requests · All Requests · Employees · My Profile       |

Every inner page also has a breadcrumb, quick-action buttons and a **Log out** button that returns to the Login form.
