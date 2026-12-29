"""WSGI entry point for any WSGI host, for example `waitress-serve --port=8000 wsgi:app`.

Run one process (threads are fine): rate limits and sign-in lockout counters live in memory, so several worker
processes (`gunicorn -w 4`) would multiply every limit by the number of workers."""
from app import create_app, search

app = create_app()
search.warm(app)     # the first search after a restart finds its index ready
