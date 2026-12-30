"""Logging: console plus a rotating file in DATA_DIR/logs/wrrf.log, and one line per request."""
from __future__ import annotations

import logging
import sys
import time
from logging.handlers import RotatingFileHandler

from flask import g, request

FORMAT = '%(asctime)s %(levelname)s %(name)s: %(message)s'


def _safe(value: str, limit: int = 300) -> str:
    """Printable, single-line text for log lines (no forged lines from user input)."""
    value = (value or '')[:limit]
    return ''.join(ch if ch.isprintable() and ch not in '\r\n' else '?' for ch in value)


def init_app(app, settings) -> None:
    root = logging.getLogger('wrrf')
    root.setLevel(logging.INFO)
    if not getattr(root, '_wrrf_configured', False):
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(logging.Formatter(FORMAT))
        root.addHandler(console)
        root.propagate = False
        root._wrrf_configured = True
    log_file = settings.log_dir / 'wrrf.log'
    if not any(isinstance(h, RotatingFileHandler) and getattr(h, 'baseFilename', '') == str(log_file.resolve())
               for h in root.handlers):
        # Only one file handler per process (tests create many apps): replace the previous one.
        for h in [h for h in root.handlers if isinstance(h, RotatingFileHandler)]:
            root.removeHandler(h)
            h.close()
        try:
            fh = RotatingFileHandler(log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding='utf-8', delay=True)
            fh.setFormatter(logging.Formatter(FORMAT))
            root.addHandler(fh)
        except OSError:
            root.warning('could not open log file %s', log_file)
    app.logger.handlers.clear()
    app.logger.propagate = False
    for h in root.handlers:
        app.logger.addHandler(h)
    app.logger.setLevel(logging.INFO)
    access = logging.getLogger('wrrf.access')

    @app.before_request
    def _start_timer():
        g._t0 = time.perf_counter()

    @app.after_request
    def _log_request(response):
        if request.path.startswith('/assets/') and response.status_code < 400:
            return response  # static hits would drown out everything else
        try:
            from .security import client_ip
            ms = (time.perf_counter() - g.get('_t0', time.perf_counter())) * 1000
            # Path only: the query string holds search terms, and the Privacy page says we log the pages requested.
            access.info('%s %s %s %s %.0fms', client_ip(), request.method, _safe(request.path),
                        response.status_code, ms)
        except Exception:
            pass
        return response
