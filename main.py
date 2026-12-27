#!/usr/bin/env python3
"""Entrypoint: run the Muscle Memory app.

    uv run main.py
    uv run main.py --port 8001 --debug

Under Docker the app is served by gunicorn (`app:create_app()`), so this file is
for local development only.
"""

import argparse
import os

from app import create_app


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the Muscle Memory app.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument("--debug", action="store_true",
                        default=os.environ.get("FLASK_DEBUG", "0") == "1")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    app = create_app()
    print("Muscle Memory on http://%s:%d" % (args.host, args.port))
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
