from __future__ import annotations

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import role_required
from .db import get_db


shop_bp = Blueprint("shop", __name__)


@shop_bp.get("/user/portal")
@role_required("user")
def user_portal():
    category = (request.args.get("category") or "").strip()
    return render_template("user_portal.html", category=category)


@shop_bp.get("/user/vendors")
@role_required("user")
def user_vendors():
    category = (request.args.get("category") or "").strip()
    db = get_db()
    if category:
        vendors = db.execute(
            "SELECT * FROM vendor_profiles WHERE category = ? ORDER BY id",
            (category,),
        ).fetchall()
    else:
        vendors = db.execute("SELECT * FROM vendor_profiles ORDER BY id").fetchall()
    return render_template("user_vendors.html", vendors=vendors, category=category)


@shop_bp.get("/user/vendor/<int:vendor_id>/products")
@role_required("user")
def user_products(vendor_id: int):
    db = get_db()
    vendor = db.execute("SELECT * FROM vendor_profiles WHERE id = ?", (vendor_id,)).fetchone()
    if not vendor:
        flash("Vendor not found.", "danger")
        return redirect(url_for("shop.user_vendors"))
    products = db.execute(
        "SELECT * FROM products WHERE vendor_id = ? AND is_active = 1 ORDER BY id",
        (vendor_id,),
    ).fetchall()
    return render_template("user_products.html", vendor=vendor, products=products)


@shop_bp.post("/user/cart/add")
@role_required("user")
def cart_add():
    product_id = int(request.form.get("product_id") or 0)
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("shop.user_vendors"))

    existing = db.execute(
        "SELECT id, quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
        (current_user.id, product_id),
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (existing["quantity"] + 1, existing["id"]),
        )
    else:
        db.execute(
            "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, 1)",
            (current_user.id, product_id),
        )
    db.commit()
    flash("Added to cart.", "success")
    return redirect(url_for("shop.cart_view"))


@shop_bp.get("/user/cart")
@role_required("user")
def cart_view():
    db = get_db()
    rows = db.execute(
        """
        SELECT c.id AS cart_id, c.quantity, p.id AS product_id, p.name, p.price, p.image_url,
               v.id AS vendor_id, v.name AS vendor_name
        FROM cart_items c
        JOIN products p ON p.id = c.product_id
        JOIN vendor_profiles v ON v.id = p.vendor_id
        WHERE c.user_id = ?
        ORDER BY c.id
        """,
        (current_user.id,),
    ).fetchall()
    total = sum(int(r["price"]) * int(r["quantity"]) for r in rows)
    vendor_id = rows[0]["vendor_id"] if rows else None
    return render_template("cart.html", items=rows, total=total, vendor_id=vendor_id)


@shop_bp.post("/user/cart/update")
@role_required("user")
def cart_update():
    cart_id = int(request.form.get("cart_id") or 0)
    quantity = int(request.form.get("quantity") or 1)
    if quantity < 1:
        quantity = 1
    db = get_db()
    db.execute(
        "UPDATE cart_items SET quantity = ? WHERE id = ? AND user_id = ?",
        (quantity, cart_id, current_user.id),
    )
    db.commit()
    return redirect(url_for("shop.cart_view"))


@shop_bp.post("/user/cart/remove")
@role_required("user")
def cart_remove():
    cart_id = int(request.form.get("cart_id") or 0)
    db = get_db()
    db.execute("DELETE FROM cart_items WHERE id = ? AND user_id = ?", (cart_id, current_user.id))
    db.commit()
    return redirect(url_for("shop.cart_view"))


@shop_bp.post("/user/cart/clear")
@role_required("user")
def cart_clear():
    db = get_db()
    db.execute("DELETE FROM cart_items WHERE user_id = ?", (current_user.id,))
    db.commit()
    flash("Cart cleared.", "success")
    return redirect(url_for("shop.cart_view"))


@shop_bp.get("/user/checkout")
@role_required("user")
def checkout():
    db = get_db()
    profile = db.execute("SELECT * FROM user_profiles WHERE user_id = ?", (current_user.id,)).fetchone()
    # Ensure cart has items
    count = db.execute("SELECT COUNT(*) AS c FROM cart_items WHERE user_id = ?", (current_user.id,)).fetchone()
    if not count or count["c"] == 0:
        flash("Cart is empty.", "danger")
        return redirect(url_for("shop.cart_view"))
    return render_template("checkout.html", profile=profile, payment_method="cash")


@shop_bp.post("/user/checkout")
@role_required("user")
def checkout_post():
    customer_name = (request.form.get("customer_name") or "").strip()
    customer_email = (request.form.get("customer_email") or "").strip()
    customer_number = (request.form.get("customer_number") or "").strip()
    address = (request.form.get("address") or "").strip()
    state = (request.form.get("state") or "").strip()
    city = (request.form.get("city") or "").strip()
    pincode = (request.form.get("pincode") or "").strip()
    payment_method = (request.form.get("payment_method") or "cash").strip()

    errors: list[str] = []
    if not customer_name:
        errors.append("Name is required.")
    if not customer_email or "@" not in customer_email:
        errors.append("Valid email is required.")
    if not customer_number:
        errors.append("Number is required.")
    if not address:
        errors.append("Address is required.")
    if not state:
        errors.append("State is required.")
    if not city:
        errors.append("City is required.")
    if not pincode:
        errors.append("Pin code is required.")
    if payment_method not in ("cash", "upi"):
        errors.append("Payment method is invalid.")

    db = get_db()
    profile = db.execute("SELECT * FROM user_profiles WHERE user_id = ?", (current_user.id,)).fetchone()

    if errors:
        for e in errors:
            flash(e, "danger")
        return render_template("checkout.html", profile=profile, payment_method=payment_method, form=request.form), 400

    items = db.execute(
        """
        SELECT c.quantity, p.id AS product_id, p.name, p.price, v.id AS vendor_id
        FROM cart_items c
        JOIN products p ON p.id = c.product_id
        JOIN vendor_profiles v ON v.id = p.vendor_id
        WHERE c.user_id = ?
        ORDER BY c.id
        """,
        (current_user.id,),
    ).fetchall()
    if not items:
        flash("Cart is empty.", "danger")
        return redirect(url_for("shop.cart_view"))

    vendor_id = items[0]["vendor_id"]
    # Require cart to be single-vendor for simplicity (matches mock flow)
    if any(i["vendor_id"] != vendor_id for i in items):
        flash("Please checkout items from one vendor at a time.", "danger")
        return redirect(url_for("shop.cart_view"))

    total = sum(int(i["price"]) * int(i["quantity"]) for i in items)
    created_at = datetime.utcnow().isoformat(timespec="seconds")

    cur = db.execute(
        """
        INSERT INTO orders
          (user_id, vendor_id, total_amount, status, customer_name, customer_email, customer_number,
           address, state, city, pincode, payment_method, created_at)
        VALUES (?, ?, ?, 'received', ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            current_user.id,
            vendor_id,
            total,
            customer_name,
            customer_email,
            customer_number,
            address,
            state,
            city,
            pincode,
            payment_method,
            created_at,
        ),
    )
    order_id = cur.lastrowid

    for i in items:
        unit_price = int(i["price"])
        qty = int(i["quantity"])
        db.execute(
            """
            INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity, line_total)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (order_id, i["product_id"], i["name"], unit_price, qty, unit_price * qty),
        )

    db.execute("DELETE FROM cart_items WHERE user_id = ?", (current_user.id,))
    db.commit()
    return redirect(url_for("shop.success", order_id=order_id))


@shop_bp.get("/user/success/<int:order_id>")
@role_required("user")
def success(order_id: int):
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?",
        (order_id, current_user.id),
    ).fetchone()
    if not order:
        flash("Order not found.", "danger")
        return redirect(url_for("shop.user_portal"))
    return render_template("success.html", order=order)


@shop_bp.get("/user/order-status")
@role_required("user")
def user_order_status():
    db = get_db()
    orders = db.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
        (current_user.id,),
    ).fetchall()
    return render_template("user_order_status.html", orders=orders)


@shop_bp.get("/user/request-item")
@role_required("user")
def user_request_item():
    db = get_db()
    vendors = db.execute("SELECT id, name, category FROM vendor_profiles ORDER BY id").fetchall()
    return render_template("user_request_item.html", vendors=vendors)


@shop_bp.post("/user/request-item")
@role_required("user")
def user_request_item_post():
    vendor_id = int(request.form.get("vendor_id") or 0)
    item_name = (request.form.get("item_name") or "").strip()
    details = (request.form.get("details") or "").strip()
    if vendor_id <= 0 or not item_name:
        flash("Vendor and Item Name are required.", "danger")
        return redirect(url_for("shop.user_request_item")), 400

    db = get_db()
    vendor = db.execute("SELECT id FROM vendor_profiles WHERE id = ?", (vendor_id,)).fetchone()
    if not vendor:
        flash("Vendor not found.", "danger")
        return redirect(url_for("shop.user_request_item")), 404

    db.execute(
        """
        INSERT INTO item_requests (user_id, vendor_id, item_name, details, created_at, status)
        VALUES (?, ?, ?, ?, ?, 'open')
        """,
        (current_user.id, vendor_id, item_name, details, datetime.utcnow().isoformat(timespec="seconds")),
    )
    db.commit()
    flash("Item request sent.", "success")
    return redirect(url_for("shop.user_portal"))


# ---------------- Vendor side ----------------


@shop_bp.get("/vendor/home")
@role_required("vendor")
def vendor_home():
    return render_template("vendor_home.html")


def _current_vendor_profile_id(db):
    row = db.execute("SELECT id FROM vendor_profiles WHERE user_id = ?", (current_user.id,)).fetchone()
    return row["id"] if row else None


@shop_bp.get("/vendor/items")
@role_required("vendor")
def vendor_items():
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    products = db.execute(
        "SELECT * FROM products WHERE vendor_id = ? ORDER BY id DESC",
        (vendor_profile_id,),
    ).fetchall()
    return render_template("vendor_items.html", products=products)


@shop_bp.post("/vendor/items/add")
@role_required("vendor")
def vendor_item_add():
    name = (request.form.get("name") or "").strip()
    price = (request.form.get("price") or "").strip()
    image_url = (request.form.get("image_url") or "").strip()
    if not name or not price.isdigit():
        flash("Product Name and valid Product Price are required.", "danger")
        return redirect(url_for("shop.vendor_items")), 400

    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    db.execute(
        "INSERT INTO products (vendor_id, name, price, image_url, is_active) VALUES (?, ?, ?, ?, 1)",
        (vendor_profile_id, name, int(price), image_url),
    )
    db.commit()
    flash("Product added.", "success")
    return redirect(url_for("shop.vendor_items"))


@shop_bp.post("/vendor/items/delete")
@role_required("vendor")
def vendor_item_delete():
    product_id = int(request.form.get("product_id") or 0)
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    db.execute("DELETE FROM products WHERE id = ? AND vendor_id = ?", (product_id, vendor_profile_id))
    db.commit()
    flash("Product deleted.", "success")
    return redirect(url_for("shop.vendor_items"))


@shop_bp.post("/vendor/items/toggle")
@role_required("vendor")
def vendor_item_toggle():
    product_id = int(request.form.get("product_id") or 0)
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    row = db.execute("SELECT is_active FROM products WHERE id = ? AND vendor_id = ?", (product_id, vendor_profile_id)).fetchone()
    if not row:
        flash("Product not found.", "danger")
        return redirect(url_for("shop.vendor_items")), 404
    new_val = 0 if int(row["is_active"]) == 1 else 1
    db.execute("UPDATE products SET is_active = ? WHERE id = ? AND vendor_id = ?", (new_val, product_id, vendor_profile_id))
    db.commit()
    flash("Product updated.", "success")
    return redirect(url_for("shop.vendor_items"))


@shop_bp.get("/vendor/requests")
@role_required("vendor")
def vendor_requests():
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    reqs = db.execute(
        """
        SELECT r.*, u.username
        FROM item_requests r
        JOIN users u ON u.id = r.user_id
        WHERE r.vendor_id = ?
        ORDER BY r.id DESC
        """,
        (vendor_profile_id,),
    ).fetchall()
    return render_template("vendor_requests.html", requests=reqs)


@shop_bp.post("/vendor/requests/close")
@role_required("vendor")
def vendor_requests_close():
    req_id = int(request.form.get("req_id") or 0)
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    db.execute(
        "UPDATE item_requests SET status = 'closed' WHERE id = ? AND vendor_id = ?",
        (req_id, vendor_profile_id),
    )
    db.commit()
    return redirect(url_for("shop.vendor_requests"))


@shop_bp.get("/vendor/product-status")
@role_required("vendor")
def vendor_product_status():
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    orders = db.execute(
        "SELECT * FROM orders WHERE vendor_id = ? ORDER BY id DESC",
        (vendor_profile_id,),
    ).fetchall()
    return render_template("vendor_product_status.html", orders=orders)


@shop_bp.get("/vendor/order/<int:order_id>/update")
@role_required("vendor")
def vendor_order_update(order_id: int):
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND vendor_id = ?",
        (order_id, vendor_profile_id),
    ).fetchone()
    if not order:
        flash("Order not found.", "danger")
        return redirect(url_for("shop.vendor_product_status")), 404
    return render_template("vendor_order_update.html", order=order)


@shop_bp.post("/vendor/order/<int:order_id>/update")
@role_required("vendor")
def vendor_order_update_post(order_id: int):
    status = (request.form.get("status") or "").strip()
    if status not in ("received", "ready", "out_for_delivery"):
        flash("Invalid status selection.", "danger")
        return redirect(url_for("shop.vendor_order_update", order_id=order_id)), 400

    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    db.execute(
        "UPDATE orders SET status = ? WHERE id = ? AND vendor_id = ?",
        (status, order_id, vendor_profile_id),
    )
    db.commit()
    flash("Order status updated.", "success")
    return redirect(url_for("shop.vendor_product_status"))


@shop_bp.post("/vendor/order/<int:order_id>/cancel")
@role_required("vendor")
def vendor_order_cancel(order_id: int):
    db = get_db()
    vendor_profile_id = _current_vendor_profile_id(db)
    db.execute(
        "UPDATE orders SET status = 'cancelled' WHERE id = ? AND vendor_id = ?",
        (order_id, vendor_profile_id),
    )
    db.commit()
    flash("Order cancelled.", "success")
    return redirect(url_for("shop.vendor_product_status"))

