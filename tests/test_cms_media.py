"""Upload abuse: wrong types, polyglots, SVG, oversized files, decompression bombs; the /media route."""
from __future__ import annotations

import io
import struct
import zlib

import pytest
from PIL import Image

from cms_support import admin_client, file, gif_animated, png_bytes, post, text


@pytest.fixture
def mapp(make_app):
    from test_cms_store import _with_partials
    return _with_partials(make_app(MAX_UPLOAD_MB='2'))


def _fs(data: bytes, name: str):
    from werkzeug.datastructures import FileStorage
    return FileStorage(io.BytesIO(data), filename=name)


def _save(app, data, name):
    from app import media
    with app.test_request_context('/'):
        return media.save_image(_fs(data, name))


def _bomb_png(w=50000, h=50000) -> bytes:
    """A tiny PNG whose header claims a huge image (classic decompression bomb)."""
    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0)
    raw = zlib.compress(b'\x00' * 1024)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', raw) + chunk(b'IEND', b'')


@pytest.mark.parametrize('fmt,ext,mime', [('PNG', '.png', 'image/png'), ('JPEG', '.jpg', 'image/jpeg'),
                                          ('WEBP', '.webp', 'image/webp'), ('GIF', '.gif', 'image/gif')])
def test_valid_images_reencoded_with_detected_extension(mapp, fmt, ext, mime):
    data = png_bytes(fmt=fmt)
    saved = _save(mapp, data, 'holiday.exe')        # the uploader's name and extension are ignored
    assert saved['name'].endswith(ext) and saved['mime'] == mime and len(saved['name']) == 32 + len(ext)
    c = mapp.test_client()
    r = c.get(saved['url'])
    assert r.status_code == 200 and r.mimetype == mime
    assert r.headers['X-Content-Type-Options'] == 'nosniff'
    assert 'max-age=31536000' in r.headers['Cache-Control'] and 'immutable' in r.headers['Cache-Control']
    assert "default-src 'none'" in r.headers.get('Content-Security-Policy', '')


def test_animated_gif_kept_animated(mapp):
    saved = _save(mapp, gif_animated(4), 'a.gif')
    with mapp.app_context():
        from app import media
        with Image.open(media.media_dir() / saved['name']) as img:
            assert getattr(img, 'n_frames', 1) == 4


def test_exif_and_metadata_stripped(mapp):
    img = Image.new('RGB', (30, 20), (85, 26, 115))
    exif = Image.Exif()
    exif[0x010F] = 'SecretCameraMaker'
    out = io.BytesIO()
    img.save(out, 'JPEG', exif=exif.tobytes(), comment=b'secret-comment')
    saved = _save(mapp, out.getvalue(), 'p.jpg')
    with mapp.app_context():
        from app import media
        raw = (media.media_dir() / saved['name']).read_bytes()
    assert b'SecretCameraMaker' not in raw and b'secret-comment' not in raw


@pytest.mark.parametrize('payload,name', [
    (b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 'logo.svg'),
    (b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"/>', 'logo.png'),
    (b'<!doctype html><html><script>alert(1)</script></html>', 'page.png'),
    (b'alert(document.cookie)', 'x.js'),
    (b'GIF89a/*' + b'\x00' * 10 + b'*/=alert(1)', 'poly.gif'),      # GIF/JS polyglot header with no image data
    (b'\x89PNG\r\n\x1a\n' + b'garbage' * 20, 'broken.png'),
    (b'', 'empty.png'),
    (b'%PDF-1.4 not an image', 'doc.jpg'),
    (b'BM' + b'\x00' * 60, 'bitmap.bmp'),
])
def test_bad_images_rejected(mapp, payload, name):
    from app import media
    with pytest.raises(media.MediaError):
        _save(mapp, payload, name)
    with mapp.app_context():
        assert not any(media.media_dir().iterdir())


def test_unsupported_real_image_format_rejected(mapp):
    from app import media
    out = io.BytesIO()
    Image.new('RGB', (10, 10)).save(out, 'BMP')
    with pytest.raises(media.MediaError):
        _save(mapp, out.getvalue(), 'x.png')
    out = io.BytesIO()
    Image.new('RGB', (10, 10)).save(out, 'TIFF')
    with pytest.raises(media.MediaError):
        _save(mapp, out.getvalue(), 'x.jpg')


def test_polyglot_payload_does_not_survive_reencoding(mapp):
    data = png_bytes() + b'<script>alert(1)</script><html>' + b'A' * 200
    saved = _save(mapp, data, 'poly.png')
    with mapp.app_context():
        from app import media
        raw = (media.media_dir() / saved['name']).read_bytes()
    assert b'<script>' not in raw and b'<html>' not in raw


def test_decompression_bomb_rejected(mapp):
    from app import media
    with pytest.raises(media.MediaError) as exc:
        _save(mapp, _bomb_png(), 'bomb.png')
    assert 'pixels' in str(exc.value) or 'readable' in str(exc.value)


def test_oversized_upload_rejected(mapp):
    from app import media
    big = png_bytes(10, 10) + b'\x00' * (3 * 1024 * 1024)
    with pytest.raises(media.MediaError) as exc:
        _save(mapp, big, 'big.png')
    assert 'too large' in str(exc.value)


def test_large_dimensions_are_downsized(mapp):
    saved = _save(mapp, png_bytes(3000, 1000, fmt='JPEG'), 'wide.jpg')
    assert max(saved['width'], saved['height']) <= 2400


def test_media_route_rejects_bad_names(mapp):
    c = mapp.test_client()
    for path in ('/media/../wrrf.db', '/media/wrrf.db', '/media/%2e%2e%2fwrrf.db', '/media/abc.png',
                 '/media/' + 'a' * 32 + '.svg', '/media/' + 'a' * 32 + '.png'):
        assert c.get(path).status_code == 404


def test_media_delete_only_when_unused(mapp):
    from app import db, media
    saved = _save(mapp, png_bytes(), 'a.png')
    with mapp.test_request_context('/'):
        db.run("INSERT INTO people (kind, name, photo, sort, active, is_lead) VALUES ('board', 'X', ?, 0, 1, 0)", [saved['url']])
        assert media.delete_media(saved['url']) is False
        assert (media.media_dir() / saved['name']).is_file()
        db.run('DELETE FROM people WHERE photo = ?', [saved['url']])
        assert media.delete_media(saved['url']) is True
        assert not (media.media_dir() / saved['name']).exists()
        assert media.delete_media('/assets/img/logo.png') is False      # never touches site assets
        assert media.delete_media('/media/../wrrf.db') is False


# ------------------------------------------------------------------------- documents
@pytest.mark.parametrize('data,name', [
    (b'<html><script>alert(1)</script></html>', 'notes.html'),
    (b'MZ\x90\x00binary', 'setup.exe'),
    (b'<svg xmlns="http://www.w3.org/2000/svg"/>', 'logo.svg'),
    (b'not a pdf at all', 'fake.pdf'),
    (b'plain text <script>alert(1)</script>', 'readme.txt'),
    (b'col1,col2\n\x00\x01', 'data.csv'),
    (b'PK\x03\x04' + b'\x00' * 30, 'archive.js'),
    (b'', 'empty.pdf'),
    (png_bytes() + b'<html><script>x</script>', 'picture.php'),
])
def test_bad_documents_rejected(mapp, data, name):
    from app import media
    with mapp.test_request_context('/'):
        with pytest.raises(media.MediaError):
            media.save_document_file(_fs(data, name))
        assert not any(media.upload_dir().iterdir())


def test_good_documents_accepted_with_random_names(mapp):
    from app import media
    with mapp.test_request_context('/'):
        pdf = media.save_document_file(_fs(b'%PDF-1.7\n...', '../../evil/Board Minutes.PDF'))
        assert pdf['original_name'] == 'Board Minutes.PDF' and pdf['stored_name'].endswith('.pdf')
        assert '/' not in pdf['stored_name'] and len(pdf['stored_name']) == 36
        csv = media.save_document_file(_fs(b'year,venue\n2026,Woodside\n', 'archive.csv'))
        assert csv['mime'] == 'text/csv'
        img = media.save_document_file(_fs(png_bytes() + b'<html>trailing', 'photo.png'))
        stored = (media.upload_dir() / img['stored_name']).read_bytes()
        assert b'<html>' not in stored          # images in the library are re-encoded too


def test_staff_upload_too_large_redirects_back_with_message(mapp):
    c = admin_client(mapp)
    big = b'%PDF-1.4' + b'0' * (4 * 1024 * 1024)
    r = post(c, '/staff/documents', {'title': 'Big'}, {'file': file(big, 'big.pdf')}, page='/staff/documents')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff/documents')
    page = text(c.get('/staff/documents'))
    assert 'too large' in page
