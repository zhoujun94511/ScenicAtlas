from __future__ import annotations

import os

from flask import Flask, send_from_directory

from backend.api.routes import api
from backend.storage.scenic_repository import RESOURCES_ROOT


def create_app() -> Flask:
    flask_app = Flask(__name__)
    flask_app.json.ensure_ascii = False
    flask_app.register_blueprint(api, url_prefix="/api")

    @flask_app.get("/resources/<path:filename>")
    def resources(filename: str):
        return send_from_directory(RESOURCES_ROOT, filename)

    return flask_app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "1") not in {"0", "false", "False"}
    app.run(host=host, port=port, debug=debug, use_reloader=debug)
