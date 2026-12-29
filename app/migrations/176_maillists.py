"""Mailing lists: carry the old join-band settings into the new `maillists` list block (once).

Before the mailing-list component, the Home join band took its button text from `home_join_button_label` and its
link from the first "group" row of `layout_footer_community`. Both are now the first row of `maillists`
(app/content/lists.py). For a database where staff changed either one, this copies their choice into the new row,
so the home page keeps the same button and link after the update:

* an edited `home_join_button_label` becomes the row's button text;
* an edited `layout_footer_community` whose "group" row links somewhere else becomes the row's join link, and one
  with no "group" row any more empties the join link (the band had no join button, and still has none).

It runs once, only while `maillists` itself is untouched, and marks the row as edited by the same staff member, so
later default updates do not overwrite it. The old `home_join_button_label` row is left in the table (unused).
"""
from __future__ import annotations

import json

from . import once


def _row(db, key):
    return db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])


def run(db) -> None:
    if not db.table_exists('content_blocks'):
        return
    target = _row(db, 'maillists')
    if target is None:          # 000_base inserts it first; nothing to do on a database without it
        return
    if not once(db, 'maillists-from-join-band-v1'):
        return
    if target['updated_by'] is not None:
        return
    try:
        rows = json.loads(target['value'] or '[]')
    except ValueError:
        return
    if not rows or not isinstance(rows[0], dict):
        return
    first = dict(rows[0])
    editor = None
    label = _row(db, 'home_join_button_label')
    if label and label['updated_by'] is not None and (label['value'] or '').strip():
        first['button'] = ' '.join(label['value'].split())
        editor = label['updated_by']
    community = _row(db, 'layout_footer_community')
    if community and community['updated_by'] is not None:
        try:
            links = json.loads(community['value'] or '[]')
        except ValueError:
            links = None
        if isinstance(links, list):
            group = next((r for r in links if isinstance(r, dict) and r.get('icon') == 'group' and r.get('url')), None)
            url = (group or {}).get('url', '')
            if url != first.get('join_url'):
                first['join_url'] = url
                editor = editor or community['updated_by']
    if editor is None:
        return
    rows[0] = first
    db.run('UPDATE content_blocks SET value = ?, updated_by = ? WHERE key = ?',
           [json.dumps(rows), editor, 'maillists'])
    db.audit(None, 'migration_content_defaults', 'Mailing lists: kept the edited join button text and link')
