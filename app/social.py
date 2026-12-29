"""WRRF social media accounts, configured under Staff > Website Content > Social media.

A platform with no valid link is hidden (or shown as "coming soon" by the template). Once linked,
its recent posts can appear in a frame:
  Facebook  : Meta's Page Plugin (official; public Pages only)
  YouTube   : a channel's uploads playlist on youtube-nocookie.com
  Instagram : no official profile feed exists, so a feed service's widget link
  LinkedIn  : no official page feed exists, so a feed service's widget link

Every value is validated strictly: a staff typo produces "no feed", never a broken page or header.
"""
from __future__ import annotations

import re
from urllib.parse import urlencode, urlsplit

PLATFORMS = [
    {'key': 'facebook', 'name': 'Facebook', 'url_key': 'social_facebook_url',
     'hosts': ('facebook.com', 'www.facebook.com', 'm.facebook.com')},
    {'key': 'instagram', 'name': 'Instagram', 'url_key': 'social_instagram_url', 'feed_key': 'social_instagram_feed_url',
     'hosts': ('instagram.com', 'www.instagram.com')},
    {'key': 'youtube', 'name': 'YouTube', 'url_key': 'social_youtube_url',
     'hosts': ('youtube.com', 'www.youtube.com', 'm.youtube.com')},
    {'key': 'linkedin', 'name': 'LinkedIn', 'url_key': 'social_linkedin_url', 'feed_key': 'social_linkedin_feed_url',
     'hosts': ('linkedin.com', 'www.linkedin.com')},
]

HOST_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$')
_BAD_CHARS = re.compile(r'[\x00-\x20\x7f"\'<>\\`;,]')


class _Url:
    __slots__ = ('href', 'host', 'origin')

    def __init__(self, href: str, host: str, origin: str):
        self.href, self.host, self.origin = href, host, origin


def https_url(value, hosts=None) -> _Url | None:
    """Parse a strictly valid https URL (optionally restricted to `hosts`), else None.
    A link typed without the scheme ("facebook.com/x") is accepted as https."""
    v = (value or '').strip() if isinstance(value, str) else ''
    if not v or len(v) > 1000:
        return None
    if '://' not in v and hosts and re.match(r'^[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/|$)', v):
        v = 'https://' + v
    if _BAD_CHARS.search(v.split('?', 1)[0]) or re.search(r'[\x00-\x20\x7f"\'<>\\`]', v):
        return None
    try:
        parts = urlsplit(v)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme.lower() != 'https' or parts.username or parts.password:
        return None
    host = (parts.hostname or '').lower()
    if not HOST_RE.match(host):
        return None
    if hosts and host not in hosts:
        return None
    origin = f'https://{host}' + (f':{port}' if port and port != 443 else '')
    return _Url(v, host, origin)


def youtube_list(value) -> str | None:
    v = (value or '').strip() if isinstance(value, str) else ''
    if re.fullmatch(r'UC[\w-]{20,40}', v):
        return 'UU' + v[2:]              # a channel's uploads playlist
    if re.fullmatch(r'(PL|UU|FL|OL)[\w-]{10,60}', v):
        return v
    return None


def feed_src(platform: dict, blocks) -> str | None:
    profile = https_url(blocks.get(platform['url_key']), platform['hosts'])
    if platform['key'] == 'facebook':
        if not profile:
            return None
        q = urlencode({'href': profile.href, 'tabs': 'timeline', 'width': '500', 'height': '600',
                       'small_header': 'true', 'adapt_container_width': 'true', 'hide_cover': 'false',
                       'show_facepile': 'false'})
        return f'https://www.facebook.com/plugins/page.php?{q}'
    if platform['key'] == 'youtube':
        lst = youtube_list(blocks.get('social_youtube_feed_id'))
        return f'https://www.youtube-nocookie.com/embed/videoseries?list={lst}' if lst else None
    widget = feed_widget_url(blocks.get(platform.get('feed_key', '')))
    return widget.href if widget else None


# Feed services whose widget links may be framed (Instagram and LinkedIn have no official embeddable feed).
# A widget link must be https on the standard port, on one of these domains or a subdomain of one. The
# origin is added to the site-wide CSP frame-src, so an arbitrary site (or an IP address) is never accepted.
# To support another service, add its domain here.
FEED_PROVIDERS = (
    'lightwidget.com', 'snapwidget.com', 'juicer.io', 'sociablekit.com', 'elf.site', 'elfsight.com',
    'taggbox.com', 'tagembed.com', 'walls.io', 'embedsocial.com', 'flockler.com', 'embed.codes', 'curator.io',
    'behold.so',
)


def feed_widget_url(value) -> _Url | None:
    """A feed-service widget link that is safe to frame, else None."""
    u = https_url(value)
    if not u:
        return None
    try:
        port = urlsplit(u.href).port
    except ValueError:
        return None
    if port not in (None, 443):
        return None
    if re.fullmatch(r'[0-9.]+', u.host):          # an IPv4 literal (IPv6 never passes HOST_RE)
        return None
    if not any(u.host == d or u.host.endswith('.' + d) for d in FEED_PROVIDERS):
        return None
    return _Url(u.href, u.host, f'https://{u.host}')


def social_accounts(blocks) -> list[dict]:
    """Everything a template needs per platform: key, name, url (or None), feed (or None)."""
    out = []
    for p in PLATFORMS:
        profile = https_url(blocks.get(p['url_key']), p['hosts'])
        out.append({'key': p['key'], 'name': p['name'], 'url': profile.href if profile else None,
                    'feed': feed_src(p, blocks) if profile else None})
    return out


def frame_origins(blocks) -> list[str]:
    """Origins the Content Security Policy must allow in frames (the two fixed ones plus valid widgets)."""
    out = ['https://www.facebook.com', 'https://www.youtube-nocookie.com']
    for p in PLATFORMS:
        if 'feed_key' not in p:
            continue
        u = feed_widget_url(blocks.get(p['feed_key']))
        if u and u.origin not in out:
            out.append(u.origin)
    return out


def feed_loading(blocks) -> str:
    return 'auto' if (blocks.get('social_feed_loading') or '').strip().lower() == 'auto' else 'click'
