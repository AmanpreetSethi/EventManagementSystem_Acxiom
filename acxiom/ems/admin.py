from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from werkzeug.security import generate_password_hash

from .auth import role_required
from .db import get_db


admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/admin/home")
@role_required("admin")
def admin_home():
    return render_template("admin_home.html")


@admin_bp.get("/admin/maintain-user")
@role_required("admin")
def maintain_user():
    return render_template("admin_maintain_user.html")


@admin_bp.get("/admin/maintain-vendor")
@role_required("admin")
def maintain_vendor():
    return render_template("admin_maintain_vendor.html")


@admin_bp.get("/admin/users/add")
@role_required("admin")
def admin_user_add():
    return render_template("admin_user_add.html", role="user")


@admin_bp.post("/admin/users/add")
@role_required("admin")
def admin_user_add_post():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    role = (request.form.get("role") or "user").strip()
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    category = (request.form.get("category") or "").strip()

    if role not in ("admin", "vendor", "user"):
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.admin_user_add")), 400

    if not username or not password or not name or not email or "@" not in email:
        flash("All fields are mandatory (use a valid email).", "danger")
        return render_template("admin_user_add.html", role=role, form=request.form), 400

    if role == "vendor" and not category:
        flash("Category is mandatory for vendor.", "danger")
        return render_template("admin_user_add.html", role=role, form=request.form), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), role),
        )
        user_id = cur.lastrowid
        if role == "vendor":
            db.execute(
                """
                INSERT INTO vendor_profiles (user_id, name, email, category, address, phone)
                VALUES (?, ?, ?, ?, '', '')
                """,
                (user_id, name, email, category),
            )
        elif role == "user":
            db.execute(
                "INSERT INTO user_profiles (user_id, name, email) VALUES (?, ?, ?)",
                (user_id, name, email),
            )
        db.commit()
    except Exception:
        flash("Username already exists.", "danger")
        return render_template("admin_user_add.html", role=role, form=request.form), 409

    flash("User created.", "success")
    return redirect(url_for("admin.admin_home"))


@admin_bp.get("/admin/users/update")
@role_required("admin")
def admin_user_update_search():
    return render_template("admin_user_update_search.html")


@admin_bp.post("/admin/users/update/search")
@role_required("admin")
def admin_user_update_search_post():
    username = (request.form.get("username") or "").strip()
    if not username:
        flash("Username is required.", "danger")
        return render_template("admin_user_update_search.html"), 400

    db = get_db()
    u = db.execute("SELECT id, username, role FROM users WHERE username = ?", (username,)).fetchone()
    if not u:
        flash("User not found.", "danger")
        return render_template("admin_user_update_search.html", username=username), 404

    profile = None
    if u["role"] == "vendor":
        profile = db.execute("SELECT * FROM vendor_profiles WHERE user_id = ?", (u["id"],)).fetchone()
    elif u["role"] == "user":
        profile = db.execute("SELECT * FROM user_profiles WHERE user_id = ?", (u["id"],)).fetchone()

    return render_template("admin_user_update_form.html", u=u, profile=profile)


@admin_bp.post("/admin/users/update/save")
@role_required("admin")
def admin_user_update_save():
    user_id = int(request.form.get("user_id") or 0)
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip()
    category = (request.form.get("category") or "").strip()
    password = (request.form.get("password") or "").strip()

    db = get_db()
    u = db.execute("SELECT id, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if not u:
        flash("User not found.", "danger")
        return redirect(url_for("admin.admin_user_update_search")), 404

    if not name or not email or "@" not in email:
        flash("Name and valid email are required.", "danger")
        return redirect(url_for("admin.admin_user_update_search")), 400

    if u["role"] == "vendor":
        if not category:
            flash("Category is required for vendor.", "danger")
            return redirect(url_for("admin.admin_user_update_search")), 400
        db.execute(
            "UPDATE vendor_profiles SET name = ?, email = ?, category = ? WHERE user_id = ?",
            (name, email, category, user_id),
        )
    elif u["role"] == "user":
        db.execute(
            "UPDATE user_profiles SET name = ?, email = ? WHERE user_id = ?",
            (name, email, user_id),
        )

    if password:
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(password), user_id))

    db.commit()
    flash("User updated.", "success")
    return redirect(url_for("admin.admin_home"))

