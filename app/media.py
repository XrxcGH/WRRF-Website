"""Uploaded images (media) and staff documents: validation, storage and the /media route.

Images
    save_image(file, alt='', purpose='', user_id=None) -> dict   (raises MediaError with a staff-facing message)
    delete_media(path)                                            unlinks /media/<name> when nothing uses it
    media_url(name) -> '/media/<name>'

    Every image is decoded with Pillow (JPEG, PNG, WebP, GIF only), checked against a pixel budget
    (decompression bombs), re-encoded from its pixels (so metadata, trailing data and polyglot
    payloads are dropped), resized to at most MAX_EDGE px on the long side, and written under a
    random name whose extension comes from the detected format, never from the uploader.
    SVG, HTML and anything Pillow cannot decode is refused.

Documents
    save_document_file(file) -> dict(stored_name, original_name, mime, size)
    Extension allowlist plus a signature check per type; stored under a random name in
    DATA_DIR/uploads and served only through the download route.

Route
    GET /media/<name>  image bytes with X-Content-Type-Options: nosniff and a one-year immutable cache. A gallery
                       photo is cached for one hour, because staff can hide it; a hidden one is 404 to visitors.
"""
from __future__ import annotations

import io
import os
import re
import secrets
import sqlite3
import unicodedata
import warnings
from pathlib import Path

from flask import Blueprint, abort, current_app, send_from_directory
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from . import db
from .security import current_user

bp = Blueprint('media', __name__)

# Decoded-pixel budget. Pillow raises DecompressionBombError at 2x its MAX_IMAGE_PIXELS; we refuse
# anything over our own limit before decoding the pixels.
MAX_PIXELS = 40_000_000          # e.g. 8000 x 5000
MAX_EDGE = 2400                  # long side after re-encoding
MAX_GIF_FRAMES = 200
# Every frame of an animated GIF is decoded, converted and resized, so the budget covers all frames together:
# a small, highly compressible GIF of many huge frames would otherwise hold a server thread for a minute.
MAX_ANIMATION_PIXELS = 100_000_000   # e.g. 200 frames of 700 x 700, or 4 frames of 5000 x 5000
IMAGE_CAP_MB = 15               # never more than this for one image, whatever MAX_UPLOAD_MB says

FORMATS = {                      # Pillow format -> (mime, extension)
    'JPEG': ('image/jpeg', '.jpg'),
    'PNG': ('image/png', '.png'),
    'WEBP': ('image/webp', '.webp'),
    'GIF': ('image/gif', '.gif'),
}
EXT_MIME = {ext: mime for mime, ext in FORMATS.values()}
NAME_RE = re.compile(r'^[0-9a-f]{32}\.(?:jpg|png|webp|gif)$')

# Documents: extension -> (mime, signature check)
_OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_ZIP = (b'PK\x03\x04', b'PK\x05\x06')
DOC_TYPES = {
    '.pdf': ('application/pdf', lambda h: h.startswith(b'%PDF-')),
    '.doc': ('application/msword', lambda h: h.startswith(_OLE)),
    '.xls': ('application/vnd.ms-excel', lambda h: h.startswith(_OLE)),
    '.ppt': ('application/vnd.ms-powerpoint', lambda h: h.startswith(_OLE)),
    '.docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', lambda h: h.startswith(_ZIP)),
    '.xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', lambda h: h.startswith(_ZIP)),
    '.pptx': ('application/vnd.openxmlformats-officedocument.presentationml.presentation', lambda h: h.startswith(_ZIP)),
    '.odt': ('application/vnd.oasis.opendocument.text', lambda h: h.startswith(_ZIP)),
    '.ods': ('application/vnd.oasis.opendocument.spreadsheet', lambda h: h.startswith(_ZIP)),
    '.odp': ('application/vnd.oasis.opendocument.presentation', lambda h: h.startswith(_ZIP)),
    '.zip': ('application/zip', lambda h: h.startswith(_ZIP)),
    '.csv': ('text/csv', None),
    '.txt': ('text/plain', None),
    '.rtf': ('application/rtf', lambda h: h.startswith(b'{\\rtf')),
    '.jpg': ('image/jpeg', lambda h: h.startswith(b'\xff\xd8\xff')),
    '.jpeg': ('image/jpeg', lambda h: h.startswith(b'\xff\xd8\xff')),
    '.png': ('image/png', lambda h: h.startswith(b'\x89PNG\r\n\x1a\n')),
    '.webp': ('image/webp', lambda h: h[:4] == b'RIFF' and h[8:12] == b'WEBP'),
    '.gif': ('image/gif', lambda h: h[:6] in (b'GIF87a', b'GIF89a')),
}
DOC_EXTENSIONS = sorted(DOC_TYPES)
_MARKUP_RE = re.compile(rb'<\s*(?:!doctype|html|head|body|script|svg|iframe|object|embed|meta|link|style|img|a\s)', re.I)


class MediaError(ValueError):
    """A staff-facing reason the upload was refused."""


# ------------------------------------------------------------------------------ paths
def _config_path(key: str, sub: str) -> Path:
    value = current_app.config.get(key)
    if value:
        return Path(value)
    data_dir = current_app.config.get('DATA_DIR')
    if data_dir:
        return Path(data_dir) / sub
    return Path(current_app.config['DB_PATH']).parent / sub


def media_dir() -> Path:
    path = _config_path('MEDIA_DIR', 'media')
    path.mkdir(parents=True, exist_ok=True)
    return path


def upload_dir() -> Path:
    path = _config_path('UPLOAD_DIR', 'uploads')
    path.mkdir(parents=True, exist_ok=True)
    return path


def max_upload_bytes() -> int:
    mb = current_app.config.get('MAX_UPLOAD_MB')
    if not mb:
        settings = current_app.config.get('WRRF_SETTINGS') or current_app.config.get('SETTINGS')
        mb = getattr(settings, 'max_upload_mb', None) if settings is not None else None
    try:
        mb = int(mb or 25)
    except (TypeError, ValueError):
        mb = 25
    return max(1, mb) * 1024 * 1024


def max_image_bytes() -> int:
    return min(max_upload_bytes(), IMAGE_CAP_MB * 1024 * 1024)


def limits_text() -> dict:
    """Human-readable limits for form hints."""
    return {'image_mb': max_image_bytes() // (1024 * 1024), 'document_mb': max_upload_bytes() // (1024 * 1024),
            'image_types': 'JPG, PNG, WebP, or GIF', 'document_types': ', '.join(e.lstrip('.').upper() for e in DOC_EXTENSIONS)}


def media_url(name: str) -> str:
    return '/media/' + name


def _read_capped(file, cap: int) -> bytes:
    stream = getattr(file, 'stream', file)
    data = stream.read(cap + 1)
    if len(data) > cap:
        raise MediaError(f'That file is too large. The limit is {cap // (1024 * 1024)} MB.')
    return data


def has_file(file) -> bool:
    return bool(file is not None and getattr(file, 'filename', ''))


def display_name(name: str, limit: int = 120) -> str:
    """The uploader's file name, made safe for display and Content-Disposition (never used as a path)."""
    name = unicodedata.normalize('NFC', str(name or ''))
    name = name.replace('\\', '/').rsplit('/', 1)[-1]
    name = re.sub(r'[\x00-\x1f\x7f"<>|:*?]', '', name).strip(' .')
    if len(name) > limit:
        stem, dot, ext = name.rpartition('.')
        name = (stem[: limit - len(ext) - 1] + '.' + ext) if dot and len(ext) <= 8 else name[:limit]
    return name or 'file'


# ----------------------------------------------------------------------------- images
def _decode(data: bytes) -> Image.Image:
    head = data[:512].lstrip(b' \t\r\n\x00\xef\xbb\xbf')
    if head[:1] == b'<' or _MARKUP_RE.match(head):
        raise MediaError('SVG and web-page files cannot be uploaded as images. Use a JPG, PNG, WebP, or GIF.')
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        try:
            probe = Image.open(io.BytesIO(data))
            fmt = probe.format
            if fmt not in FORMATS:
                raise MediaError('That image type is not supported. Use a JPG, PNG, WebP, or GIF.')
            w, h = probe.size
            if w < 1 or h < 1 or w * h > MAX_PIXELS:
                raise MediaError(f'That image is too large in pixels ({w} x {h}). Keep it under 40 megapixels.')
            if fmt == 'GIF':
                frames = int(getattr(probe, 'n_frames', 1) or 1)   # reads frame headers only, decodes nothing
                if frames > MAX_GIF_FRAMES:
                    raise MediaError(f'That GIF has {frames} frames. Use one with at most {MAX_GIF_FRAMES} frames.')
                if frames * w * h > MAX_ANIMATION_PIXELS:
                    raise MediaError(f'That animated GIF is too large ({frames} frames of {w} x {h}). Make the '
                                     'frames smaller or use fewer of them, or upload a still JPG or PNG.')
                probe = Image.open(io.BytesIO(data))   # n_frames moved the file position; verify from the start
            probe.verify()
            img = Image.open(io.BytesIO(data))
            img.load()
        except MediaError:
            raise
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise MediaError('That image is too large in pixels. Keep it under 40 megapixels.')
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, EOFError):
            raise MediaError('That file is not a readable image. Use a JPG, PNG, WebP, or GIF.')
    return img


KEEP_INFO = ('transparency', 'duration', 'loop', 'background')


def _strip_info(img: Image.Image) -> Image.Image:
    """Drop metadata (EXIF, comments, ICC, XMP, text chunks) so the encoder cannot copy it across."""
    img.info = {k: v for k, v in img.info.items() if k in KEEP_INFO}
    return img


def _fit(img: Image.Image) -> Image.Image:
    if max(img.size) > MAX_EDGE:
        img = img.copy()
        img.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    return img


def _encode(img: Image.Image, fmt: str) -> bytes:
    out = io.BytesIO()
    if fmt == 'GIF':
        frames = []
        durations = []
        for i, frame in enumerate(ImageSequence.Iterator(img)):
            if i >= MAX_GIF_FRAMES:
                break
            f = _fit(_strip_info(frame.convert('RGBA')))
            frames.append(_strip_info(f.convert('P', palette=Image.Palette.ADAPTIVE)))
            durations.append(frame.info.get('duration', 100))
        if not frames:
            raise MediaError('That GIF has no frames.')
        if len(frames) == 1:
            frames[0].save(out, 'GIF', optimize=True)
        else:
            frames[0].save(out, 'GIF', save_all=True, append_images=frames[1:], loop=0,
                           duration=durations, optimize=False, disposal=2)
        return out.getvalue()
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass
    img = _strip_info(_fit(img))
    if fmt == 'JPEG':
        if img.mode not in ('RGB', 'L'):
            if img.mode in ('RGBA', 'LA', 'P'):
                rgba = img.convert('RGBA')
                bg = Image.new('RGB', rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.getchannel('A'))
                img = bg
            else:
                img = img.convert('RGB')
        img.save(out, 'JPEG', quality=85, optimize=True, progressive=True)
    elif fmt == 'PNG':
        if img.mode not in ('RGB', 'RGBA', 'L', 'LA', 'P'):
            img = img.convert('RGBA')
        img.save(out, 'PNG', optimize=True)
    else:  # WEBP
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGBA' if 'A' in img.getbands() or img.mode == 'P' else 'RGB')
        img.save(out, 'WEBP', quality=85, method=4)
    return out.getvalue()


def process_image(data: bytes) -> tuple[bytes, str, int, int]:
    """Validate and re-encode raw bytes. Returns (bytes, pillow_format, width, height)."""
    if not data:
        raise MediaError('The file is empty.')
    img = _decode(data)
    fmt = img.format
    encoded = _encode(img, fmt)
    with Image.open(io.BytesIO(encoded)) as check:
        w, h = check.size
    return encoded, fmt, w, h


def _write_atomic(folder: Path, name: str, data: bytes) -> Path:
    path = folder / name
    tmp = folder / (name + '.part')
    with open(tmp, 'wb') as fh:
        fh.write(data)
    os.replace(tmp, path)
    return path


def save_image(file, alt: str = '', purpose: str = '', user_id: int | None = None) -> dict:
    """Validate, re-encode and store an uploaded image. Returns the media row (with 'url')."""
    if not has_file(file):
        raise MediaError('Choose an image to upload.')
    data = _read_capped(file, max_image_bytes())
    encoded, fmt, w, h = process_image(data)
    mime, ext = FORMATS[fmt]
    name = secrets.token_hex(16) + ext
    _write_atomic(media_dir(), name, encoded)
    alt = ' '.join(str(alt or '').split())[:300]
    cur = db.run('INSERT INTO media (name, original_name, mime, width, height, size, alt, purpose, uploaded_by, created_at) '
                 'VALUES (?,?,?,?,?,?,?,?,?,?)',
                 [name, display_name(getattr(file, 'filename', '')), mime, w, h, len(encoded), alt,
                  (purpose or '')[:60], user_id, db.now_iso()])
    return {'id': cur.lastrowid, 'name': name, 'url': media_url(name), 'mime': mime, 'width': w, 'height': h,
            'size': len(encoded), 'alt': alt}


def name_from_path(path: str | None) -> str | None:
    if not path or not isinstance(path, str) or not path.startswith('/media/'):
        return None
    name = path[len('/media/'):]
    return name if NAME_RE.match(name) else None


def media_in_use(path: str) -> bool:
    """True when any record still points at this /media path."""
    checks = [
        ('SELECT 1 AS x FROM people WHERE photo = ? LIMIT 1', [path]),
        ('SELECT 1 AS x FROM gallery_photos WHERE image = ? LIMIT 1', [path]),
        ('SELECT 1 AS x FROM sponsors WHERE logo = ? LIMIT 1', [path]),
        ('SELECT 1 AS x FROM pages WHERE hero_image = ? OR instr(body, ?) > 0 LIMIT 1', [path, path]),
        ('SELECT 1 AS x FROM content_blocks WHERE instr(value, ?) > 0 LIMIT 1', [path]),
    ]
    for sql, params in checks:
        try:
            if db.get(sql, params):
                return True
        except sqlite3.OperationalError as exc:
            if 'no such table' in str(exc).lower():
                continue          # an older database without this part of the site: nothing there can use the image
            current_app.logger.exception('could not check whether %s is still used; keeping it', path)
            return True
        except Exception:         # never delete a file on a check that did not finish
            current_app.logger.exception('could not check whether %s is still used; keeping it', path)
            return True
    return False


def delete_media(path: str | None, force: bool = False) -> bool:
    """Remove an uploaded image file and its row when no record still uses it."""
    name = name_from_path(path)
    if not name:
        return False
    if not force and media_in_use(path):
        return False
    try:
        (media_dir() / name).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        current_app.logger.warning('could not delete media file %s', name)
        return False
    db.run('DELETE FROM media WHERE name = ?', [name])
    return True


# -------------------------------------------------------------------------- documents
def save_document_file(file) -> dict:
    """Validate and store a document upload. Returns dict(stored_name, original_name, mime, size)."""
    if not has_file(file):
        raise MediaError('Choose a file to upload.')
    original = display_name(file.filename)
    ext = os.path.splitext(original)[1].lower()
    if ext not in DOC_TYPES:
        raise MediaError('That file type is not allowed. Use one of: ' + limits_text()['document_types'] + '.')
    data = _read_capped(file, max_upload_bytes())
    if not data:
        raise MediaError('The file is empty.')
    mime, check = DOC_TYPES[ext]
    if check is not None and not check(data[:16]):
        raise MediaError(f'That file does not look like a real {ext.lstrip(".").upper()} file.')
    if check is None:  # plain text: no binary, no markup a browser might render
        if b'\x00' in data[:65536] or _MARKUP_RE.search(data[:65536]):
            raise MediaError('That text file contains markup or binary data, so it was not accepted.')
    if mime.startswith('image/'):
        # Store the re-encoded pixels, not the upload: drops metadata and anything appended to the file.
        data, fmt, _w, _h = process_image(data)
        mime, ext = FORMATS[fmt]
        stem = os.path.splitext(original)[0]
        original = display_name(stem + ext)
    stored = secrets.token_hex(16) + ext
    _write_atomic(upload_dir(), stored, data)
    return {'stored_name': stored, 'original_name': original, 'mime': mime, 'size': len(data)}


def delete_document_file(stored_name: str | None) -> None:
    if not stored_name or not re.match(r'^[0-9a-f]{32}(\.[a-z0-9]{1,5})?$', stored_name):
        return
    try:
        (upload_dir() / stored_name).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        current_app.logger.warning('could not delete upload %s', stored_name)


# ------------------------------------------------------------------------------ route
def _on_a_page(path: str) -> bool:
    """True when staff also placed this picture on a page (a picture block or a published custom page), so hiding
    it in Photos does not break that page."""
    return bool(db.get('SELECT 1 AS x FROM content_blocks WHERE instr(value, ?) > 0 LIMIT 1', [path])
                or db.get('SELECT 1 AS x FROM pages WHERE published = 1 AND (hero_image = ? OR instr(body, ?) > 0) '
                          'LIMIT 1', [path, path]))


@bp.route('/media/<name>')
def serve_media(name: str):
    if not NAME_RE.match(name or ''):
        abort(404)
    folder = media_dir()
    if not (folder / name).is_file():
        abort(404)
    ext = name[name.rfind('.'):]
    path = media_url(name)
    photos = db.all('SELECT active FROM gallery_photos WHERE image = ?', [path])
    hidden = bool(photos) and not any(p['active'] for p in photos) and not _on_a_page(path)
    if hidden and not current_user():
        abort(404)
    max_age = 3600 if photos else 31536000
    resp = send_from_directory(folder, name, mimetype=EXT_MIME[ext], max_age=max_age, conditional=True)
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Cache-Control'] = ('private, no-store' if hidden else
                                     f'public, max-age={max_age}' + ('' if photos else ', immutable'))
    resp.headers['Content-Disposition'] = 'inline'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    return resp
