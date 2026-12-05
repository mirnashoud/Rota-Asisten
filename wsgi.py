"""WSGI entrypoint.

Exposes the Flask application defined in flask_app.py so that the
platform (and gunicorn) can find the `app` object.
"""
from flask_app import app

__all__ = ["app"]
