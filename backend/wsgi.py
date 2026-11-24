"""WSGI entry point.

Production servers should import ``app`` or ``application`` (for example,
``gunicorn wsgi:app``). The built-in Flask server is available only when
``PF_DEV_SERVER=1`` is set explicitly and never binds to a public interface.
"""

from __future__ import annotations

import os

from app import create_app

app = create_app()
application = app

if __name__ == "__main__":
    if os.environ.get("PF_DEV_SERVER") != "1":
        raise SystemExit(
            "Refusing to start the Flask development server. "
            "Use a production WSGI server (for example gunicorn wsgi:app) or "
            "set PF_DEV_SERVER=1 for an explicit local-only debug run."
        )
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PF_DEV_PORT", "5000")),
        debug=False,
    )
