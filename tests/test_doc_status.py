"""Adoption status on every library document (owner item #6; app/migrations/110_doc_status.py).

Statuses: reference (the default for a new upload: no chip), draft (the safe reading of an existing row and always
chipped), adopted (with the date the Board adopted it), filed (neutral chip), superseded. Only adopted and filed files
appear under the governing documents heading (the Documents page and the About shelf); a draft shows the "Draft for
Board Adoption" chip wherever it is listed. Search and downloads do not change.

Owner decision 3 (November 2026, "simplify to reduce redundancy"): the library lists each folder as a heading with
its files under it, so a row no longer prints its folder name, and a chip shows only where it says something the
heading does not. Still true, and tested below: a draft ALWAYS carries a chip (the short "Draft" under the heading
that already reads "Drafts for Board Adoption", the full chip anywhere else); a reference file carries none.
"""
from __future__ import annotations

import re
import sqlite3

import pytest

from cms_support import admin_client, file, post, text


def _cat(app, slug):
    from app import db
    with app.app_context():
        return db.scalar('SELECT id FROM doc_categories WHERE slug = ?', [slug])


def add_doc(app, title, category='governance', status=None, adopted_on=None, visibility='public'):
    from app import cms_store, db
    with app.app_context():
        cols, vals = '', []
        if status:
            cols, vals = ', status, adopted_on', [status, adopted_on]
        db.run('INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at'
               f'{cols}) VALUES (?, ?, ?, ?, ?, 1200, ?, ?{", ?, ?" if status else ""})',
               [_cat(app, category), title, f'x{abs(hash(title))}.bin', title.lower().replace(' ', '-') + '.pdf',
                'application/pdf', visibility, '2026-06-01T09:00:00'] + vals)
        cms_store.invalidate()
        return db.scalar('SELECT id FROM documents WHERE title = ?', [title])


def row_of(html, title):
    """What a visitor reads in the row of `title`: its markup without the opening tag (whose data-filter-text holds
    the folder name for the search box) and without the hidden text."""
    m = re.search(r'<li class="doc-row"[^>]*>((?:(?!</li>).)*?>' + re.escape(title) + r'<.*?)</li>', html, re.S)
    assert m, title
    return re.sub(r'<span class="visually-hidden">.*?</span>', '', m.group(1), flags=re.S)


def heading_of(html, title):
    """The folder heading the row of `title` sits under on the Document Library page."""
    for group in re.findall(r'<section class="documents-group"[^>]*>(.*?)</section>', html, re.S):
        if re.search(r'<a class="doc-title"[^>]*>' + re.escape(title) + '</a>', group):
            return re.sub(r'<[^>]+>', '', re.search(r'<h2[^>]*>(.*?)</h2>', group, re.S).group(1)).strip()
    raise AssertionError(f'{title} is under no folder heading')


# ------------------------------------------------------------------ migration
def test_migration_adds_columns_and_every_existing_row_is_a_draft(tmp_path):
    from app.db import Database, connect
    from app.migrations import run_all
    path = tmp_path / 'old.db'
    conn = sqlite3.connect(path)
    conn.executescript('CREATE TABLE documents (id INTEGER PRIMARY KEY, category_id INTEGER, title TEXT NOT NULL, '
                       'description TEXT, stored_name TEXT NOT NULL, original_name TEXT NOT NULL, mime TEXT, size INTEGER, '
                       "visibility TEXT NOT NULL DEFAULT 'staff', uploaded_by INTEGER, uploaded_at TEXT NOT NULL, updated_at TEXT);"
                       "INSERT INTO documents (title, stored_name, original_name, uploaded_at) VALUES ('Bylaws', 'a', 'a.pdf', '2020-01-01');")
    conn.commit()
    conn.close()
    db = Database(connect(path))
    run_all(db)
    assert {'status', 'adopted_on'} <= db.columns('documents')
    assert db.get('SELECT status, adopted_on FROM documents') == {'status': 'draft', 'adopted_on': None}
    # a status staff set is never touched again
    db.run("UPDATE documents SET status = 'adopted', adopted_on = '2004-01-01'")
    run_all(db)
    assert db.get('SELECT status, adopted_on FROM documents') == {'status': 'adopted', 'adopted_on': '2004-01-01'}
    # the newer values survive every later boot too (no migration rewrites staff data)
    for value in ('filed', 'reference', 'draft', 'superseded'):
        db.run('UPDATE documents SET status = ?', [value])
        run_all(db)
        assert db.scalar('SELECT status FROM documents') == value
    db.close()


# ------------------------------------------------------------------ store rules
def test_store_requires_a_date_for_adopted_and_rejects_future_dates(app):
    from app import cms_store
    with app.app_context():
        assert cms_store._document_status({'status': 'adopted', 'adopted_on': '2025-03-04'}) == ('adopted', '2025-03-04')
        assert cms_store._document_status({}) == ('reference', None)            # the default for a new upload
        assert cms_store._document_status({'status': 'nonsense'}) == ('reference', None)
        assert cms_store._document_status({'status': 'filed', 'adopted_on': '2025-03-04'}) == ('filed', None)
        assert cms_store._document_status({'status': 'reference', 'adopted_on': '2025-03-04'}) == ('reference', None)
        assert cms_store._document_status({'status': 'draft', 'adopted_on': '2025-03-04'}) == ('draft', None)
        assert cms_store._document_status({'status': 'superseded', 'adopted_on': '2020-01-01'}) == ('superseded', '2020-01-01')
        with pytest.raises(cms_store.ValidationError) as exc:
            cms_store._document_status({'status': 'adopted'})
        assert exc.value.field == 'adopted_on'
        with pytest.raises(cms_store.ValidationError):
            cms_store._document_status({'status': 'adopted', 'adopted_on': '2999-01-01'})
        # an edit that sends no status keeps the current one
        assert cms_store._document_status({'status': ''}, {'status': 'adopted', 'adopted_on': '2020-01-01'}) == \
            ('adopted', '2020-01-01')
        assert cms_store._document_status({'status': ''}, {'status': 'filed'}) == ('filed', None)
        assert cms_store._document_status({'status': ''}, {'status': 'garbled'}) == ('draft', None)   # safe reading


def test_staff_set_status_through_the_form_and_it_is_audited(app):
    ac = admin_client(app)
    page = text(ac.get('/staff/documents'))
    assert 'name="status"' in page and 'name="adopted_on"' in page and 'Draft for Board Adoption' in page
    r = post(ac, '/staff/documents', {'visibility': 'public', 'category_id': str(_cat(app, 'governance')),
                                      'title': 'Code of Conduct'}, {'file': file(b'%PDF-1.4\nhello', 'coc.pdf')},
             page='/staff/documents')
    assert r.status_code == 302
    from app import db
    with app.app_context():
        doc = db.get("SELECT * FROM documents WHERE title = 'Code of Conduct'")
        assert doc['status'] == 'reference' and doc['adopted_on'] is None     # no status chosen: the default
    assert re.search(r'<option value="reference"[^>]*selected', page)
    # adopted without a date: nothing saved, the field is named
    r = post(ac, f'/staff/documents/{doc["id"]}', {'title': 'Code of Conduct', 'visibility': 'public', 'status': 'adopted'},
             page='/staff/documents')
    assert r.status_code == 400 and 'date the Board adopted' in text(r)
    r = post(ac, f'/staff/documents/{doc["id"]}', {'title': 'Code of Conduct', 'visibility': 'public',
                                                   'category_id': str(_cat(app, 'governance')),
                                                   'status': 'adopted', 'adopted_on': '2026-02-03'}, page='/staff/documents')
    assert r.status_code == 302
    with app.app_context():
        assert db.get('SELECT status, adopted_on FROM documents WHERE id = ?', [doc['id']]) == \
            {'status': 'adopted', 'adopted_on': '2026-02-03'}
        detail = db.scalar("SELECT detail FROM audit_log WHERE action = 'document_updated' ORDER BY id DESC LIMIT 1")
        assert 'adopted 2026-02-03' in detail
    page = text(ac.get('/staff/documents'))
    assert 'Adopted February 3, 2026' in page


def test_upload_choices_filed_and_draft_are_kept_and_audited(app):
    ac = admin_client(app)
    from app import db
    for title, status in (('Annual Filing', 'filed'), ('Travel Policy', 'draft'), ('Team Packet', 'reference')):
        r = post(ac, '/staff/documents', {'visibility': 'public', 'category_id': str(_cat(app, 'calgames')),
                                          'title': title, 'status': status}, {'file': file(b'%PDF-1.4\nx', 'a.pdf')},
                 page='/staff/documents')
        assert r.status_code == 302
        with app.app_context():
            assert db.scalar('SELECT status FROM documents WHERE title = ?', [title]) == status
            assert f'({status})' in db.scalar("SELECT detail FROM audit_log WHERE action = 'document_uploaded' "
                                              'ORDER BY id DESC LIMIT 1')
    page = text(ac.get('/staff/documents'))
    assert 'Filed' in page and 'Reference' in page


# ------------------------------------------------------------------ public library
def test_reference_has_no_chip_filed_has_a_neutral_chip_and_a_draft_always_has_its_chip(app):
    add_doc(app, 'Team Packet', category='calgames', status='reference')
    add_doc(app, 'Annual Registry Filing', category='calgames', status='filed')
    add_doc(app, 'Travel Policy Draft', category='calgames', status='draft')
    html = app.test_client().get('/documents').get_data(as_text=True)
    packet, filing, draft = (row_of(html, t) for t in ('Team Packet', 'Annual Registry Filing', 'Travel Policy Draft'))
    assert 'chip' not in packet
    assert '<span class="chip chip--info">Filed</span>' in filing and 'Draft for Board Adoption' not in filing
    assert '<span class="chip chip--soon">Draft for Board Adoption</span>' in draft


def test_filed_files_sit_under_the_governing_heading_and_reference_files_do_not(app):
    add_doc(app, 'Articles on File', status='filed')
    add_doc(app, 'Background Reading', status='reference')
    html = app.test_client().get('/documents').get_data(as_text=True)
    filed, ref = row_of(html, 'Articles on File'), row_of(html, 'Background Reading')
    # Owner decision 3 (November 2026, "simplify to reduce redundancy"): the folder is the heading a row sits under,
    # so the row itself no longer prints the folder name. The rule under test is unchanged: where each file is listed.
    assert heading_of(html, 'Articles on File') == 'Governing Documents and Policies' and '>Filed<' in filed
    assert heading_of(html, 'Background Reading') == 'Reference Documents' and 'chip' not in ref
    assert 'Governing Documents and Policies' not in filed and 'Reference Documents' not in ref
    about = app.test_client().get('/about').get_data(as_text=True)
    if 'about-docs' in about:
        assert 'Articles on File' in about and 'Background Reading' not in about


def test_policy_pages_chip_a_draft_and_leave_reference_plain(app):
    from app import db
    from app.routes.trust import folder_documents
    add_doc(app, 'Reporter Card', category='governance', status='reference')
    add_doc(app, 'Draft Policy Text', category='governance', status='draft')
    with app.app_context():
        db.run("UPDATE doc_categories SET slug = 'trust-test' WHERE slug = 'governance'")
        rows = {d['title']: d['status'] for d in folder_documents('trust-test')}
    assert rows == {'Reporter Card': 'reference', 'Draft Policy Text': 'draft'}
    tpl = open('app/templates/pages/_trust_doc.html', encoding='utf-8').read()
    assert "d.status == 'draft'" in tpl and "d.status != 'adopted'" not in tpl


def test_only_adopted_files_sit_under_the_governing_heading(app):
    add_doc(app, 'Bylaws', status='adopted', adopted_on='2004-05-06')
    add_doc(app, 'Youth Protection Policy')                                     # a draft (the default)
    add_doc(app, 'Old Travel Policy', status='superseded', adopted_on='2015-01-01')
    add_doc(app, 'Team Packet', category='calgames')
    html = app.test_client().get('/documents').get_data(as_text=True)
    bylaws, draft, old, packet = (row_of(html, t) for t in ('Bylaws', 'Youth Protection Policy', 'Old Travel Policy',
                                                             'Team Packet'))
    # Owner decision 3 (November 2026): each folder is a heading and a row no longer repeats it, so "which heading"
    # is read from the group the row sits in (heading_of), not from the row.
    assert heading_of(html, 'Bylaws') == 'Governing Documents and Policies'
    assert 'Adopted May 6, 2004' in bylaws and 'chip' not in bylaws         # the date says it: no chip
    assert heading_of(html, 'Youth Protection Policy') == 'Drafts for Board Adoption'
    # every draft carries a chip, always. Under the heading that already reads "Drafts for Board Adoption" it is
    # the short chip (the same words are not repeated on every row); anywhere else it is the full one
    assert '<span class="chip chip--soon">Draft</span>' in draft and 'Draft for Board Adoption' not in draft
    assert '<span class="chip chip--soon">Draft for Board Adoption</span>' in packet
    # a superseded governing file: its own heading says so, so the row adds no chip
    assert heading_of(html, 'Old Travel Policy') == 'Superseded Documents' and 'chip' not in old
    assert heading_of(html, 'Team Packet') == 'CalGames'
    # the folder buttons follow: governing drafts have their own button, after the governing folder
    folders = re.findall(r'data-filter-value="([a-z0-9-]+)"', html)
    assert folders.index('governance') < folders.index('drafts') < folders.index('superseded')
    assert re.search(r'<li class="doc-row" data-folder="drafts"[^>]*>(?:(?!</li>).)*?>Youth Protection Policy<', html, re.S)


def test_a_draft_always_carries_a_chip_wherever_it_is_listed(app):
    """The rule owner decision 3 must not weaken: no draft may read as adopted. Every draft row carries a chip in
    the library (any folder, either wording of the short chip) and in "New in the Library" on Resources."""
    from app import cms_store
    add_doc(app, 'Whistleblower Policy')                                        # governance draft
    add_doc(app, 'Rule Changes', category='calgames')                           # a draft in an ordinary folder
    add_doc(app, 'Volunteer Handbook', category='training', status='draft')
    add_doc(app, 'Team Packet', category='calgames', status='reference')
    client = app.test_client()
    for short in ('Draft', ''):                    # staff may blank the short chip: the full one shows instead
        with app.app_context():
            cms_store.save_block('documents_status_draft_short', short, None)
        html = client.get('/documents').get_data(as_text=True)
        for title in ('Whistleblower Policy', 'Rule Changes', 'Volunteer Handbook'):
            assert 'class="chip chip--soon"' in row_of(html, title), (title, short)
        assert ('<span class="chip chip--soon">Draft for Board Adoption</span>' in row_of(html, 'Whistleblower Policy')) \
            is (short == '')
        assert 'chip' not in row_of(html, 'Team Packet')
    # the strip on Resources lists rows outside their folders: each draft keeps the full chip there
    res = client.get('/resources').get_data(as_text=True)
    res = res[res.index('id="downloads"'):]
    for title in ('Whistleblower Policy', 'Rule Changes', 'Volunteer Handbook'):
        assert '<span class="chip chip--soon">Draft for Board Adoption</span>' in row_of(res, title), title
    assert 'chip' not in row_of(res, 'Team Packet')


def test_a_superseded_file_outside_the_governing_folder_keeps_its_chip(app):
    """Only a governing file moves under the Superseded Documents heading. Anywhere else nothing above the row
    says it is superseded, so the row keeps the chip."""
    add_doc(app, 'Old Field Tour Notes', category='calgames', status='superseded', adopted_on='2019-01-01')
    html = app.test_client().get('/documents').get_data(as_text=True)
    assert heading_of(html, 'Old Field Tour Notes') == 'CalGames'
    assert '<span class="chip chip--past">Superseded</span>' in row_of(html, 'Old Field Tour Notes')


def test_downloads_and_search_do_not_change_for_drafts(app):
    from app import db
    doc_id = add_doc(app, 'Whistleblower Policy')
    with app.app_context():
        assert db.scalar('SELECT status FROM documents WHERE id = ?', [doc_id]) == 'draft'
    client = app.test_client()
    r = client.get(f'/files/{doc_id}')
    assert r.status_code in (200, 404)    # 404 only because the test row has no file on disk
    found = client.get('/search?q=Whistleblower').get_data(as_text=True)
    assert f'/files/{doc_id}' in found     # the draft is still found (titles may carry <mark> highlights)


def test_about_shelf_lists_adopted_governing_documents_only(app):
    add_doc(app, 'Articles of Incorporation', status='adopted', adopted_on='2003-04-01')
    add_doc(app, 'Conflict of Interest Policy')
    html = app.test_client().get('/about').get_data(as_text=True)
    if 'about-docs' not in html:
        pytest.skip('About shows no policy shelf')
    assert 'Articles of Incorporation' in html and 'Conflict of Interest Policy' not in html


def test_status_wording_is_editable():
    from app import content
    for key, default in (('documents_status_draft', 'Draft for Board Adoption'),
                         ('documents_status_superseded', 'Superseded'), ('documents_status_adopted', 'Adopted'),
                         ('documents_status_filed', 'Filed'), ('documents_reference_folder', 'Reference Documents'),
                         ('documents_status_draft_short', 'Draft'),
                         ('documents_drafts_folder', 'Drafts for Board Adoption'),
                         ('documents_superseded_folder', 'Superseded Documents')):
        assert content.DEFAULTS[key] == default and content.BY_KEY[key]['page'] == 'Resources'
