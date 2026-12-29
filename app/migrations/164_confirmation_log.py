"""Log of the optional confirmation emails sent to people who write through the Contact or Volunteer form.

One row per decision (queued, sent, failed, or skipped with the reason). The per-address, per-IP and per-day caps
count these rows, and app/mailer.py removes rows older than 90 days as it writes new ones. Idempotent.
"""
from __future__ import annotations


def run(db) -> None:
    db.run('CREATE TABLE IF NOT EXISTS confirmation_log ('
           'id INTEGER PRIMARY KEY AUTOINCREMENT, '
           'created_at TEXT NOT NULL, '
           'form TEXT NOT NULL, '       # contact | volunteer
           "email TEXT NOT NULL DEFAULT '', "
           "ip TEXT NOT NULL DEFAULT '', "
           'status TEXT NOT NULL, '     # queued | sent | failed | skipped:<reason>
           "detail TEXT NOT NULL DEFAULT '')")
    db.run('CREATE INDEX IF NOT EXISTS idx_confirmation_log_email ON confirmation_log (email, created_at)')
    db.run('CREATE INDEX IF NOT EXISTS idx_confirmation_log_ip ON confirmation_log (ip, created_at)')
    db.run('CREATE INDEX IF NOT EXISTS idx_confirmation_log_created ON confirmation_log (created_at)')
