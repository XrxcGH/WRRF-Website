"""190: retire the link to the previous site's Google Group (owner, November 2026).

The site used to link "Join the community group", "Join the mailing list", and "WRRF community group" to
groups.google.com/g/wrrf-community: the group of the OLD website. WRRF's new Google Groups do not exist yet, so the
owner asked for every join button to stay hidden until staff add a real group in Mailing lists (Google Groups).

A row nobody edited already follows the new defaults (app/migrations/000_base.py: the shipped list row has no link,
and SUPERSEDED covers a row that was saved unchanged). This migration handles what is left: a content row that staff
DID edit, or an old row no module declares any more, and that still holds the old link. It takes the link out and
keeps every word:

* a list row (Mailing lists, Footer: community links, any other list) keeps its text and loses the link in the
  field that held it, so the mailing list row goes back to "hidden until a join link or a group address is set";
* the row "WRRF community group" in Footer: community links, exactly as it shipped, is removed (it was a second
  copy of the same link, not staff writing);
* a link block whose whole value is the old link becomes empty;
* text that wraps words in a link to the old group keeps the words and loses the link.

`updated_by` is never changed, so a staff-edited row stays staff-edited. Nothing else in the row is touched, and no
row is deleted. Runs once per database (`once`): if staff later put a link back on purpose, it stays.
"""
from __future__ import annotations

import json
import re

from ..db import now_iso
from . import once

_GROUP = r'https?://groups\.google\.com/(?:g|group|forum/#!forum)/wrrf-community'
OLD_LINK = re.compile(rf'^\s*{_GROUP}(?:[/?#]\S*)?\s*$', re.I)
OLD_ANCHOR = re.compile(rf'<a\b[^>]*\bhref=(["\']){_GROUP}[^"\']*\1[^>]*>(.*?)</a>', re.I | re.S)
SHIPPED_COMMUNITY_ROW = ('WRRF community group', 'group')      # label and icon of the old default row


def strip_text(value: str) -> str:
    """`value` without the old group link: '' when it is only the link, else its words with the link unwrapped."""
    if not isinstance(value, str) or 'wrrf-community' not in value.lower():
        return value
    if OLD_LINK.match(value):
        return ''
    return OLD_ANCHOR.sub(lambda m: m.group(2), value)


def strip_rows(key: str, rows: list) -> list:
    out = []
    for row in rows:
        if not isinstance(row, dict):
            out.append(row)
            continue
        if (key == 'layout_footer_community' and OLD_LINK.match(str(row.get('url') or ''))
                and (str(row.get('label') or '').strip(), str(row.get('icon') or '').strip()) == SHIPPED_COMMUNITY_ROW):
            continue
        out.append({name: strip_text(v) for name, v in row.items()})
    return out


def run(db) -> None:
    if not db.table_exists('content_blocks'):
        return
    if not once(db, 'retire-old-group-link-v1'):
        return
    changed = []
    for row in db.all("SELECT key, type, value FROM content_blocks WHERE value LIKE '%wrrf-community%'"):
        value = row['value'] or ''
        if row['type'] == 'list':
            try:
                rows = json.loads(value)
            except ValueError:
                continue
            if not isinstance(rows, list):
                continue
            new = json.dumps(strip_rows(row['key'], rows), ensure_ascii=False)
            if json.loads(new) == rows:
                continue
        else:
            new = strip_text(value)
            if new == value:
                continue
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [new, now_iso(), row['key']])
        changed.append(row['key'])
    if changed:
        db.audit(None, 'migration_content_defaults',
                 'Mailing lists: took the link to the previous Google Group out of ' + ', '.join(sorted(changed)))
