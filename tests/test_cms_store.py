"""cms_store write side: block validation per type, lists, reset, audit, cache invalidation, read helpers."""
from __future__ import annotations

import json

import pytest

from cms_support import XSS, admin_id, png_bytes
from conftest import add_fallback_templates

TEST_BLOCKS = [
    {'key': 'test_cms_text', 'page': 'CMS test', 'label': 'Test text', 'type': 'text', 'value': 'Plain default'},
    {'key': 'test_cms_area', 'page': 'CMS test', 'label': 'Test textarea', 'type': 'textarea', 'value': 'Line one\nLine two'},
    {'key': 'test_cms_html', 'page': 'CMS test', 'label': 'Test html', 'type': 'html', 'value': '<p>Default <strong>html</strong></p>'},
    {'key': 'test_cms_url', 'page': 'CMS test', 'label': 'Test url', 'type': 'url', 'value': '/calgames'},
    {'key': 'test_cms_email', 'page': 'CMS test', 'label': 'Test email', 'type': 'text', 'value': 'info@wrrf.org'},
    {'key': 'test_cms_toggle', 'page': 'CMS test', 'label': 'Test toggle', 'type': 'toggle', 'value': 'on'},
    {'key': 'test_cms_image', 'page': 'CMS test', 'label': 'Test image', 'type': 'image', 'value': ''},
    {'key': 'test_cms_image_alt', 'page': 'CMS test', 'label': 'Test image alt', 'type': 'text', 'value': ''},
    {'key': 'test_cms_list', 'page': 'CMS test', 'label': 'Test list', 'type': 'list',
     'schema': [{'name': 'title', 'label': 'Title', 'type': 'text'}, {'name': 'body', 'label': 'Body', 'type': 'textarea'},
                {'name': 'rich', 'label': 'Rich', 'type': 'html'}, {'name': 'url', 'label': 'Link', 'type': 'url'},
                {'name': 'image', 'label': 'Image', 'type': 'image'}, {'name': 'image_alt', 'label': 'Alt', 'type': 'text'},
                {'name': 'shown', 'label': 'Shown', 'type': 'toggle'}],
     'value': [{'title': 'One', 'body': 'b1', 'rich': '', 'url': '/a', 'image': '', 'image_alt': '', 'shown': 'on'},
               {'title': 'Two', 'body': 'b2', 'rich': '', 'url': '/b', 'image': '', 'image_alt': '', 'shown': 'off'},
               {'title': 'Three', 'body': 'b3', 'rich': '', 'url': '/c', 'image': '', 'image_alt': '', 'shown': 'on'}]},
]


@pytest.fixture
def test_blocks(monkeypatch):
    """Register blocks of every type for the duration of a test (restored afterwards)."""
    from app import content
    by_key = dict(content.BY_KEY)
    blocks = list(content.CONTENT_BLOCKS)
    defaults, lists, schemas = dict(content.DEFAULTS), dict(content.LISTS), dict(content.SCHEMAS)
    for i, raw in enumerate(TEST_BLOCKS):
        b = content._normalise(dict(raw), 'cms_test')
        b['sort'] = 10000 + i
        blocks.append(b)
        by_key[b['key']] = b
        if b['type'] == 'list':
            lists[b['key']] = b['value']
            schemas[b['key']] = b['schema']
        else:
            defaults[b['key']] = b['value']
    monkeypatch.setattr(content, 'BY_KEY', by_key)
    monkeypatch.setattr(content, 'CONTENT_BLOCKS', blocks)
    monkeypatch.setattr(content, 'DEFAULTS', defaults)
    monkeypatch.setattr(content, 'LISTS', lists)
    monkeypatch.setattr(content, 'SCHEMAS', schemas)
    return [b['key'] for b in TEST_BLOCKS]


def _with_partials(app):
    """Until every layout partial exists, render a missing partial as empty (real files always win)."""
    from jinja2 import ChoiceLoader, FunctionLoader
    app.jinja_env.loader = ChoiceLoader([app.jinja_env.loader,
                                         FunctionLoader(lambda n: '' if n.startswith('partials/') else None)])
    return app


@pytest.fixture
def capp(make_app, test_blocks):
    app = _with_partials(make_app())
    add_fallback_templates(app)
    return app


@pytest.fixture
def ctx(capp):
    with capp.test_request_context('/'):
        yield capp


def uid(app):
    return admin_id(app)


# ------------------------------------------------------------------------- blocks
def test_text_block_saved_plain_and_shown_immediately(ctx):
    from app import cms_store, content_store, db
    before = content_store.get_blocks()['test_cms_text']
    assert before == 'Plain default'
    cms_store.save_block('test_cms_text', '  New\nheading\twith  spaces ', uid(ctx))
    assert content_store.get_blocks()['test_cms_text'] == 'New heading with spaces'   # cache invalidated
    row = db.get("SELECT updated_by, updated_at FROM content_blocks WHERE key = 'test_cms_text'")
    assert row['updated_by'] == uid(ctx) and row['updated_at']
    assert db.get("SELECT 1 AS x FROM audit_log WHERE action = 'content_updated' AND detail = 'test_cms_text'")


@pytest.mark.parametrize('payload', XSS)
def test_text_block_keeps_payload_as_text_and_escapes_on_output(ctx, payload):
    from flask import render_template_string
    from app import cms_store
    cms_store.save_block('test_cms_text', payload, uid(ctx))
    html = render_template_string('<h1>{{ blocks.test_cms_text }}</h1>')
    assert '<script' not in html and '<img' not in html and '<svg' not in html and '<iframe' not in html
    assert '&lt;' in html or 'javascript:alert(1)' in html


@pytest.mark.parametrize('payload', XSS)
def test_html_block_is_sanitised_on_save_and_on_output(ctx, payload):
    from flask import render_template_string
    from app import cms_store, db
    stored = cms_store.save_block('test_cms_html', '<p>ok</p>' + payload, uid(ctx))
    raw = db.scalar("SELECT value FROM content_blocks WHERE key = 'test_cms_html'")
    assert stored == raw
    for bad in ('<script', 'onerror', 'onload', 'href="javascript', '<iframe', '<svg'):
        assert bad not in raw.lower()
    out = render_template_string('{{ blocks.test_cms_html|rich }}')
    assert '<p>ok</p>' in out and 'onerror' not in out and '<script' not in out


def test_textarea_keeps_lines_drops_control_chars(ctx):
    from app import cms_store
    v = cms_store.save_block('test_cms_area', 'a\r\nb\x00\x07\n\n\n\nc', uid(ctx))
    assert v == 'a\nb\n\nc'


@pytest.mark.parametrize('bad', ['javascript:alert(1)', 'data:text/html,hi', '//evil.example/x', 'vbscript:x',
                                 'https://exa mple.com', '\\\\evil', 'ftp://x.example'])
def test_url_block_rejects_unsafe(ctx, bad):
    from app import cms_store
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('test_cms_url', bad, uid(ctx))


@pytest.mark.parametrize('good,stored', [('/calgames/2026', '/calgames/2026'), ('https://wrrf.org/x', 'https://wrrf.org/x'),
                                         ('mailto:info@wrrf.org', 'mailto:info@wrrf.org'), ('wrrf.org/merch', 'https://wrrf.org/merch'),
                                         ('', '')])
def test_url_block_accepts_safe(ctx, good, stored):
    from app import cms_store
    assert cms_store.save_block('test_cms_url', good, uid(ctx)) == stored


def test_email_blocks_validated(ctx):
    from app import cms_store
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('test_cms_email', 'not an email', uid(ctx))
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('test_cms_email', 'a@b.c?bcc=x@evil.example', uid(ctx))
    assert cms_store.save_block('test_cms_email', ' Info@WRRF.org ', uid(ctx)) == 'info@wrrf.org'


def test_primary_contact_email_cannot_be_blank(ctx):
    from app import cms_store, content
    if 'contact_email' not in content.BY_KEY:
        pytest.skip('contact_email not defined')
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('contact_email', '', uid(ctx))


def test_toggle_values(ctx):
    from app import cms_store, content_store
    assert cms_store.save_block('test_cms_toggle', '', uid(ctx)) == 'off'
    assert content_store.get_blocks()['test_cms_toggle'] == 'off'
    assert cms_store.save_block('test_cms_toggle', 'on', uid(ctx)) == 'on'
    assert cms_store.save_block('test_cms_toggle', '<script>', uid(ctx)) == 'off'


@pytest.mark.parametrize('bad', ['https://evil.example/x.png', 'javascript:alert(1)', '/media/../wrrf.db', '//evil/x.png',
                                 '/static/../../etc/passwd', '"><script>'])
def test_image_block_paths_validated(ctx, bad):
    from app import cms_store
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('test_cms_image', bad, uid(ctx))


def test_image_needs_alt_text(ctx):
    from app import cms_store
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.save_blocks({'test_cms_image': '/assets/img/x.png', 'test_cms_image_alt': ''}, uid(ctx))
    assert 'b.test_cms_image_alt' in exc.value.errors
    changed = cms_store.save_blocks({'test_cms_image': '/assets/img/x.png', 'test_cms_image_alt': 'A robot'}, uid(ctx))
    assert set(changed) == {'test_cms_image', 'test_cms_image_alt'}


def test_set_block_image_upload_and_reset_removes_file(ctx):
    import io
    from pathlib import Path
    from werkzeug.datastructures import FileStorage
    from app import cms_store, content_store, media
    f = FileStorage(io.BytesIO(png_bytes()), filename='x.png', content_type='image/png')
    saved = cms_store.set_block_image('test_cms_image', f, 'Purple square', uid(ctx))
    assert content_store.get_blocks()['test_cms_image'] == saved['url']
    assert content_store.get_blocks()['test_cms_image_alt'] == 'Purple square'
    path = Path(media.media_dir()) / saved['name']
    assert path.is_file()
    cms_store.reset_block('test_cms_image', uid(ctx))
    assert content_store.get_blocks()['test_cms_image'] == ''
    assert content_store.get_blocks()['test_cms_image_alt'] == ''
    assert not path.exists()


def test_save_blocks_is_all_or_nothing(ctx):
    from app import cms_store, content_store
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.save_blocks({'test_cms_text': 'Changed', 'test_cms_url': 'javascript:x'}, uid(ctx))
    assert 'b.test_cms_url' in exc.value.errors
    assert content_store.get_blocks()['test_cms_text'] == 'Plain default'


def test_save_blocks_skips_unchanged(ctx):
    from app import cms_store, db
    changed = cms_store.save_blocks({'test_cms_text': 'Plain default', 'test_cms_url': '/calgames'}, uid(ctx))
    assert changed == []
    assert db.scalar("SELECT updated_by FROM content_blocks WHERE key = 'test_cms_text'") is None


def test_unknown_block_rejected(ctx):
    from app import cms_store
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_block('no_such_block_key', 'x', uid(ctx))


def test_reset_block_marks_untouched(ctx):
    from app import cms_store, content_store, db
    cms_store.save_block('test_cms_text', 'Edited', uid(ctx))
    cms_store.reset_block('test_cms_text', uid(ctx))
    assert content_store.get_blocks()['test_cms_text'] == 'Plain default'
    assert db.scalar("SELECT updated_by FROM content_blocks WHERE key = 'test_cms_text'") is None
    assert db.get("SELECT 1 AS x FROM audit_log WHERE action = 'content_reset' AND detail = 'test_cms_text'")


# -------------------------------------------------------------------------- lists
def _list(ctx):
    from app import content_store
    return content_store.get_lists()['test_cms_list']


def test_list_save_validates_every_field(ctx):
    from app import cms_store
    rows = [{'title': XSS[0], 'body': 'x\r\ny', 'rich': '<p>a</p><script>bad()</script>', 'url': '/ok', 'image': '',
             'image_alt': '', 'shown': 'on'}]
    clean = cms_store.save_list('test_cms_list', rows, uid(ctx))
    assert clean[0]['title'] == XSS[0]            # text is stored as text (escaped on output)
    assert clean[0]['body'] == 'x\ny'
    assert '<script' not in clean[0]['rich']
    assert _list(ctx)[0]['title'] == XSS[0]
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.save_list('test_cms_list', [{'title': 't', 'url': 'javascript:alert(1)'}], uid(ctx))
    assert 'l.test_cms_list.0.url' in exc.value.errors
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_list('test_cms_list', [{'title': 't', 'image': 'https://evil.example/a.png'}], uid(ctx))
    with pytest.raises(cms_store.ValidationError):  # image without alt
        cms_store.save_list('test_cms_list', [{'title': 't', 'image': '/assets/img/a.png'}], uid(ctx))
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_list('test_cms_list', 'not a list', uid(ctx))
    with pytest.raises(cms_store.ValidationError):
        cms_store.save_list('test_cms_list', [{'title': str(i)} for i in range(101)], uid(ctx))


def test_list_unknown_fields_dropped_and_blank_rows_removed(ctx):
    from app import cms_store
    clean = cms_store.save_list('test_cms_list', [{'title': 'A', 'evil': '<script>'}, {'title': '', 'shown': 'on'}], uid(ctx))
    assert len(clean) == 1 and 'evil' not in clean[0]


def test_list_add_remove_move(ctx):
    from app import cms_store
    i = cms_store.list_add_row('test_cms_list', uid(ctx))
    assert i == 3 and len(_list(ctx)) == 4 and _list(ctx)[3]['title'] == ''
    assert cms_store.list_move_row('test_cms_list', 2, 'up', uid(ctx)) == 1
    assert [r['title'] for r in _list(ctx)][:3] == ['One', 'Three', 'Two']
    assert cms_store.list_move_row('test_cms_list', 0, 'up', uid(ctx)) == 0   # already first: no change
    cms_store.list_move_row('test_cms_list', 0, 'down', uid(ctx))
    assert [r['title'] for r in _list(ctx)][:3] == ['Three', 'One', 'Two']
    removed = cms_store.list_remove_row('test_cms_list', 0, uid(ctx))
    assert removed['title'] == 'Three'
    assert [r['title'] for r in _list(ctx)][:2] == ['One', 'Two']
    with pytest.raises(cms_store.ValidationError):
        cms_store.list_remove_row('test_cms_list', 99, uid(ctx))
    from app import db
    actions = {r['action'] for r in db.all("SELECT action FROM audit_log WHERE detail LIKE 'test_cms_list%'")}
    assert {'content_list_row_added', 'content_list_reordered', 'content_list_row_removed'} <= actions


def test_list_reset(ctx):
    from app import cms_store
    cms_store.save_list('test_cms_list', [{'title': 'Only'}], uid(ctx))
    assert len(_list(ctx)) == 1
    cms_store.reset_block('test_cms_list', uid(ctx))
    assert [r['title'] for r in _list(ctx)] == ['One', 'Two', 'Three']


def test_list_stored_as_json(ctx):
    from app import cms_store, db
    cms_store.save_list('test_cms_list', [{'title': 'Ünïcode'}], uid(ctx))
    raw = db.scalar("SELECT value FROM content_blocks WHERE key = 'test_cms_list'")
    assert json.loads(raw)[0]['title'] == 'Ünïcode'


def test_block_rows_report_editor_and_default(ctx):
    from app import cms_store
    cms_store.save_block('test_cms_text', 'Edited', uid(ctx))
    rows = {r['key']: r for r in cms_store.block_rows(page='CMS test')}
    assert rows['test_cms_text']['edited'] and rows['test_cms_text']['updated_by_name']
    assert not rows['test_cms_text']['is_default']
    assert rows['test_cms_url']['is_default'] and not rows['test_cms_url']['edited']
    assert [r['key'] for r in cms_store.block_rows(q='Test toggle')] == ['test_cms_toggle']


# -------------------------------------------------------------------- collections
def test_events_crud_and_validation(ctx):
    from app import cms_store, db
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.create_event({'title': '', 'starts_on': '2026-02-30', 'ends_on': '2026-01-01', 'url': 'javascript:x'}, uid(ctx))
    assert {'title', 'starts_on', 'url'} <= set(exc.value.errors)
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.create_event({'title': 'X', 'starts_on': '2026-05-02', 'ends_on': '2026-05-01'}, uid(ctx))
    assert 'ends_on' in exc.value.errors
    eid = cms_store.create_event({'title': 'CalGames 2027', 'kind': 'calgames', 'starts_on': '2027-10-15',
                                  'ends_on': '2027-10-17', 'date_label': '', 'url': '/calgames', 'featured': 'on'}, uid(ctx))
    ev = cms_store.get_event(eid)
    assert ev['date_label'] == 'October 15 to 17, 2027' and ev['featured'] == 1 and ev['kind'] == 'calgames'
    cms_store.update_event(eid, {'title': 'CalGames 2027', 'date_label': 'Oct 15 – 17', 'kind': 'nonsense'}, uid(ctx))
    ev = cms_store.get_event(eid)
    assert ev['date_label'] == 'Oct 15 to 17' and ev['kind'] == 'other' and ev['starts_on'] is None
    cms_store.delete_event(eid, uid(ctx))
    with pytest.raises(cms_store.NotFound):
        cms_store.get_event(eid)
    acts = [r['action'] for r in db.all("SELECT action FROM audit_log WHERE action LIKE 'event_%'")]
    assert acts.count('event_created') == 1 and 'event_updated' in acts and 'event_deleted' in acts


def test_people_crud_photo_lifecycle(ctx):
    import io
    from pathlib import Path
    from werkzeug.datastructures import FileStorage, MultiDict
    from app import cms_store, media
    with pytest.raises(cms_store.ValidationError):
        cms_store.create_person({'name': ' ', 'email': 'bad'}, MultiDict(), uid(ctx))
    files = MultiDict({'photo_file': FileStorage(io.BytesIO(png_bytes()), filename='me.png')})
    pid = cms_store.create_person({'name': 'Ada Lovelace', 'kind': 'lead', 'email': 'ADA@wrrf.org', 'active': 'on'}, files, uid(ctx))
    p = cms_store.get_person(pid)
    assert p['kind'] == 'lead' and p['email'] == 'ada@wrrf.org' and p['photo'].startswith('/media/')
    first = Path(media.media_dir()) / p['photo'].rsplit('/', 1)[1]
    assert first.is_file()
    files = MultiDict({'photo_file': FileStorage(io.BytesIO(png_bytes(color=(11, 110, 82))), filename='new.jpg')})
    cms_store.update_person(pid, {'name': 'Ada Lovelace', 'kind': 'lead', 'active': 'on'}, files, uid(ctx))
    assert not first.exists()                              # replaced photo removed
    second = Path(media.media_dir()) / cms_store.get_person(pid)['photo'].rsplit('/', 1)[1]
    cms_store.update_person(pid, {'name': 'Ada Lovelace', 'remove_photo': 'on'}, MultiDict(), uid(ctx))
    assert cms_store.get_person(pid)['photo'] is None and not second.exists()
    assert cms_store.get_person(pid)['active'] == 0       # unticked checkbox hides
    cms_store.delete_person(pid, uid(ctx))
    with pytest.raises(cms_store.NotFound):
        cms_store.delete_person(pid, uid(ctx))


def test_move_record_reorders_within_group(ctx):
    from werkzeug.datastructures import MultiDict
    from app import cms_store
    ids = [cms_store.create_person({'name': n, 'kind': 'intern', 'active': 'on'}, MultiDict(), uid(ctx)) for n in 'ABC']
    cms_store.move_record('people', ids[2], 'up', uid(ctx))
    assert [p['name'] for p in cms_store.list_people('intern') if p['name'] in 'ABC'] == ['A', 'C', 'B']
    cms_store.move_record('people', ids[0], 'down', uid(ctx))
    assert [p['name'] for p in cms_store.list_people('intern') if p['name'] in 'ABC'] == ['C', 'A', 'B']


def test_categories_and_documents(ctx):
    import io
    from pathlib import Path
    from werkzeug.datastructures import FileStorage, MultiDict
    from app import cms_store, media
    cid = cms_store.create_category({'name': 'Test Folder'}, uid(ctx))
    with pytest.raises(cms_store.ValidationError):
        cms_store.create_category({'name': 'test folder'}, uid(ctx))
    pdf = b'%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF'
    did = cms_store.create_document({'category_id': str(cid), 'visibility': 'public'},
                                    MultiDict({'file': FileStorage(io.BytesIO(pdf), filename='Team_Packet 2026.pdf')}), uid(ctx))
    d = cms_store.get_document(did)
    assert d['title'] == 'Team Packet 2026' and d['mime'] == 'application/pdf' and d['visibility'] == 'public'
    stored = Path(media.upload_dir()) / d['stored_name']
    assert stored.is_file() and d['stored_name'] != 'Team_Packet 2026.pdf'
    with pytest.raises(cms_store.ValidationError):
        cms_store.delete_category(cid, uid(ctx))            # not empty
    cms_store.update_document(did, {'title': 'Packet', 'original_name': 'packet-final', 'category_id': '', 'visibility': 'staff'},
                              MultiDict({'file': FileStorage(io.BytesIO(pdf + b' '), filename='v2.pdf')}), uid(ctx))
    d2 = cms_store.get_document(did)
    assert d2['original_name'] == 'v2.pdf' and not stored.exists() and d2['category_id'] is None
    cms_store.update_document(did, {'title': 'Packet', 'original_name': 'renamed'}, MultiDict(), uid(ctx))
    assert cms_store.get_document(did)['original_name'] == 'renamed.pdf'
    with pytest.raises(cms_store.ValidationError):
        cms_store.update_document(did, {'title': 'Packet', 'category_id': '9999'}, MultiDict(), uid(ctx))
    cms_store.delete_document(did, uid(ctx))
    assert not (Path(media.upload_dir()) / d2['stored_name']).exists()
    cms_store.delete_category(cid, uid(ctx))


def test_gallery_sponsors_pages_and_read_helpers(ctx):
    import io
    from werkzeug.datastructures import FileStorage, MultiDict
    from app import cms_store
    with pytest.raises(cms_store.ValidationError):  # alt text required
        cms_store.create_photo({'alt': ''}, MultiDict({'image_file': FileStorage(io.BytesIO(png_bytes()), filename='a.png')}), uid(ctx))
    with pytest.raises(cms_store.ValidationError):  # photo required
        cms_store.create_photo({'alt': 'x'}, MultiDict(), uid(ctx))
    ph = cms_store.create_photo({'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on', 'release_confirmed': 'on'},
                                MultiDict({'image_file': FileStorage(io.BytesIO(png_bytes()), filename='a.png')}), uid(ctx))
    cms_store.create_photo({'alt': 'Hidden one', 'section': 'calgames', 'active': '', 'release_confirmed': 'on'},
                           MultiDict({'image_file': FileStorage(io.BytesIO(png_bytes()), filename='b.png')}), uid(ctx))
    g = cms_store.get_gallery('calgames')
    assert [p['alt'] for p in g] == ['Robots on the field'] and g[0]['id'] == ph
    assert cms_store.get_gallery('conference') == []

    with pytest.raises(cms_store.ValidationError):
        cms_store.create_sponsor({'name': 'Acme', 'url': 'javascript:alert(1)'}, MultiDict(), uid(ctx))
    with pytest.raises(cms_store.ValidationError):
        cms_store.create_sponsor({'name': 'Acme', 'url': '/local'}, MultiDict(), uid(ctx))
    sid = cms_store.create_sponsor({'name': 'Acme Robotics', 'url': 'https://acme.example', 'active': 'on', 'section': 'calgames'},
                                   MultiDict(), uid(ctx))
    sp = cms_store.get_sponsors(section='calgames')
    assert sp[0]['name'] == 'Acme Robotics' and sp[0]['logo'] is None and sp[0]['logo_alt'] == 'Acme Robotics logo'
    assert cms_store.get_sponsors(kind='partner') == []
    cms_store.delete_sponsor(sid, uid(ctx))

    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.create_page({'title': 'Staff', 'slug': 'staff'}, MultiDict(), uid(ctx))
    assert 'slug' in exc.value.errors
    pid = cms_store.create_page({'title': 'Thank You, Sponsors!', 'body': '<h2>Hi</h2><script>x()</script><p onclick="x">t</p>',
                                 'published': 'on', 'show_in_footer': 'on'}, MultiDict(), uid(ctx))
    page = cms_store.get_page_by_id(pid)
    assert page['slug'] == 'thank-you-sponsors' and '<script' not in page['body'] and 'onclick' not in page['body']
    with pytest.raises(cms_store.ValidationError):
        cms_store.create_page({'title': 'Other', 'slug': 'thank-you-sponsors'}, MultiDict(), uid(ctx))
    draft = cms_store.create_page({'title': 'Draft page'}, MultiDict(), uid(ctx))
    assert [p['slug'] for p in cms_store.get_published_pages(footer_only=True)] == ['thank-you-sponsors']
    assert cms_store.get_page('draft-page') is None
    assert cms_store.get_page('draft-page', include_drafts=True)['id'] == draft
    assert cms_store.get_page('../etc') is None


def test_messages_flags(ctx):
    from app import cms_store, db
    db.run("INSERT INTO contact_messages (name, email, subject, message, created_at) VALUES ('A', 'a@x.test', 'Hi', 'Body', ?)",
           [db.now_iso()])
    mid = db.scalar('SELECT MAX(id) FROM contact_messages')
    assert cms_store.message_counts()['unread'] >= 1
    cms_store.set_message_flags(mid, uid(ctx), archived=True)
    m = cms_store.get_message(mid)
    assert m['is_archived'] == 1 and m['is_read'] == 1
    cms_store.set_message_flags(mid, uid(ctx), archived=False)
    assert cms_store.get_message(mid)['is_archived'] == 0
    rows, total = cms_store.list_messages('archived')
    assert all(r['is_archived'] for r in rows)
    cms_store.delete_message(mid, uid(ctx))
    assert db.get("SELECT 1 AS x FROM audit_log WHERE action = 'message_deleted'")
