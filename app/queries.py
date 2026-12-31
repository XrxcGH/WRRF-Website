"""Shared read queries for public pages (events, people, documents)."""
from __future__ import annotations

from . import db
from .data.conference_data import pacific_today
from .views import date_label

# An event counts as upcoming while staff have not marked it past and its last day is today or later
# (undated "to be announced" events stay upcoming).
_LAST_DAY = "COALESCE(NULLIF(ends_on, ''), NULLIF(starts_on, ''))"
UPCOMING_WHERE = f"status <> 'past' AND ({_LAST_DAY} IS NULL OR {_LAST_DAY} >= ?)"
PAST_WHERE = f"(status = 'past' OR ({_LAST_DAY} IS NOT NULL AND {_LAST_DAY} < ?))"


def _today() -> str:
    """Today in California (WRRF_NOW aware), whatever time zone the server runs in."""
    return pacific_today().isoformat()


def upcoming_events(limit: int | None = None, kind: str | None = None, featured_first: bool = False) -> list[dict]:
    sql = f'SELECT * FROM events WHERE {UPCOMING_WHERE}'
    params: list = [_today()]
    if kind:
        sql += ' AND kind = ?'
        params.append(kind)
    order = ['(starts_on IS NULL OR starts_on = \'\')', 'starts_on ASC', 'sort ASC', 'id ASC']
    if featured_first:
        order.insert(0, 'featured DESC')
    sql += ' ORDER BY ' + ', '.join(order)
    if limit:
        sql += ' LIMIT ?'
        params.append(int(limit))
    try:
        return db.all(sql, params)
    except Exception:
        if kind:  # older database without the cms 'kind' column
            return upcoming_events(limit, None, featured_first)
        raise


def past_events(limit: int | None = None) -> list[dict]:
    sql = f'SELECT * FROM events WHERE {PAST_WHERE} ORDER BY {_LAST_DAY} DESC, sort ASC, id DESC'
    params: list = [_today()]
    if limit:
        sql += ' LIMIT ?'
        params.append(int(limit))
    rows = db.all(sql, params)
    for ev in rows:      # the past-conference list prints date_label as it is, and automatic text is not stored
        if not ev['date_label'] and ev['starts_on']:
            ev['date_label'] = date_label(ev)
    return rows


def people(kind: str) -> list[dict]:
    return db.all('SELECT * FROM people WHERE kind = ? AND active = 1 ORDER BY is_lead DESC, sort ASC, id ASC', [kind])


def public_documents(staff: bool) -> list[dict]:
    if staff:
        return db.all('SELECT * FROM documents ORDER BY uploaded_at DESC, id DESC')
    return db.all("SELECT * FROM documents WHERE visibility = 'public' ORDER BY uploaded_at DESC, id DESC")


def doc_categories() -> list[dict]:
    return db.all('SELECT * FROM doc_categories ORDER BY sort ASC, name ASC')
