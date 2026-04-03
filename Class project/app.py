"""
app.py
------
Main Flask application for the AI Resume Analyzer.
Features:
  - User authentication (register, login, logout) with sessions
  - Resume upload + skill analysis (CRUD with SQLite3)
  - Login-required protection on resume routes
"""

import os
import sqlite3
from functools import wraps

from flask import (Flask, render_template, request, redirect,
                   url_for, flash, session, g)
from werkzeug.utils import secure_filename

from resume_analyzer import extract_text, analyze_resume
from models import UserManager, User

# ─────────────────────────────────────────────────────────────────────────────
# App Configuration
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = "resume_secret_key_2024"          # Change in production!
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB limit


# ─────────────────────────────────────────────────────────────────────────────
# Database Helpers (for resumes table)
# ─────────────────────────────────────────────────────────────────────────────
DB_PATH = os.path.join(BASE_DIR, "resumes.db")

def get_db():
    """Open a connection to the shared SQLite3 database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create both the 'resumes' and 'users' tables on first run."""
    conn = get_db()
    # Resumes table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER,
            name         TEXT    NOT NULL,
            filename     TEXT    NOT NULL,
            word_count   INTEGER,
            skills_found TEXT,
            suggestions  TEXT,
            notes        TEXT,
            uploaded_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()
    # Users table (handled by UserManager OOP class)
    UserManager.init_db()


def allowed_file(filename):
    """Return True if the uploaded file has an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ─────────────────────────────────────────────────────────────────────────────
# Session Helpers
# ─────────────────────────────────────────────────────────────────────────────
def get_current_user():
    """Return the logged-in User object, or None if not authenticated."""
    user_id = session.get("user_id")
    if user_id:
        return UserManager.get_by_id(user_id)
    return None


def login_required(f):
    """
    Decorator: redirect to login page if the user is not authenticated.
    Usage:  @login_required  above any route function.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# Make current_user available in all templates automatically
@app.context_processor
def inject_user():
    return {"current_user": get_current_user()}


# ─────────────────────────────────────────────────────────────────────────────
# Auth Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/register", methods=["GET", "POST"])
def register():
    """Show registration form (GET) and handle new user sign-up (POST)."""
    # If already logged in, redirect to home
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm_password", "")

        # --- Simple validation ---
        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("register.html")

        # --- Register via UserManager ---
        success, error = UserManager.register(username, email, password)
        if success:
            flash("Account created! Please log in.", "success")
            return redirect(url_for("login"))
        else:
            flash(error, "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Show login form (GET) and authenticate the user (POST)."""
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.", "danger")
            return render_template("login.html")

        # --- Validate credentials via UserManager ---
        user = UserManager.login(email, password)
        if user:
            session["user_id"]   = user.id
            session["username"]  = user.username
            flash(f"Welcome back, {user.username}! 👋", "success")
            return redirect(url_for("index"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Clear the session and redirect to the login page."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ─────────────────────────────────────────────────────────────────────────────
# Resume Routes (CRUD) – all protected with @login_required
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Home page – list all resumes uploaded by the current user."""
    if not session.get("user_id"):
        return render_template("index.html", resumes=[])

    conn = get_db()
    resumes = conn.execute(
        "SELECT * FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC",
        (session["user_id"],)
    ).fetchall()
    conn.close()
    return render_template("index.html", resumes=resumes)


@app.route("/upload", methods=["POST"])
@login_required
def upload():
    """Upload a PDF resume, analyse it, and save to DB (CREATE)."""
    name = request.form.get("name", "").strip()
    file = request.files.get("resume")

    if not name:
        flash("Please enter your name.", "danger")
        return redirect(url_for("index"))

    if not file or file.filename == "":
        flash("Please select a PDF file.", "danger")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash("Only PDF files are allowed.", "danger")
        return redirect(url_for("index"))

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    # Analyse the resume
    text   = extract_text(filepath)
    result = analyze_resume(text)

    # Flatten skills dict → semicolon-separated string for storage
    skills_str = "; ".join(
        f"{cat}: {', '.join(skills)}"
        for cat, skills in result["found_skills"].items()
    )
    suggestions_str = " | ".join(result["suggestions"])

    conn = get_db()
    cursor = conn.execute(
        """INSERT INTO resumes (user_id, name, filename, word_count, skills_found, suggestions)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session["user_id"], name, filename,
         result["word_count"], skills_str, suggestions_str)
    )
    resume_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return redirect(url_for("result", resume_id=resume_id))


@app.route("/result/<int:resume_id>")
@login_required
def result(resume_id):
    """Display analysis result for a single resume (READ)."""
    conn = get_db()
    resume = conn.execute(
        "SELECT * FROM resumes WHERE id = ? AND user_id = ?",
        (resume_id, session["user_id"])
    ).fetchone()
    conn.close()

    if not resume:
        flash("Resume not found.", "danger")
        return redirect(url_for("index"))

    # Re-parse stored strings back into lists for the template
    skills_list = []
    if resume["skills_found"]:
        for chunk in resume["skills_found"].split(";"):
            chunk = chunk.strip()
            if ":" in chunk:
                cat, skills = chunk.split(":", 1)
                skills_list.append((cat.strip(), [s.strip() for s in skills.split(",")]))

    suggestions = [s.strip() for s in resume["suggestions"].split("|")] \
                  if resume["suggestions"] else []

    return render_template("result.html", resume=resume,
                           skills_list=skills_list, suggestions=suggestions)


@app.route("/edit/<int:resume_id>", methods=["GET", "POST"])
@login_required
def edit(resume_id):
    """Edit resume name and notes (UPDATE)."""
    conn = get_db()
    resume = conn.execute(
        "SELECT * FROM resumes WHERE id = ? AND user_id = ?",
        (resume_id, session["user_id"])
    ).fetchone()

    if not resume:
        flash("Resume not found.", "danger")
        conn.close()
        return redirect(url_for("index"))

    if request.method == "POST":
        new_name  = request.form.get("name", "").strip()
        new_notes = request.form.get("notes", "").strip()

        if not new_name:
            flash("Name cannot be empty.", "danger")
        else:
            conn.execute(
                "UPDATE resumes SET name = ?, notes = ? WHERE id = ?",
                (new_name, new_notes, resume_id)
            )
            conn.commit()
            flash("Resume updated successfully!", "success")
            conn.close()
            return redirect(url_for("index"))

    conn.close()
    return render_template("edit.html", resume=resume)


@app.route("/delete/<int:resume_id>", methods=["POST"])
@login_required
def delete(resume_id):
    """Delete a resume record and the uploaded PDF file (DELETE)."""
    conn = get_db()
    resume = conn.execute(
        "SELECT filename FROM resumes WHERE id = ? AND user_id = ?",
        (resume_id, session["user_id"])
    ).fetchone()

    if resume:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], resume["filename"])
        if os.path.exists(filepath):
            os.remove(filepath)
        conn.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        conn.commit()
        flash("Resume deleted.", "info")

    conn.close()
    return redirect(url_for("index"))


# ─────────────────────────────────────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
