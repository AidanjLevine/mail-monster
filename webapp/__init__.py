import secrets

from flask import Flask
from flask_wtf import CSRFProtect


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = secrets.token_hex(32)

    CSRFProtect(app)

    from . import routes

    routes.register_routes(app)

    return app
