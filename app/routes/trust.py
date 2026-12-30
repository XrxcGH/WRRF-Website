"""Trust pages: Safety and Reporting (/safety), Accessibility (/accessibility), Donate (/donate) and Public Records
(/records), plus the template helpers the Contact, Volunteer and CalGames pages use to point at them.

/safety and /accessibility are live pages. /donate and /records are hidden-until-ready (app/features.py): while
their toggle ('donate_open', 'financials_open') is off, visitors get a 404, the page is left out of the sitemap,
search, menus and every link, and signed-in staff see a noindex preview. The media kit on the Contact press card
('presskit_open') follows the same rule as a section of a live page.

Content: app/content/safety.py, accessibility.py, donate.py, financials.py (records_*), presskit.py, contact.py.

Template globals registered here:
    safety_contact()        the address to print wherever a safety concern is mentioned (see below)
    feature_state(key)      'on' (published), 'preview' (off, signed-in staff) or '' (off, visitor)
    folder_documents(slug)  public documents in one document-library folder (empty list on any problem)
"""
from __future__ import annotations

import re

from flask import Blueprint, g

from .. import db
from ..content_store import get_blocks, get_lists
from ..features import gated, live, previewing
from ..views import emails_live, mailto, render_page, valid_email

bp = Blueprint('trust', __name__)

# Hidden-until-ready pages served here: path, toggle key, content key prefix, built-in search title.
# app/routes/resources.py (sitemap) and app/search.py read this, so a page joins them the moment it is switched on.
GATED_PAGES = (
    ('/donate', 'donate_open', 'donate', 'Donate'),
    ('/records', 'financials_open', 'records', 'Public Records'),
)
FOLDER_LIMIT = 12
_SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{0,59}$')


def live_gated_paths() -> list[str]:
    """The hidden pages that are switched on (for the sitemap)."""
    return [path for path, toggle, _prefix, _title in GATED_PAGES if live(toggle)]


# ------------------------------------------------------------------ template helpers
@bp.app_template_global('safety_contact')
def safety_contact() -> dict:
    """Where safety concerns go, one answer for every page. Three states:

    * 'safety_address_live' on (and the block 'contact_safety_email' holds a valid address): that address, as a
      mailto link (dedicated=True, note '').
    * otherwise, 'emails_live' on: the primary contact address (block 'contact_email') as a mailto link, with the
      note in 'safety_address_pending' ("use this one and put Safety in the subject").
    * otherwise (no WRRF address is live yet, owner 2026-11-11): no address may be presented as usable. linked=False,
      href is the contact form with the Safety topic picked (form_url), and the note is 'safety_address_pending_form'
      ("use the contact form"). Templates show the note and a contact-form button, never the address.

    Returns: email (the address that would be used, '' when invalid; print it only while linked), dedicated (bool),
    linked (bool: the address may be shown and opened as a mailto link), href (the button target: mailto or the
    form, '' when there is nothing to link), form_url (the contact form, Safety topic picked when it exists), note."""
    blocks = get_blocks()
    form_url = safety_form_url()
    dedicated_email = (blocks.get('contact_safety_email') or '').strip()
    if live('safety_address_live') and valid_email(dedicated_email):
        return {'email': dedicated_email, 'dedicated': True, 'href': 'mailto:' + dedicated_email, 'linked': True,
                'form_url': form_url, 'note': ''}
    email = (blocks.get('contact_email') or '').strip()
    email = email if valid_email(email) else ''
    if emails_live():
        return {'email': email, 'dedicated': False, 'href': mailto(email), 'linked': bool(email),
                'form_url': form_url, 'note': blocks.get('safety_address_pending') or ''}
    return {'email': email, 'dedicated': False, 'href': form_url, 'linked': False, 'form_url': form_url,
            'note': blocks.get('safety_address_pending_form') or blocks.get('safety_address_pending') or ''}


def _form_url(topic: str) -> str:
    """The Contact form with `topic` picked when that topic is in the form's list (staff can remove it), else the
    plain form."""
    try:
        keys = {str(t.get('key') or '').strip().lower() for t in get_lists().get('contact_form_topics') or []
                if t.get('label') and not t.get('feature_key')}
    except Exception:
        keys = set()
    return f'/contact?topic={topic}#message' if topic in keys else '/contact#message'


def safety_form_url() -> str:
    """The Contact form with the Safety topic picked."""
    return _form_url('safety')


@bp.app_template_global('giving_form_url')
def giving_form_url() -> str:
    """The Contact form with the sponsorship topic picked: where the Donate page sends people while no hosted give
    link is set, so a published Donate page is never a page with no way to give."""
    return _form_url('sponsor')


@bp.app_template_global('accessibility_contact')
def accessibility_contact() -> str:
    """The accessibility address: its own block when staff fill it in, else the primary contact address."""
    blocks = get_blocks()
    own = (blocks.get('accessibility_email') or '').strip()
    return own if valid_email(own) else (blocks.get('contact_email') or '').strip()


@bp.app_template_global('feature_state')
def feature_state(key: str) -> str:
    """'on' when the feature is published, 'preview' when it is off and staff are looking (the response is then
    sent noindex, like a hidden page), '' when it is off for a visitor."""
    if live(key):
        return 'on'
    if previewing(key):
        g.preview_of = g.get('preview_of') or key
        return 'preview'
    return ''


@bp.app_template_global('folder_documents')
def folder_documents(slug: str, limit: int = FOLDER_LIMIT) -> list[dict]:
    """Public documents in the document-library folder with this slug, newest first. [] when the slug is blank or
    unsafe, the folder does not exist or anything goes wrong (a page never breaks over it)."""
    slug = (slug or '').strip().lower()
    if not _SLUG.match(slug):
        return []
    try:
        return db.all(
            "SELECT d.id, d.title, d.description, d.size, d.original_name, d.uploaded_at, d.updated_at, "
            "COALESCE(d.status, 'draft') AS status, d.adopted_on "   # adoption status chip (cms #6)
            "FROM documents d JOIN doc_categories c ON c.id = d.category_id "
            "WHERE c.slug = ? AND d.visibility = 'public' ORDER BY d.uploaded_at DESC, d.id DESC LIMIT ?",
            [slug, int(limit)])
    except Exception:
        return []


# ------------------------------------------------------------------ pages
@bp.get('/safety')
def safety():
    return render_page('pages/safety.html', section='about')


@bp.get('/accessibility')
def accessibility():
    return render_page('pages/accessibility.html')


@bp.get('/donate')
@gated('donate_open')
def donate():
    return render_page('pages/donate.html', section='contact')


@bp.get('/records')
@gated('financials_open')
def records():
    return render_page('pages/records.html', section='about')
