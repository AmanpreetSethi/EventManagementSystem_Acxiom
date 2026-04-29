import os
import sqlite3

from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE_PATH"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    schema_path = os.path.join(current_app.root_path, "..", "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        db.executescript(f.read())

    # Seed demo users if missing
    seed_user(db, username="admin", password="admin123", role="admin")
    seed_user(db, username="vendor", password="vendor123", role="vendor")
    seed_user(db, username="user", password="user123", role="user")

    seed_profiles_and_data(db)
    db.commit()


def seed_user(db, username: str, password: str, role: str):
    existing = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        return
    db.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, generate_password_hash(password), role),
    )

def seed_profiles_and_data(db):
    vendor_user = db.execute("SELECT id FROM users WHERE username = 'vendor'").fetchone()
    user_user = db.execute("SELECT id FROM users WHERE username = 'user'").fetchone()

    if vendor_user:
        existing_vendor = db.execute(
            "SELECT id FROM vendor_profiles WHERE user_id = ?",
            (vendor_user["id"],),
        ).fetchone()
        if not existing_vendor:
            db.execute(
                """
                INSERT INTO vendor_profiles (user_id, name, email, category, address, phone)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    vendor_user["id"],
                    "Vendor 1",
                    "vendor1@example.com",
                    "Florist",
                    "Main Road",
                    "9999999999",
                ),
            )

    if user_user:
        existing_user = db.execute(
            "SELECT id FROM user_profiles WHERE user_id = ?",
            (user_user["id"],),
        ).fetchone()
        if not existing_user:
            db.execute(
                "INSERT INTO user_profiles (user_id, name, email) VALUES (?, ?, ?)",
                (user_user["id"], "User 1", "user1@example.com"),
            )

    # Seed a couple more vendors for the vendor list screen
    # These do not require login accounts; they are browse-only vendor cards.
    existing_count = db.execute("SELECT COUNT(*) AS c FROM vendor_profiles").fetchone()
    if existing_count and existing_count["c"] < 4:
        for idx, (name, email, category) in enumerate(
            [
                ("Vendor 2", "vendor2@example.com", "Florist"),
                ("Vendor 3", "vendor3@example.com", "Florist"),
                ("Vendor 4", "vendor4@example.com", "Florist"),
            ],
            start=2,
        ):
            # Insert only if not already present by email
            exists = db.execute("SELECT id FROM vendor_profiles WHERE email = ?", (email,)).fetchone()
            if not exists:
                # Create a shadow user row for referential integrity
                shadow_username = f"vendor_shadow_{idx}"
                seed_user(db, username=shadow_username, password="shadow", role="vendor")
                shadow_user = db.execute("SELECT id FROM users WHERE username = ?", (shadow_username,)).fetchone()
                if shadow_user:
                    db.execute(
                        """
                        INSERT INTO vendor_profiles (user_id, name, email, category, address, phone)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (shadow_user["id"], name, email, category, "Market", "8888888888"),
                    )

    # Seed products for each vendor (if none exist)
    prod_count = db.execute("SELECT COUNT(*) AS c FROM products").fetchone()
    if prod_count and prod_count["c"] == 0:
        vendors = db.execute("SELECT id, name FROM vendor_profiles ORDER BY id LIMIT 4").fetchall()
        for v in vendors:
            for pidx in range(1, 5):
                db.execute(
                    "INSERT INTO products (vendor_id, name, price, image_url, is_active) VALUES (?, ?, ?, ?, 1)",
                    (v["id"], f"Product {pidx}", 100 * pidx, "",),
                )


def init_app(app):
    app.teardown_appcontext(close_db)

    @app.before_request
    def _ensure_db_ready():
        # Ensure schema exists (idempotent) even after updates.
        if not app.extensions.get("ems_db_ready"):
            with app.app_context():
                init_db()
            app.extensions["ems_db_ready"] = True

