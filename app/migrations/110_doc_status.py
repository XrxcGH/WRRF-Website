"""Adoption status on every document in the library (owner item #6).

Almost every WRRF policy is a draft for Board adoption, so a file in the library must never read as adopted unless
staff say so. Two columns on `documents`:

    status      draft | adopted | filed | reference | superseded   (column default 'draft': the safe reading)
    adopted_on  YYYY-MM-DD, set with 'adopted' (the date the Board adopted it); kept when a file is later superseded

When the column is first added, every existing row is a draft (SQLite fills the default). Rows staff have already
given a status are never touched again: the backfill below runs once and only fills rows with no status at all.
'filed' and 'reference' were added later (the library's default for a new upload is 'reference', set by the store, not
by the column). No migration rewrites a row: the audit log and the column cannot show whether a draft was chosen or
defaulted, so staff data is left exactly as it is. Idempotent; runs at every boot and from `python -m app seed`.
"""
from __future__ import annotations

from . import once

STATUSES = ('draft', 'adopted', 'filed', 'reference', 'superseded')


def run(db) -> None:
    if not db.table_exists('documents'):
        return
    db.add_column('documents', 'status', "TEXT NOT NULL DEFAULT 'draft'")
    db.add_column('documents', 'adopted_on', 'TEXT')
    if once(db, 'documents-status-backfill'):
        db.run("UPDATE documents SET status = 'draft' WHERE status IS NULL OR TRIM(status) = '' "
               "OR status NOT IN ('draft', 'adopted', 'filed', 'reference', 'superseded')")
    db.run('CREATE INDEX IF NOT EXISTS idx_documents_status ON documents (status)')
