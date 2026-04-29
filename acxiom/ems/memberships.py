from __future__ import annotations

from datetime import date
from typing import Literal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from .auth import role_required
from .db import get_db


memberships_bp = Blueprint("memberships", __name__)

Duration = Literal["6m", "1y", "2y"]


def add_months(d: date, months: int) -> date:
    # Minimal month arithmetic (no external deps)
    year = d.year + (d.month - 1 + months) // 12
    month = (d.month - 1 + months) % 12 + 1
    # clamp day to end-of-month
    month_lengths = [31, 29 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    day = min(d.day, month_lengths[month - 1])
    return date(year, month, day)


def duration_to_end(start: date, duration: Duration) -> date:
    if duration == "6m":
        return add_months(start, 6)
    if duration == "1y":
        return add_months(start, 12)
    return add_months(start, 24)


@memberships_bp.get("/maintenance")
@role_required("admin")
def maintenance_menu():
    return render_template("maintenance_menu.html")


@memberships_bp.get("/maintenance/membership/add")
@role_required("admin")
def membership_add():
    return render_template("membership_add.html", duration="6m")


@memberships_bp.post("/maintenance/membership/add")
@role_required("admin")
def membership_add_post():
    membership_no = (request.form.get("membership_no") or "").strip()
    vendor_name = (request.form.get("vendor_name") or "").strip()
    vendor_email = (request.form.get("vendor_email") or "").strip()
    category = (request.form.get("category") or "").strip()
    duration = (request.form.get("duration") or "6m").strip()

    errors: list[str] = []
    if not membership_no:
        errors.append("Membership Number is required.")
    if not vendor_name:
        errors.append("Vendor Name is required.")
    if not vendor_email or "@" not in vendor_email:
        errors.append("Valid Vendor Email is required.")
    if not category:
        errors.append("Category is required.")
    if duration not in ("6m", "1y", "2y"):
        errors.append("Duration selection is invalid.")

    if errors:
        for e in errors:
            flash(e, "danger")
        return render_template(
            "membership_add.html",
            duration=duration if duration in ("6m", "1y", "2y") else "6m",
            form=request.form,
        ), 400

    start = date.today()
    end = duration_to_end(start, duration)  # type: ignore[arg-type]

    db = get_db()
    try:
        db.execute(
            """
            INSERT INTO memberships
              (membership_no, vendor_name, vendor_email, category, start_date, end_date, status)
            VALUES (?, ?, ?, ?, ?, ?, 'active')
            """,
            (membership_no, vendor_name, vendor_email, category, start.isoformat(), end.isoformat()),
        )
        db.commit()
    except Exception:
        flash("Membership Number already exists.", "danger")
        return render_template("membership_add.html", duration=duration, form=request.form), 409

    flash("Membership added successfully.", "success")
    return redirect(url_for("memberships.maintenance_menu"))


@memberships_bp.get("/maintenance/membership/update")
@role_required("admin")
def membership_update():
    return render_template("membership_update_search.html")


@memberships_bp.post("/maintenance/membership/update/search")
@role_required("admin")
def membership_update_search():
    membership_no = (request.form.get("membership_no") or "").strip()
    if not membership_no:
        flash("Membership Number is required.", "danger")
        return render_template("membership_update_search.html"), 400

    db = get_db()
    row = db.execute(
        "SELECT * FROM memberships WHERE membership_no = ?",
        (membership_no,),
    ).fetchone()
    if not row:
        flash("Membership not found.", "danger")
        return render_template("membership_update_search.html", membership_no=membership_no), 404

    return render_template("membership_update_form.html", m=row, extension="6m")


@memberships_bp.post("/maintenance/membership/update/save")
@role_required("admin")
def membership_update_save():
    membership_no = (request.form.get("membership_no") or "").strip()
    action = (request.form.get("action") or "").strip()  # extend|cancel
    extension = (request.form.get("extension") or "6m").strip()

    if not membership_no:
        flash("Membership Number is required.", "danger")
        return redirect(url_for("memberships.membership_update")), 400

    db = get_db()
    row = db.execute(
        "SELECT * FROM memberships WHERE membership_no = ?",
        (membership_no,),
    ).fetchone()
    if not row:
        flash("Membership not found.", "danger")
        return redirect(url_for("memberships.membership_update")), 404

    if action == "cancel":
        db.execute(
            "UPDATE memberships SET status = 'cancelled' WHERE membership_no = ?",
            (membership_no,),
        )
        db.commit()
        flash("Membership cancelled.", "success")
        return redirect(url_for("memberships.maintenance_menu"))

    if action != "extend":
        flash("Please choose Extend or Cancel.", "danger")
        return render_template("membership_update_form.html", m=row, extension="6m"), 400

    if extension not in ("6m", "1y", "2y"):
        flash("Extension selection is invalid.", "danger")
        return render_template("membership_update_form.html", m=row, extension="6m"), 400

    current_end = date.fromisoformat(row["end_date"])
    new_end = duration_to_end(current_end, extension)  # type: ignore[arg-type]

    db.execute(
        "UPDATE memberships SET end_date = ?, status = 'active' WHERE membership_no = ?",
        (new_end.isoformat(), membership_no),
    )
    db.commit()
    flash("Membership extended successfully.", "success")
    return redirect(url_for("memberships.maintenance_menu"))


@memberships_bp.get("/chart")
@login_required
def chart_placeholder():
    # Optional per your instruction; included to mirror navigation requirement.
    return render_template("chart.html")

