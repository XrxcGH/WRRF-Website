"""Media release confirmation stored with every gallery photo (owner item #7).

WRRF's Media Consent and Opt-Out Procedure (SOP-007): no consent on file means no photo. Staff must confirm, on every
upload or replacement, that each identifiable student has a signed release and no opt-out marker. The confirmation
is kept with the photo and written to the audit log:

    release_confirmed_at  ISO time of the confirmation (NULL for photos added before this existed)
    release_confirmed_by  users.id of the staff member who confirmed

Idempotent; never changes existing rows (an older photo simply shows "release not recorded" to staff).
"""
from __future__ import annotations


def run(db) -> None:
    if not db.table_exists('gallery_photos'):
        return
    db.add_column('gallery_photos', 'release_confirmed_at', 'TEXT')
    db.add_column('gallery_photos', 'release_confirmed_by', 'INTEGER')
