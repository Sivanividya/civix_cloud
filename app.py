from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import os
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)

# ---------------------------
# Config
# ---------------------------
UPLOAD_FOLDER = "static/uploads/reports"
RESOLVED_FOLDER = "static/uploads/resolved"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["RESOLVED_FOLDER"] = RESOLVED_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESOLVED_FOLDER, exist_ok=True)

DB_NAME = "civix.db"

# ---------------------------
# Database Helpers
# ---------------------------
def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_path TEXT NOT NULL,
            latitude TEXT,
            longitude TEXT,
            timestamp TEXT,
            assigned_department TEXT,
            status TEXT,
            resolved_image_path TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------------------------
# Home
# ---------------------------
@app.route("/")
def home():
    return redirect(url_for("citizen_reports"))

# ---------------------------
# Citizen: Report Page
# ---------------------------
@app.route("/citizen/report", methods=["GET", "POST"])
def citizen_report():
    if request.method == "POST":
        image = request.files["image"]
        latitude = request.form.get("latitude")
        longitude = request.form.get("longitude")

        if image:
            filename = secure_filename(image.filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            image.save(save_path)

            conn = get_db_connection()
            conn.execute(
                """INSERT INTO issues 
                   (image_path, latitude, longitude, timestamp, assigned_department, status, resolved_image_path) 
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (save_path, latitude, longitude,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 None, "Reported", None)
            )
            conn.commit()
            conn.close()

        return redirect(url_for("citizen_reports"))

    return render_template("citizen_report.html")

# ---------------------------
# Citizen: Reports / Status
# ---------------------------
@app.route("/citizen/reports")
def citizen_reports():
    conn = get_db_connection()
    issues = conn.execute("SELECT * FROM issues ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("citizen_reports.html", issues=issues)

@app.route("/citizen")
def citizen():
    return redirect(url_for("citizen_reports"))

# ---------------------------
# Admin Dashboard
# ---------------------------
@app.route("/admin/dashboard")
def admin_dashboard():
    conn = get_db_connection()
    total = conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM issues WHERE status!='Closed'").fetchone()[0]
    waiting = conn.execute("SELECT COUNT(*) FROM issues WHERE status='Resolved (Pending Admin Approval)'").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM issues WHERE status='Closed'").fetchone()[0]
    conn.close()

    return render_template("admin_dashboard.html",
                           total=total, pending=pending, waiting=waiting, resolved=resolved)

# ---------------------------
# Admin Reports (Assign)
# ---------------------------
@app.route("/admin/reports", methods=["GET", "POST"])
def admin_reports():
    conn = get_db_connection()

    if request.method == "POST":
        issue_id = request.form.get("issue_id")
        department = request.form.get("department")

        conn.execute(
            "UPDATE issues SET assigned_department=?, status='Assigned' WHERE id=?",
            (department.strip(), issue_id)
        )
        conn.commit()

    issues = conn.execute("SELECT * FROM issues ORDER BY id DESC").fetchall()
    conn.close()

    return render_template("admin_reports.html", issues=issues)

# ---------------------------
# Admin Approval
# ---------------------------
@app.route("/admin/approval")
def admin_approval():
    conn = get_db_connection()
    issues = conn.execute(
        "SELECT * FROM issues WHERE status='Resolved (Pending Admin Approval)'"
    ).fetchall()
    conn.close()
    return render_template("admin_approval.html", issues=issues)

@app.route("/admin/approve/<int:issue_id>", methods=["POST"])
def approve_issue(issue_id):
    conn = get_db_connection()
    conn.execute("UPDATE issues SET status='Closed' WHERE id=?", (issue_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin_approval"))

# ---------------------------
# Admin Pending & Resolved
# ---------------------------
@app.route("/admin/pending")
def admin_pending():
    conn = get_db_connection()
    issues = conn.execute("SELECT * FROM issues WHERE status!='Closed'").fetchall()
    conn.close()
    return render_template("admin_pending.html", issues=issues)

@app.route("/admin/resolved")
def admin_resolved():
    conn = get_db_connection()
    issues = conn.execute("SELECT * FROM issues WHERE status='Closed'").fetchall()
    conn.close()
    return render_template("admin_resolved.html", issues=issues)

# ---------------------------
# Department Dashboard
# ---------------------------
@app.route("/department/<dept>/dashboard")
def dept_dashboard(dept):
    conn = get_db_connection()

    reported = conn.execute(
        "SELECT COUNT(*) FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Assigned'",
        (dept,)
    ).fetchone()[0]

    waiting = conn.execute(
        "SELECT COUNT(*) FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Resolved (Pending Admin Approval)'",
        (dept,)
    ).fetchone()[0]

    solved = conn.execute(
        "SELECT COUNT(*) FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Closed'",
        (dept,)
    ).fetchone()[0]

    conn.close()

    return render_template("department_dashboard.html",
                           dept=dept, reported=reported, waiting=waiting, solved=solved)

# ---------------------------
# Department Pages
# ---------------------------
@app.route("/department/<dept>/reported")
def dept_reported(dept):
    conn = get_db_connection()
    issues = conn.execute(
        "SELECT * FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Assigned'",
        (dept,)
    ).fetchall()
    conn.close()
    return render_template("department_reported.html", issues=issues, dept=dept)

@app.route("/department/<dept>/waiting")
def dept_waiting(dept):
    conn = get_db_connection()
    issues = conn.execute(
        "SELECT * FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Resolved (Pending Admin Approval)'",
        (dept,)
    ).fetchall()
    conn.close()
    return render_template("department_waiting.html", issues=issues, dept=dept)

@app.route("/department/<dept>/solved")
def dept_solved(dept):
    conn = get_db_connection()
    issues = conn.execute(
        "SELECT * FROM issues WHERE TRIM(LOWER(assigned_department)) = TRIM(LOWER(?)) AND status='Closed'",
        (dept,)
    ).fetchall()
    conn.close()
    return render_template("department_solved.html", issues=issues, dept=dept)

# ---------------------------
# Department Upload Resolved Image
# ---------------------------
@app.route("/department/resolve/<int:issue_id>", methods=["POST"])
def resolve_issue(issue_id):
    image = request.files["resolved_image"]

    if image:
        filename = secure_filename(image.filename)
        save_path = os.path.join(app.config["RESOLVED_FOLDER"], filename)
        image.save(save_path)

        conn = get_db_connection()
        conn.execute(
            "UPDATE issues SET resolved_image_path=?, status='Resolved (Pending Admin Approval)' WHERE id=?",
            (save_path, issue_id)
        )
        conn.commit()
        conn.close()

    return redirect(request.referrer)

# ---------------------------
# Run App
# ---------------------------
if __name__ == "__main__":
    app.run(debug=True)
