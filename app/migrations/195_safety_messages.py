"""195: contact messages about safety carry a flag, so only the roles in cms_store.SAFETY_READERS can open them.

The contact form sets the flag when a message is saved. Messages saved before this are flagged here by the word
"safety" in the topic or subject. Runs once per database (`once`).
"""
from __future__ import annotations

from . import once


def run(db) -> None:
    db.add_column('contact_messages', 'safety', 'INTEGER NOT NULL DEFAULT 0')
    if once(db, 'safety-messages-v1'):
        db.run("UPDATE contact_messages SET safety = 1 WHERE topic LIKE '%safety%' OR subject LIKE '%safety%'")
