import math
import os
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "dev-secret-key"  # needed for flash messages

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db.sqlite")
PER_PAGE = 5
DEPARTMENTS = ["HR", "Engineering", "Finance", "Marketing", "Sales"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    # Delete the database if it exists, then regenerate it
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            department TEXT NOT NULL,
            position TEXT NOT NULL,
            salary REAL NOT NULL
        )
        """
    )

    # Seed data
    first = ["Amit", "Sneha", "Rahul", "Priya", "Vikram", "Anjali", "Rohan",
             "Neha", "Karan", "Pooja", "Arjun", "Divya"]
    last = ["Sharma", "Patil", "Rao", "Desai", "Kulkarni", "Joshi"]
    positions = {
        "HR": "HR Executive",
        "Engineering": "Software Engineer",
        "Finance": "Accountant",
        "Marketing": "Marketing Associate",
        "Sales": "Sales Representative",
    }
    rows = []
    for i in range(23):
        name = f"{first[i % len(first)]} {last[i % len(last)]}"
        dept = DEPARTMENTS[i % len(DEPARTMENTS)]
        email = f"{name.lower().replace(' ', '.')}{i}@company.com"
        rows.append((name, email, dept, positions[dept], 30000 + i * 2500))
    conn.executemany(
        "INSERT INTO employees (name, email, department, position, salary) "
        "VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def redirect_back():
    """Redirect to the list, keeping the current search, filter and page."""
    return redirect(
        url_for(
            "index",
            q=request.form.get("q") or None,
            department=request.form.get("department_filter") or None,
            page=request.form.get("page") or None,
        )
    )


def read_form():
    """Return (data, error) from the employee form."""
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    department = request.form.get("department", "").strip()
    position = request.form.get("position", "").strip()
    try:
        salary = float(request.form.get("salary", ""))
    except ValueError:
        return None, "Salary must be a number."
    if not (name and email and department and position):
        return None, "All fields are required."
    if department not in DEPARTMENTS:
        return None, "Invalid department."
    if salary < 0:
        return None, "Salary cannot be negative."
    return (name, email, department, position, salary), None


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    page = request.args.get("page", 1, type=int)
    edit_id = request.args.get("edit", type=int)

    where, params = [], []
    if q:
        where.append("(name LIKE ? OR email LIKE ? OR position LIKE ?)")
        params += [f"%{q}%"] * 3
    if department:
        where.append("department = ?")
        params.append(department)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    db = get_db()
    total = db.execute(
        f"SELECT COUNT(*) FROM employees {where_sql}", params
    ).fetchone()[0]
    total_pages = max(1, math.ceil(total / PER_PAGE))
    page = max(1, min(page, total_pages))

    employees = db.execute(
        f"SELECT * FROM employees {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()

    edit_employee = None
    if edit_id:
        edit_employee = db.execute(
            "SELECT * FROM employees WHERE id = ?", (edit_id,)
        ).fetchone()

    return render_template(
        "index.html",
        employees=employees,
        departments=DEPARTMENTS,
        q=q,
        department=department,
        page=page,
        total=total,
        total_pages=total_pages,
        start=(page - 1) * PER_PAGE + 1 if total else 0,
        end=min(page * PER_PAGE, total),
        edit_employee=edit_employee,
    )


@app.route("/add", methods=["POST"])
def add():
    data, error = read_form()
    if error:
        flash(error, "danger")
    else:
        try:
            db = get_db()
            db.execute(
                "INSERT INTO employees (name, email, department, position, salary) "
                "VALUES (?, ?, ?, ?, ?)",
                data,
            )
            db.commit()
            flash("Employee added.", "success")
        except sqlite3.IntegrityError:
            flash("An employee with this email already exists.", "danger")
    return redirect_back()


@app.route("/update/<int:employee_id>", methods=["POST"])
def update(employee_id):
    data, error = read_form()
    if error:
        flash(error, "danger")
    else:
        try:
            db = get_db()
            db.execute(
                "UPDATE employees SET name = ?, email = ?, department = ?, "
                "position = ?, salary = ? WHERE id = ?",
                data + (employee_id,),
            )
            db.commit()
            flash("Employee updated.", "success")
        except sqlite3.IntegrityError:
            flash("An employee with this email already exists.", "danger")
    return redirect_back()


@app.route("/delete/<int:employee_id>", methods=["POST"])
def delete(employee_id):
    db = get_db()
    db.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
    db.commit()
    flash("Employee deleted.", "warning")
    return redirect_back()


if __name__ == "__main__":
    # use_reloader=False prevents the DB from being wiped twice on debug restart
    init_db()
    app.run(debug=True, use_reloader=False)