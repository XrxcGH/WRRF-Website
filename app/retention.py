"""Retention for the rows the website database owns: python -m app retention [--apply --by NAME]

A dry run (the default) only counts what is past its period. `--apply` deletes those rows inside one transaction,
writes one audit_log row naming who ran it, then compacts the file (VACUUM). Cadence (DEPLOYMENT.md): a dry run
monthly; `--apply` quarterly, by a named admin, never while a legal hold is in place.

Periods live in ONE place, RETENTION below. The sources are WRRF's own documents:
  * Document Retention and Destruction Policy (01 Organization / 02 Policies), v1.0, a DRAFT FOR BOARD ADOPTION;
  * the Privacy page's "How long we keep it" table (app/content/privacy.py), which cites that policy.
The policy has no row for web form messages yet (see the note on 'contact_messages'); the owner set the defaults.
"""
from __future__ import annotations

from datetime import date

VOLUNTEER_SUBJECT = 'Volunteer interest'   # app/routes/contact.py stores volunteer sign-ups with this subject

RETENTION = {
    # Contact form messages. Privacy page row: "Contact form messages: 3 years". The policy's schedule has NO
    # row for web form messages; the nearest is "Email, general: Gmail, 3 years (practice, not technically
    # enforced)". Owner default: 3 years. Reconcile the policy and the privacy table before relying on --apply.
    'contact_messages': {
        'label': 'Contact form messages',
        'table': 'contact_messages',
        'where': f"COALESCE(subject, '') != '{VOLUNTEER_SUBJECT}'",
        'years': 3,
    },
    # Volunteer form sign-ups (stored in the same table). Policy row: "Volunteer rosters and shift records:
    # 09 CalGames / 10 Conferences, 3 years"; the privacy table repeats it. Owner default: 3 years.
    'volunteer_messages': {
        'label': 'Volunteer form sign-ups',
        'table': 'contact_messages',
        'where': f"COALESCE(subject, '') = '{VOLUNTEER_SUBJECT}'",
        'years': 3,
    },
    # Staff audit log (sign-ins, edits, deletions). No policy row: it is the website's own change record and
    # holds staff email addresses. Owner default: 3 years.
    'audit_log': {
        'label': 'Staff audit log',
        'table': 'audit_log',
        'where': None,
        'years': 3,
    },
}

NOT_COVERED = (
    'Not covered here: signed waivers, guardian consents, media releases, incident reports, student records, '
    'volunteer rosters kept in Drive, and email. Those are Drive, Gmail or paper records; their owners handle '
    'them at the June annual review (Document Retention and Destruction Policy, section 4).'
)
LEGAL_HOLD = ('A legal hold stops all routine deletion (policy section 5). Never run --apply while one is in '
              'place, or while a hold is being considered.')
DRAFT_NOTE = ('The retention policy is a draft for Board adoption, and it has no row for web form messages yet: '
              'the periods above are the owner\'s defaults (3 years).')


def cutoff_for(years: int, today: date | None = None) -> date:
    today = today or date.today()
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # February 29
        return today.replace(year=today.year - years, day=28)


def _where(rule: dict) -> str:
    extra = f" AND ({rule['where']})" if rule.get('where') else ''
    return f'created_at < ?{extra}'


def plan(dbo, today: date | None = None) -> list[dict]:
    """Rows past their period, per RETENTION entry: key, label, table, years, cutoff (ISO date), count, oldest."""
    out = []
    for key, rule in RETENTION.items():
        cutoff = cutoff_for(rule['years'], today).isoformat()
        if not dbo.table_exists(rule['table']):
            out.append({'key': key, 'label': rule['label'], 'table': rule['table'], 'years': rule['years'],
                        'cutoff': cutoff, 'count': 0, 'oldest': None})
            continue
        where = _where(rule)
        row = dbo.get(f"SELECT COUNT(*) AS n, MIN(created_at) AS oldest FROM {rule['table']} WHERE {where}", [cutoff])
        out.append({'key': key, 'label': rule['label'], 'table': rule['table'], 'years': rule['years'],
                    'cutoff': cutoff, 'count': int(row['n'] or 0), 'oldest': row['oldest']})
    return out


def apply(dbo, by: str, today: date | None = None) -> list[dict]:
    """Delete everything plan() lists, in one transaction, then audit and VACUUM. Returns the plan with counts
    of rows actually deleted."""
    rows = plan(dbo, today)
    with dbo.transaction():
        for r in rows:
            if not r['count']:
                continue
            rule = RETENTION[r['key']]
            cur = dbo.run(f"DELETE FROM {rule['table']} WHERE {_where(rule)}", [r['cutoff']])
            r['count'] = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else r['count']
        detail = ', '.join(f"{r['key']} {r['count']} before {r['cutoff']}" for r in rows)
        dbo.audit(None, 'retention', f'by {by}: {detail}')
    if any(r['count'] for r in rows):
        try:
            dbo.run('VACUUM')
        except Exception:
            pass  # compaction is a nicety; the deletions are committed
    return rows
