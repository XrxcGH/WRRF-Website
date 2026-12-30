"""HTML sanitising and URL validation for staff-edited content.

    clean_html(html)        -> str   strict allowlist (nh3); safe to mark as Markup
    render_markdown(text)   -> str   Markdown -> clean HTML
    safe_url(value)         -> str   http(s)/mailto/tel or site-relative; '' when unsafe
    safe_media_path(value)  -> str   /media/<name> or /assets/<path>; '' when unsafe
    safe_redirect_target(value, default) -> str   a same-site path for ?next= style redirects
    brand_markup(html)      -> str   safe HTML with every upper-case FIRST in text wrapped in <em> (brand rule)
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

import markdown as _markdown
import nh3

ALLOWED_TAGS = {
    'p', 'br', 'hr', 'strong', 'b', 'em', 'i', 'u', 's', 'small', 'sub', 'sup', 'mark', 'abbr', 'cite', 'q',
    'a', 'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'h2', 'h3', 'h4', 'h5', 'blockquote', 'span', 'div', 'code', 'pre',
    'table', 'thead', 'tbody', 'tr', 'th', 'td', 'caption', 'figure', 'figcaption', 'img',
}
ALLOWED_ATTRIBUTES = {
    '*': {'class', 'title'},
    'a': {'href', 'target'},
    'img': {'src', 'alt', 'width', 'height', 'loading'},
    'abbr': {'title'},
    'th': {'scope', 'colspan', 'rowspan'},
    'td': {'colspan', 'rowspan'},
    'ol': {'start'},
}
URL_SCHEMES = {'http', 'https', 'mailto', 'tel'}
CLASS_RE = re.compile(r'^[a-z][a-z0-9-]{0,40}$')
_CONTROL_RE = re.compile(r'[\x00-\x1f\x7f\s]')
MEDIA_RE = re.compile(r'^/(?:media|assets)/[A-Za-z0-9][A-Za-z0-9._/-]{0,200}$')


def _attribute_filter(tag: str, attr: str, value: str):
    if attr == 'class':
        classes = [c for c in value.split() if CLASS_RE.match(c)]
        return ' '.join(classes[:6]) or None
    if attr == 'href':
        return safe_url(value) or None
    if attr == 'src':
        return safe_media_path(value) or None
    if attr == 'target':
        return '_blank' if value == '_blank' else None
    if attr in ('width', 'height', 'colspan', 'rowspan', 'start'):
        return value if value.isdigit() and len(value) <= 4 else None
    if attr == 'loading':
        return value if value in ('lazy', 'eager') else None
    if attr == 'scope':
        return value if value in ('row', 'col') else None
    return value


def clean_html(value) -> str:
    """Sanitise staff HTML with a strict allowlist. Scripts, styles, handlers and unsafe URLs are removed."""
    if value is None:
        return ''
    text = str(value)
    if not text.strip():
        return ''
    return nh3.clean(
        text,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        attribute_filter=_attribute_filter,
        link_rel='noopener noreferrer',
        strip_comments=True,
        clean_content_tags={'script', 'style'},
    )


def render_markdown(text) -> str:
    if not text:
        return ''
    html = _markdown.markdown(str(text), extensions=['sane_lists'], output_format='html')
    return clean_html(html)


def safe_url(value, allow_relative: bool = True) -> str:
    """Return the trimmed URL when it is safe to put in an href, otherwise ''.

    Allowed: http://, https://, mailto:, tel:, and (when allow_relative) site-relative paths
    starting with a single '/', '#fragment' or '?query'. Protocol-relative '//host', backslash
    tricks, control characters, embedded whitespace and javascript:/data: are rejected.
    """
    if value is None:
        return ''
    v = str(value).strip()
    if not v or len(v) > 2048 or _CONTROL_RE.search(v):
        return ''
    if '\\' in v:
        return ''
    if v.startswith(('/', '#', '?')):
        if not allow_relative or v.startswith('//'):
            return ''
        return v
    try:
        parts = urlsplit(v)
    except ValueError:
        return ''
    scheme = parts.scheme.lower()
    if scheme not in URL_SCHEMES:
        return ''
    if scheme in ('http', 'https'):
        host = parts.hostname or ''
        if not host or not re.match(r'^[a-z0-9.-]+$', host) or host.startswith('.') or '..' in host:
            return ''
        try:
            parts.port  # raises on a malformed port
        except ValueError:
            return ''
    elif scheme == 'mailto':
        if not re.match(r'^mailto:[^@\s<>"]+@[^@\s<>"]+\.[^@\s<>"]+$', v, re.I):
            return ''
    elif scheme == 'tel':
        if not re.match(r'^tel:\+?[0-9().\- ]{3,30}$', v, re.I):
            return ''
    return v


def safe_https_url(value) -> str:
    """Like safe_url but only absolute https URLs."""
    v = safe_url(value, allow_relative=False)
    return v if v.lower().startswith('https://') else ''


def safe_media_path(value) -> str:
    """Return a site-relative image path under /media/ or /assets/, otherwise ''."""
    if value is None:
        return ''
    v = str(value).strip()
    if not v or '..' in v or '//' in v or not MEDIA_RE.match(v):
        return ''
    return v


def safe_redirect_target(value, default: str = '/') -> str:
    """A local path for post-login style redirects; anything else becomes `default`."""
    v = (value or '').strip() if isinstance(value, str) else ''
    if not v.startswith('/') or v.startswith('//') or '\\' in v or _CONTROL_RE.search(v) or len(v) > 500:
        return default
    return v


_FIRST_RE = re.compile(r'\bFIRST\b')
_TAG_RE = re.compile(r'(<[^>]*>)')
_ITALIC_TAG_RE = re.compile(r'<(/?)(em|i)\b', re.I)


def brand_markup(html: str) -> str:
    """Brand rule: the word FIRST is always italic. Wraps every whole-word, upper-case FIRST in the text
    of an HTML fragment in <em>, leaving tags and attributes alone and skipping text already inside
    <em> or <i>. The input must already be safe HTML (escaped text or sanitised markup)."""
    if 'FIRST' not in html:
        return html
    out, depth = [], 0
    for part in _TAG_RE.split(html):
        if part.startswith('<'):
            m = _ITALIC_TAG_RE.match(part)
            if m:
                depth = max(0, depth + (-1 if m.group(1) else 1))
            out.append(part)
        elif depth == 0 and 'FIRST' in part:
            out.append(_FIRST_RE.sub('<em>FIRST</em>', part))
        else:
            out.append(part)
    return ''.join(out)


_DASHES = '‒–—―'   # figure dash, en dash, em dash, horizontal bar
_DASH_CHARS = '[' + _DASHES + ']'
_RANGE_WORD = (r'(?:\d[\w:.]*|(?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)'
               r'[a-z]*\.?)')
_RANGE_RE = re.compile(r'(?i)\b(' + _RANGE_WORD + r')\s*' + _DASH_CHARS + r'\s*(' + _RANGE_WORD + r')\b')
_ANY_DASH_RE = re.compile(r'\s*' + _DASH_CHARS + r'+\s*')


def _no_dashes_text(text: str) -> str:
    core = text.strip()
    if not core or not any(d in core for d in _DASHES):
        return text
    lead, trail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
    core = _RANGE_RE.sub(r'\1 to \2', core)           # 9-12, Tue - Thu, Oct 3-5 (with a dash) -> "to"
    core = _ANY_DASH_RE.sub(', ', core)                # any other dash: a comma
    core = re.sub(r',\s*([,.;:!?])', r'\1', core).strip(', ')
    return lead + core + trail


def no_dashes(value: str, html: bool = False) -> str:
    """Brand rule: no en or em dashes in copy. Ranges read "to" (9 to 12, Tue to Thu), every other dash
    becomes a comma. With html=True only text between tags changes. Text without dashes is returned as is."""
    if not isinstance(value, str) or not any(d in value for d in _DASHES):
        return value
    if not html:
        return '\n'.join(_no_dashes_text(line) for line in value.split('\n'))
    # Tags become single private-use characters while the text is fixed, so "</strong> - open" reads
    # "</strong>, open" and no tag or attribute is ever touched.
    tags: list[str] = []

    def hide(m):
        tags.append(m.group(0))
        return chr(0xE000 + len(tags) - 1)
    masked = re.sub(r'<[^>]*>', hide, value) if len(re.findall(r'<', value)) < 4000 else value
    out = '\n'.join(_no_dashes_text(line) for line in masked.split('\n'))
    out = re.sub('[-]', lambda m: tags[ord(m.group(0)) - 0xE000] if ord(m.group(0)) - 0xE000 < len(tags)
                 else m.group(0), out)
    # no comma right at the start or end of a paragraph, list item or cell
    out = _BLOCK_START_COMMA.sub(r'\1', out)
    return _BLOCK_END_COMMA.sub(r'\1', out)


_BLOCKS = r'(?:p|li|h[1-6]|div|td|th|dd|dt|blockquote|figcaption|caption)'
_BLOCK_START_COMMA = re.compile(r'(<' + _BLOCKS + r'\b[^>]*>|<br\s*/?>)\s*,\s*', re.I)
_BLOCK_END_COMMA = re.compile(r'\s*,\s*(</' + _BLOCKS + r'>|<br\s*/?>)', re.I)
