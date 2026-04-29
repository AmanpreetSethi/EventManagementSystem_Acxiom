import os

from flask import Flask

from . import db
from .auth import auth_bp, login_manager
from .admin import admin_bp
from .memberships import memberships_bp
from .shop import shop_bp


def create_app():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    app = Flask(
        __name__,
        template_folder=os.path.join(base_dir, "templates"),
        static_folder=os.path.join(base_dir, "static"),
    )
    app.config.update(
        SECRET_KEY="dev-secret-key-change-me",
        DATABASE_PATH="ems.sqlite3",
        WTF_CSRF_ENABLED=True,
    )

    db.init_app(app)
    login_manager.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(memberships_bp)
    app.register_blueprint(shop_bp)

    @app.get("/")
    def index():
        # Redirect logic lives in auth blueprint
        from flask import redirect, url_for

        return redirect(url_for("auth.login"))

    return app

