"""Resources group: team resources, document library and downloads, merch, calendar, privacy,
search (+ JSON suggestions), the style guide, sitemap.xml, robots.txt and favicon."""
from __future__ import annotations

import mimetypes
import re
from datetime import date
from pathlib import Path

from flask import (Blueprint, Response, abort, current_app, g, jsonify, make_response, redirect, request, send_file,
                   url_for)
from jinja2 import TemplateNotFound
from markupsafe import Markup, escape

from .. import db
from ..content_store import get_blocks, get_lists
from ..data.history import CALGAMES, CONFERENCE
from ..features import has_public_documents
from ..queries import doc_categories, past_events, public_documents, upcoming_events
from ..sanitize import brand_markup
from ..search import TYPES, normalise_query, search as run_search, suggest as run_suggest
from ..security import check_rate, current_user
from ..views import file_size, render_page
from .calendar_ics import calendar_context

bp = Blueprint('resources', __name__)
# One helper for every template that links to the Document Library: {% if has_public_documents() %} (app/features.py)
bp.add_app_template_global(has_public_documents, 'has_public_documents')

INLINE_TYPES = {'application/pdf', 'image/png', 'image/jpeg', 'image/gif', 'image/webp', 'text/plain'}
SAFE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$')

# ---- document library helpers (Resources page strip and /documents) ----
_MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
           'November', 'December')
KIND_BY_EXT = {'pdf': 'pdf', 'doc': 'doc', 'docx': 'doc', 'odt': 'doc', 'rtf': 'doc', 'txt': 'doc', 'md': 'doc',
               'xls': 'sheet', 'xlsx': 'sheet', 'csv': 'sheet', 'ods': 'sheet',
               'ppt': 'slides', 'pptx': 'slides', 'odp': 'slides',
               'png': 'image', 'jpg': 'image', 'jpeg': 'image', 'gif': 'image', 'webp': 'image'}
KIND_ORDER = ('pdf', 'doc', 'sheet', 'slides', 'image', 'other')


# ---- text helpers for short card and callout copy (template filters: hold, stack_labels) ----
# A date ("June 2, 2003", "November 2026", "November 13") or a hyphenated word ("sign-in", "Good-faith", "tax-deductible")
# is one unit: a line may break before or after it, never inside it. Words over 22 characters may still break.
_HOLD = re.compile(r'\b(?:' + '|'.join(_MONTHS) + r') (?:\d{1,2}, \d{4}|\d{4}|\d{1,2})\b|[^\s<>]*\w-\w[^\s<>]*')


@bp.app_template_filter('hold')
def hold_text(value) -> Markup:
    """Plain staff text, escaped, with FIRST in italics and every date and hyphenated word kept on one line
    (`{{ blocks.donate_tax_text|hold }}`). Only for element content, never inside an attribute."""
    if value is None or value == '':
        return Markup('')
    text = value.__html__() if hasattr(value, '__html__') else str(escape(value))

    def keep(m):
        word = m.group(0)
        return f'<span class="nowrap">{word}</span>' if len(word) <= 22 else word
    return Markup(brand_markup(_HOLD.sub(keep, text)))


_TABLE = re.compile(r'<table\b[^>]*>.*?</table>', re.I | re.S)
_CELL = re.compile(r'<(td|th)\b([^>]*)>', re.I)


@bp.app_template_filter('stack_labels')
def stack_labels(html) -> Markup:
    """Sanitised html whose tables can stack into blocks on a phone without losing their column heads: every body
    cell after the first carries its column head in data-label (the stylesheet prints it above the cell), and every
    part of the table states its ARIA role, because a cell shown as a block loses the implicit one. Applied AFTER
    |rich (the sanitiser allows neither attribute in staff text): `{{ s.body|email_tokens|rich|stack_labels }}`."""
    text = str(html or '')
    if '<table' not in text.lower():
        return Markup(text)

    def table(m):
        t = m.group(0)
        head = re.search(r'<thead\b.*?</thead>', t, re.I | re.S)
        heads = [re.sub(r'<[^>]+>', '', h).strip().replace('"', '&quot;')
                 for h in re.findall(r'<th\b[^>]*>(.*?)</th>', head.group(0) if head else '', re.I | re.S)]

        def row(rm):
            n = -1

            def cell(cm):
                nonlocal n
                n += 1
                tag, rest = cm.group(1).lower(), cm.group(2)
                in_head = rm.group(1).lower() == 'thead'
                role = 'columnheader' if tag == 'th' and (in_head or 'scope="col"' in rest) else ('rowheader' if tag == 'th' else 'cell')
                label = f' data-label="{heads[n]}"' if tag == 'td' and not in_head and 0 < n < len(heads) and heads[n] else ''
                return f'<{tag}{rest} role="{role}"{label}>'
            return re.sub(r'<tr\b([^>]*)>', r'<tr\1 role="row">', _CELL.sub(cell, rm.group(0)), flags=re.I)

        def group(gm):
            body = re.sub(r'<tr\b.*?</tr>', lambda r, g=gm: row(_Row(r.group(0), g.group(1))), gm.group(0), flags=re.I | re.S)
            return re.sub(r'^<(thead|tbody|tfoot)\b([^>]*)>', r'<\1\2 role="rowgroup">', body, flags=re.I)
        t = re.sub(r'<(thead|tbody|tfoot)\b[^>]*>.*?</\1>', group, t, flags=re.I | re.S)
        return re.sub(r'^<table\b([^>]*)>', r'<table\1 role="table">', t, flags=re.I)
    return Markup(_TABLE.sub(table, text))


class _Row:
    """One <tr> and the row group it sits in, shaped like a regex match for stack_labels()."""
    def __init__(self, html: str, group: str):
        self._html, self._group = html, group

    def group(self, n: int) -> str:
        return self._group if n == 1 else self._html


def _date_label(value) -> str:
    try:
        d = date.fromisoformat(str(value or '')[:10])
    except ValueError:
        return ''
    return f'{_MONTHS[d.month - 1]} {d.day}, {d.year}'


def _folder_map(blocks) -> dict:
    """category id -> {slug, name}; id 0 is the catch-all folder for files with no (or a deleted) category."""
    out = {c['id']: {'slug': c['slug'] or f"folder-{c['id']}", 'name': c['name'], 'description': c.get('description') or ''}
           for c in doc_categories()}
    out[0] = {'slug': 'other', 'name': blocks.get('documents_other_folder') or 'Other documents', 'description': ''}
    return out


def _decorate_doc(d: dict, folders: dict) -> dict:
    name = d.get('original_name') or ''
    ext = name.rsplit('.', 1)[-1].lower()[:5] if '.' in name else 'file'
    if not re.fullmatch(r'[a-z0-9]+', ext):
        ext = 'file'
    folder = folders.get(d.get('category_id')) or folders[0]
    when = d.get('updated_at') or d.get('uploaded_at')
    status = d.get('status') if d.get('status') in DOC_STATUSES else 'draft'
    return {**d, 'ext': ext, 'kind': KIND_BY_EXT.get(ext, 'other'), 'folder_slug': folder['slug'],
            'folder_name': folder['name'], 'date_label': _date_label(when), 'sort_date': str(when or '')[:10],
            'size_label': file_size(d.get('size')), 'is_public': d.get('visibility') == 'public',
            'status': status,
            'adopted_label': _date_label(d.get('adopted_on')) if status in ('adopted', 'superseded') else ''}


# Document status (cms item #6, app/migrations/110_doc_status.py). Only ADOPTED and FILED files are listed under the
# governing documents folder; a draft, reference, or superseded file filed there is listed under its own heading
# instead, so nothing reads as adopted unless staff marked it so. A draft always carries the "Draft for Board
# Adoption" chip, a filed file a neutral "Filed" chip, and a reference file (the default for an upload) no chip.
DOC_STATUSES = ('draft', 'adopted', 'filed', 'reference', 'superseded')
GOVERNING_SLUGS = ('governance',)
GOVERNING_STATUSES = ('adopted', 'filed')
FEATURED_SKIP = ('superseded',)             # never featured as "New in the Library" on /resources
STATUS_FOLDERS = {'draft': (-1, 'drafts', 'documents_drafts_folder', 'Drafts for Board Adoption'),
                  'reference': (-3, 'reference', 'documents_reference_folder', 'Reference Documents'),
                  'superseded': (-2, 'superseded', 'documents_superseded_folder', 'Superseded Documents')}


def _apply_status_folders(folders: dict, docs: list[dict], blocks) -> dict:
    """Move non-adopted files out of the governing folders (in place) and return the folder map with the extra
    headings placed right after the governing folder, in the same order everywhere."""
    used = set()
    for d in docs:
        if d['status'] not in GOVERNING_STATUSES and d['folder_slug'] in GOVERNING_SLUGS:
            cid, slug, key, fallback = STATUS_FOLDERS[d['status']]
            d.update({'status_folder': cid, 'folder_slug': slug, 'folder_name': blocks.get(key) or fallback})
            used.add(d['status'])
    if not used:
        return folders
    out: dict = {}
    for cid, f in folders.items():
        out[cid] = f
        if f['slug'] in GOVERNING_SLUGS:
            for status in ('draft', 'reference', 'superseded'):
                if status in used:
                    sid, slug, key, fallback = STATUS_FOLDERS[status]
                    out[sid] = {'slug': slug, 'name': blocks.get(key) or fallback, 'description': ''}
    return out


def _privacy_sections() -> list[dict]:
    """The privacy policy rows with numbers and safe, unique anchor ids."""
    out, seen = [], {'main', 'top', 'content', 'summary', 'contents'}
    for row in get_lists().get('privacy_sections') or []:
        title = (row.get('title') or '').strip()
        body = row.get('body') or ''
        if not title and not body.strip():
            continue
        base = re.sub(r'[^a-z0-9]+', '-', (row.get('slug') or title).lower()).strip('-') or 'section'
        slug, n = base, 2
        while slug in seen:
            slug, n = f'{base}-{n}', n + 1
        seen.add(slug)
        out.append({'n': len(out) + 1, 'id': slug, 'title': title, 'body': body})
    return out


@bp.get('/resources')
def index():
    blocks = get_blocks()
    folders = _folder_map(blocks)
    # "New in the Library" shows current files only: a superseded file is not news (drafts stay: every file that
    # was in the library before statuses existed reads as a draft, and a draft for Board adoption is current work)
    featured = [d for d in (_decorate_doc(d, folders) for d in public_documents(False))
                if d['status'] not in FEATURED_SKIP][:4]
    _apply_status_folders(folders, featured, blocks)
    return render_page('pages/resources.html', section='resources', featured=featured)


@bp.get('/merch')
def merch():
    return render_page('pages/merch.html', section='store')


@bp.get('/store')
def store_moved():
    query = request.query_string.decode('latin-1')   # keep ?ref=... like every other legacy redirect does
    return redirect(url_for('resources.merch') + (f'?{query}' if query else ''), 301)


@bp.get('/calendar')
def calendar():
    return render_page('pages/calendar.html', section='calendar', **calendar_context())


@bp.get('/privacy')
def privacy():
    return render_page('pages/privacy.html', section=None, sections=_privacy_sections())


# ------------------------------------------------------------------------ documents
@bp.get('/documents')
def documents():
    """The Document Library. Visitors see it only while at least one public document exists (else a plain 404, like
    any hidden feature); signed-in staff always see it, with a preview notice and the friendly empty page."""
    staff = current_user() is not None
    published = has_public_documents()
    if not published:
        if not staff:
            abort(404)
        g.preview_of = 'documents_library'      # noindex, nofollow, no-store (see app/routes/features.py)
    docs = public_documents(staff)
    blocks = get_blocks()
    folders = _folder_map(blocks)
    decorated = [_decorate_doc(d, folders) for d in docs]
    folders = _apply_status_folders(folders, decorated, blocks)   # adoption status (cms #6): drafts leave the governing heading
    by_folder: dict[int, list] = {}
    for d in decorated:
        cid = d.get('status_folder') or (d['category_id'] if d['category_id'] in folders else 0)
        by_folder.setdefault(cid, []).append(d)
    order = [cid for cid in folders if cid and by_folder.get(cid)] + ([0] if by_folder.get(0) else [])
    groups = [(dict(folders[cid], id=cid), by_folder[cid]) for cid in order]
    rows = [d for _cat, ds in groups for d in ds]
    kinds = [(k, sum(1 for d in rows if d['kind'] == k)) for k in KIND_ORDER if any(d['kind'] == k for d in rows)]
    latest = max((d['sort_date'] for d in rows if d['sort_date']), default='')
    return render_page('pages/documents.html', section='resources', groups=groups, staff=staff, documents=docs,
                       rows=rows, kinds=kinds, latest_label=_date_label(latest), library_published=published,
                       noindex=not published)


@bp.get('/files/<int:doc_id>')
def download(doc_id: int):
    if request.path != f'/files/{doc_id}':  # /files/01 and friends are not the canonical address
        abort(404)
    doc = db.get('SELECT * FROM documents WHERE id = ?', [doc_id])
    staff = current_user() is not None
    # Fail closed: only 'public' is public. A staff-only file looks exactly like a missing one to visitors.
    if not doc or (doc['visibility'] != 'public' and not staff):
        abort(404)
    stored = doc['stored_name'] or ''
    if not SAFE_NAME.match(stored):
        abort(404)
    path = Path(current_app.config['UPLOAD_DIR']) / stored
    if not path.is_file():
        current_app.logger.warning('document %s is missing its file %s', doc_id, stored)
        abort(404)
    mime = (doc['mime'] or '').split(';')[0].strip().lower() or mimetypes.guess_type(doc['original_name'] or '')[0] or ''
    # The row's title opens a PDF, picture, or text file in the browser; its Download button asks for the file itself
    # (?download=1), so "Download" always downloads instead of replacing the page with the file.
    inline = mime in INLINE_TYPES and request.args.get('download') != '1'
    resp = send_file(path, mimetype=mime or 'application/octet-stream', as_attachment=not inline,
                     download_name=doc['original_name'] or stored, conditional=True, max_age=0)
    if doc['visibility'] == 'public':
        resp.headers['Cache-Control'] = 'public, max-age=3600'
    else:
        resp.headers['Cache-Control'] = 'private, no-store'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['X-Robots-Tag'] = 'noindex'
    return resp


# --------------------------------------------------------------------------- search
def _query_arg() -> str:
    values = request.args.getlist('q')
    return normalise_query(values[0] if values else '')


@bp.get('/search')
def search():
    check_rate('search')
    q = _query_arg()
    types = request.args.getlist('type')
    type_filter = types[0] if types and types[0] in TYPES else None
    staff = current_user() is not None
    too_short = bool(q) and len(q) < 2
    search_failed = False
    try:
        all_results = run_search(q, include_staff_docs=staff) if q and not too_short else []
    except Exception:  # a broken index must not take the page down: show the designed error state
        current_app.logger.exception('search failed for %r', q)
        all_results, search_failed = [], True
    counts: dict[str, int] = {}
    for r in all_results:
        counts[r['type_key']] = counts.get(r['type_key'], 0) + 1
    results = [r for r in all_results if not type_filter or r['type_key'] == type_filter]
    # the index is still being built (search.py): say so, and never let a browser keep that answer
    partial = getattr(all_results, 'partial', False)
    title = f'Search: {q}' if q else None
    page = render_page('pages/search.html', title_key='search', page_title=title, query=q, results=results,
                       all_results=all_results, counts=counts, type_filter=type_filter,
                       type_labels=list(TYPES.items()), too_short=too_short, search_failed=search_failed,
                       search_partial=partial, noindex=True, section=None)
    if not (partial or search_failed):
        return page
    resp = make_response(page)
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/search/suggest')
def suggest():
    check_rate('suggest')
    q = _query_arg()
    failed = False
    try:
        results = run_suggest(q, include_staff_docs=current_user() is not None) if len(q) >= 2 else []
    except Exception:      # the box shows its own message for any answer that is not a 200
        current_app.logger.exception('suggestions failed for %r', q)
        results, failed = [], True
    partial = getattr(results, 'partial', False)      # the index is still being built: ask again in a moment
    resp = jsonify(query=q, results=results, partial=partial)
    if failed:
        resp.status_code = 503
    keep = current_user() is None and not partial and not failed
    resp.headers['Cache-Control'] = 'private, max-age=60' if keep else 'no-store'
    resp.headers['X-Robots-Tag'] = 'noindex'
    return resp


# -------------------------------------------------------------------- style guide
@bp.get('/styleguide')
def styleguide():
    # A developer reference, not visitor content: public visitors of a production site get a 404.
    # Signed-in staff, and any development or test copy, can open it.
    if current_app.config.get('WRRF_PRODUCTION') and current_user() is None:
        abort(404)
    try:
        return render_page('pages/styleguide.html', title_key='styleguide', fallback_title='Style Guide', noindex=True,
                           body_class='page-styleguide')
    except TemplateNotFound:
        abort(404)


# -------------------------------------------------------------- crawlers and icons
PUBLIC_PATHS = ['/', '/about', '/board', '/interns', '/safety', '/calgames', '/calgames/2026', '/calgames/2025',
                '/calgames/archive', '/conference', '/conference/2025', '/conference/archive', '/resources',
                '/volunteer', '/calendar', '/merch', '/contact', '/contact/sponsor', '/privacy', '/accessibility']
# Pages that exist only while their content does: listed in the sitemap (and found by search) only then.
# /documents needs at least one public document (has_public_documents() in app/features.py).
CONDITIONAL_PATHS = {'/documents': has_public_documents}


def _base() -> str:
    site = (current_app.config.get('SITE_URL') or '').rstrip('/')
    return site if re.match(r'^https?://[A-Za-z0-9.-]+(:\d+)?$', site) else request.host_url.rstrip('/')


@bp.get('/sitemap.xml')
def sitemap():
    from xml.sax.saxutils import escape as xml_escape
    base = _base()
    paths = list(PUBLIC_PATHS)
    paths += [p for p, is_live in CONDITIONAL_PATHS.items() if is_live()]
    try:  # hidden-until-ready trust pages (/donate, /records) join the sitemap once switched on
        from .trust import live_gated_paths
        paths += live_gated_paths()
    except Exception:
        current_app.logger.exception('trust pages unavailable for the sitemap')
    try:
        from .. import cms_store
        getter = getattr(cms_store, 'get_published_pages', None)
        for p in (getter() if callable(getter) else []) or []:
            if p.get('slug'):
                paths.append(f"/p/{p['slug']}")
    except Exception:
        current_app.logger.exception('custom pages unavailable for the sitemap')
    seen, lines = set(), ['<?xml version="1.0" encoding="UTF-8"?>',
                          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in paths:
        if p in seen:
            continue
        seen.add(p)
        lines.append(f'  <url><loc>{xml_escape(base + p)}</loc></url>')
    lines.append('</urlset>')
    resp = Response('\n'.join(lines) + '\n', mimetype='application/xml')
    resp.headers['Cache-Control'] = 'public, max-age=3600'
    return resp


@bp.get('/robots.txt')
def robots():
    if current_app.config.get('WRRF_PRODUCTION'):
        body = ('User-agent: *\nDisallow: /staff\nDisallow: /search\nDisallow: /files/\n\n'
                f'Sitemap: {_base()}/sitemap.xml\n')
    else:  # development, test and staging copies are never indexed
        body = 'User-agent: *\nDisallow: /\n'
    resp = Response(body, mimetype='text/plain')
    resp.headers['Cache-Control'] = 'public, max-age=3600'
    return resp


@bp.get('/favicon.ico')
def favicon():
    static = Path(current_app.static_folder)
    for name in ('img/favicon.ico', 'favicon.ico'):
        if (static / name).is_file():
            return current_app.send_static_file(name)
    abort(404)
