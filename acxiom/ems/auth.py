from dataclasses import dataclass

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash
from werkzeug.security import generate_password_hash

from .db import get_db


auth_bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"


@dataclass
class AppUser(UserMixin):
    id: int
    username: str
    role: str


@login_manager.user_loader
def load_user(user_id: str):
    db = get_db()
    row = db.execute("SELECT id, username, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    return AppUser(id=row["id"], username=row["username"], role=row["role"])


def role_required(*roles: str):
    def decorator(view):
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                flash("You do not have access to that page.", "danger")
                return redirect(url_for("auth.dashboard"))
            return view(*args, **kwargs)

        wrapped.__name__ = getattr(view, "__name__", "wrapped")
        return wrapped

    return decorator


@auth_bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("login.html")

@auth_bp.get("/signup/user")
def user_signup():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("user_signup.html")


@auth_bp.post("/signup/user")
def user_signup_post():
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    username = (request.form.get("username") or "").strip()
    password = (request.form.get("password") or "").strip()

    if not name or not username or not password or not email or "@" not in email:
        flash("All fields are mandatory (use a valid email).", "danger")
        return render_template("user_signup.html", form=request.form), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'user')",
            (username, generate_password_hash(password)),
        )
        user_id = cur.lastrowid
        db.execute("INSERT INTO user_profiles (user_id, name, email) VALUES (?, ?, ?)", (user_id, name, email))
        db.commit()
    except Exception:
        flash("Username already exists.", "danger")
        return render_template("user_signup.html", form=request.form), 409

    flash("User signup successful. Please login.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.get("/signup/vendor")
def vendor_signup():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("vendor_signup.html", category="Catering")


@auth_bp.post("/signup/vendor")
def vendor_signup_post():
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    username = (request.form.get("username") or "").strip()
    password = (request.form.get("password") or "").strip()
    category = (request.form.get("category") or "").strip()

    if not name or not username or not password or not email or "@" not in email or not category:
        flash("All fields are mandatory (use a valid email).", "danger")
        return render_template("vendor_signup.html", form=request.form, category=category), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'vendor')",
            (username, generate_password_hash(password)),
        )
        user_id = cur.lastrowid
        db.execute(
            "INSERT INTO vendor_profiles (user_id, name, email, category, address, phone) VALUES (?, ?, ?, ?, '', '')",
            (user_id, name, email, category),
        )
        db.commit()
    except Exception:
        flash("Username already exists.", "danger")
        return render_template("vendor_signup.html", form=request.form, category=category), 409

    flash("Vendor signup successful. Please login.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.post("/login")
def login_post():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    if not username or not password:
        flash("Username and password are required.", "danger")
        return render_template("login.html", username=username), 400

    db = get_db()
    row = db.execute(
        "SELECT id, username, password_hash, role FROM users WHERE username = ?",
        (username,),
    ).fetchone()

    if not row or not check_password_hash(row["password_hash"], password):
        flash("Invalid credentials.", "danger")
        return render_template("login.html", username=username), 401

    login_user(AppUser(id=row["id"], username=row["username"], role=row["role"]))
    return redirect(url_for("auth.dashboard"))


@auth_bp.get("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.get("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin.admin_home"))
    if current_user.role == "vendor":
        return redirect(url_for("shop.vendor_home"))
    return redirect(url_for("shop.user_portal"))

