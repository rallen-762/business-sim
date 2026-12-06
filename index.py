"""Vercel's entry point.

Vercel looks for a top-level `app` object in a file like this one. The game
builds its Flask app with a factory (app/__init__.py::create_app), so this
file just calls it once. Locally and on Render this file is unused: they run
`gunicorn "app:create_app()"` (see Procfile) or `flask run`.

Static files (pictures, styles, scripts) are NOT served by Flask on Vercel:
they come from the copy in public/static, served by Vercel's file network.
Keep that copy current with `python tools/sync_static.py` (a test fails if it
has drifted).
"""
from app import create_app

app = create_app()
