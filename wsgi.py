"""WSGI entrypoint.

Exposes the Flask application defined in flask_app.py so that the
platform (and gunicorn) can find the `app` object.
"""
from flask import Flask
from flask_app import app as _flask_app

# The platform detects the entrypoint by looking for a literal
# `app = Flask(...)` assignment in this file, so the app object is created
# here and wired to the routes, config and session settings defined in
# flask_app.py.
app = Flask(__name__)
app.config.update(_flask_app.config)
app.secret_key = _flask_app.secret_key
app.template_folder = _flask_app.template_folder
app.static_folder = _flask_app.static_folder
app.url_map = _flask_app.url_map
app.view_functions.update(_flask_app.view_functions)

__all__ = ["app"]
