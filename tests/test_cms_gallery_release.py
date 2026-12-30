"""Media release confirmation on gallery uploads and the public removal-request link (owner item #7).

WRRF's Media Consent and Opt-Out Procedure (SOP-007): no consent on file means no photo; anyone may ask WRRF to remove
a photo of themselves or their child. The upload form requires a "media release confirmed" box, the confirmation is
stored with the photo and written to the activity log, and every public gallery band links to the Contact form with
the "Media or photo removal" topic picked. No removal time shows until the Board sets one.
"""
from __future__ import annotations

from cms_support import admin_client, file, png_bytes, post, text


def _photo(app, alt):
    from app import db
    with app.app_context():
        return db.get('SELECT * FROM gallery_photos WHERE alt = ?', [alt])


def test_upload_requires_the_release_box(app):
    ac = admin_client(app)
    page = text(ac.get('/staff/photos'))
    assert 'name="release_confirmed"' in page and 'No consent on file means no photo.' in page
    assert 'opt-out marker' in page and 'Approved for Publication' in page
    r = post(ac, '/staff/photos', {'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on'},
             {'image_file': file(png_bytes(), 'a.png')}, page='/staff/photos')
    assert r.status_code == 400 and 'Confirm the media release first' in text(r)
    assert _photo(app, 'Robots on the field') is None


def test_confirmation_is_stored_and_audited(app):
    from app import db
    ac = admin_client(app)
    r = post(ac, '/staff/photos', {'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on',
                                   'release_confirmed': 'on'}, {'image_file': file(png_bytes(), 'a.png')},
             page='/staff/photos')
    assert r.status_code == 302
    ph = _photo(app, 'Robots on the field')
    assert ph['release_confirmed_at'] and ph['release_confirmed_by']
    with app.app_context():
        assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'photo_release_confirmed'") == 1
    page = text(ac.get('/staff/photos'))
    assert 'Confirmed by' in page and 'Release Not Recorded' not in page
    assert 'Confirmed a media release' in text(ac.get('/staff/activity'))


def test_replacing_a_photo_needs_a_new_confirmation_but_a_text_edit_does_not(app):
    ac = admin_client(app)
    post(ac, '/staff/photos', {'alt': 'Pit area', 'section': 'general', 'active': 'on', 'release_confirmed': 'on'},
         {'image_file': file(png_bytes(), 'a.png')}, page='/staff/photos')
    ph = _photo(app, 'Pit area')
    r = post(ac, f'/staff/photos/{ph["id"]}', {'alt': 'Pit area at CalGames', 'section': 'general', 'active': 'on'},
             page='/staff/photos')
    assert r.status_code == 302 and _photo(app, 'Pit area at CalGames')['release_confirmed_at'] == ph['release_confirmed_at']
    r = post(ac, f'/staff/photos/{ph["id"]}', {'alt': 'Pit area at CalGames', 'section': 'general', 'active': 'on'},
             {'image_file': file(png_bytes(50, 40), 'b.png')}, page='/staff/photos')
    assert r.status_code == 400 and 'A new photo needs a new confirmation.' in text(r)


def test_older_photos_without_a_record_are_flagged_to_staff(app):
    from app import db
    with app.app_context():
        db.run("INSERT INTO gallery_photos (image, alt, section, sort, active, created_at) "
               "VALUES ('/assets/img/og/og-wrrf.png', 'Old photo', 'general', 0, 1, ?)", [db.now_iso()])
    page = text(admin_client(app).get('/staff/photos'))
    assert 'Release Not Recorded' in page and 'added before the check existed' in page


def _home_photo(app):
    from app import cms_store, db
    with app.app_context():
        db.run("INSERT INTO gallery_photos (image, alt, caption, section, sort, active, created_at, release_confirmed_at) "
               "VALUES ('/assets/img/og/og-wrrf.png', 'Teams at CalGames', '', 'general', 0, 1, ?, ?)",
               [db.now_iso(), db.now_iso()])
        cms_store.save_block('home_gallery_show', 'on', None)


def test_public_gallery_links_to_the_removal_request(app):
    from app import content
    _home_photo(app)
    html = app.test_client().get('/').get_data(as_text=True)
    assert 'id="photos"' in html
    band = html.split('id="photos"', 1)[1].split('</section>', 1)[0]
    assert 'class="caption text-center gallery-removal"' in band
    assert 'href="/contact?topic=photos#message"' in band and content.DEFAULTS['gallery_removal_link'] in band
    assert 'business days' not in band, 'no turnaround figure until the Board sets one'
    from app import cms_store
    with app.app_context():
        cms_store.save_block('gallery_removal_promise', 'We remove photos within 2 business days.', None)
    band = app.test_client().get('/').get_data(as_text=True).split('id="photos"', 1)[1].split('</section>', 1)[0]
    assert 'We remove photos within 2 business days.' in band


def test_removal_topic_exists_and_is_preselected():
    from app import content
    topics = {t['key']: t for t in content.LISTS['contact_form_topics']}
    assert topics['photos']['label'] == 'Media or photo removal'
    assert content.DEFAULTS['gallery_removal_promise'] == ''


def test_contact_form_preselects_the_removal_topic(client):
    html = client.get('/contact?topic=photos').get_data(as_text=True)
    assert 'id="topic-photos" value="Media or photo removal" checked' in html


def test_every_gallery_band_includes_the_removal_line():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / 'app' / 'templates' / 'pages'
    for name in ('home.html', 'calgames-year.html', 'conference-2025.html'):
        assert '{% include "partials/gallery-removal.html" %}' in (root / name).read_text(encoding='utf-8'), name
