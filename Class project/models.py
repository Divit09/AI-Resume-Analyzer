"""
models.py
---------
OOP layer for User management.
Contains:
  - User       : Represents a single user record.
  - UserManager: Handles DB operations (register, login, fetch).
"""

import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash

# Path to the shared SQLite3 database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "resumes.db")


# ─────────────────────────────────────────────────────────────────────────────
# User Class
# ─────────────────────────────────────────────────────────────────────────────
class User:
    """
    Represents a registered user.

    Attributes
    ----------
    id            : int   – Primary key from the database.
    username      : str   – Display name chosen during registration.
    email         : str   – Unique email address used to log in.
    password_hash : str   – Bcrypt/PBKDF2 hashed password (never plain text!).
    """

    def __init__(self, id, username, email, password_hash):
        self.id            = id
        self.username      = username
        self.email         = email
        self.password_hash = password_hash

    def check_password(self, plain_password):
        """Return True if plain_password matches the stored hash."""
        return check_password_hash(self.password_hash, plain_password)

    def __repr__(self):
        return f"<User id={self.id} username={self.username}>"


# ─────────────────────────────────────────────────────────────────────────────
# UserManager Class
# ─────────────────────────────────────────────────────────────────────────────
class UserManager:
    """
    Handles all database operations related to users.
    All methods are static – no need to instantiate the class.
    """

    @staticmethod
    def _get_db():
        """Open and return a DB connection with Row factory."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def init_db():
        """Create the 'users' table if it does not already exist."""
        conn = UserManager._get_db()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()

    @staticmethod
    def register(username, email, password):
        """
        Register a new user.

        Returns
        -------
        (True,  None)        on success.
        (False, error_msg)   if email already exists or DB error.
        """
        # Hash the password before storing it
        hashed = generate_password_hash(password)
        try:
            conn = UserManager._get_db()
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, hashed)
            )
            conn.commit()
            conn.close()
            return True, None
        except sqlite3.IntegrityError:
            # UNIQUE constraint on email was violated
            return False, "An account with this email already exists."
        except Exception as e:
            return False, str(e)

    @staticmethod
    def login(email, password):
        """
        Validate login credentials.

        Returns
        -------
        User object  if credentials are correct.
        None         if email not found or password wrong.
        """
        conn = UserManager._get_db()
        row  = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if row is None:
            return None  # Email not found

        user = User(row["id"], row["username"], row["email"], row["password_hash"])

        # Check the submitted password against the stored hash
        if user.check_password(password):
            return user
        return None

    @staticmethod
    def get_by_id(user_id):
        """
        Fetch a User by their primary key (used to restore session).

        Returns
        -------
        User object or None.
        """
        conn = UserManager._get_db()
        row  = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        conn.close()

        if row:
            return User(row["id"], row["username"], row["email"], row["password_hash"])
        return None
