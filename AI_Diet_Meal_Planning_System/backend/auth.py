"""Authentication helpers, input validation, and role-based route decorators."""

import re
from functools import wraps
from flask import abort, flash, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def validate_registration_input(full_name, email, password, confirm_password):
    """Validate user registration fields and return a list of error messages."""
    errors = []
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()

    if len(clean_name) < 2:
        errors.append("Full name must be at least 2 characters long.")
    if not EMAIL_REGEX.match(clean_email):
        errors.append("Please enter a valid email address.")
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters long.")
    if password != confirm_password:
        errors.append("Password and confirm password do not match.")

    return errors


def hash_password(raw_password):
    """Generate a salted Werkzeug password hash."""
    return generate_password_hash(raw_password)


def verify_password(password_hash, raw_password):
    """Verify a plaintext password against its stored hash."""
    if not password_hash or not raw_password:
        return False
    return check_password_hash(password_hash, raw_password)


def login_user_session(user_row):
    """Store authenticated user metadata inside the Flask session."""
    session.clear()
    session["user_id"] = user_row["id"]
    session["user_name"] = user_row["full_name"]
    session["user_email"] = user_row["email"]
    session["user_role"] = user_row["role"]


def logout_user_session():
    """Clear the active user session."""
    session.clear()


def login_required(view_func):
    """Require an authenticated session for protected routes."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    """Require an authenticated administrator role for admin routes."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            flash("Please log in with an administrator account.", "warning")
            return redirect(url_for("login", next=request.path))
        if session.get("user_role") != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Administrator access required."}), 403
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped
