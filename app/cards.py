"""Share cards (Open Graph and X/Twitter large images): python -m app card <section> --headline TEXT [--kicker TEXT]

Renders a 1200 x 630 PNG into public/assets/img/og/og-<section>.png (sections: wrrf, calgames, conference).
Development tool only: it needs fontTools and brotli (requirements-dev.txt) to read Barlow from the site's own
woff2 files; the running site never imports this module.

Recipe (so the next volunteer can regenerate the cards):
  * canvas 1200 x 630, Night (#2A0B3B) with a faint Purple field-line grid on the right, a gold node joined to
    smaller nodes by Green links, and chamfered Field Plate corners in Gold (top right) and Green (bottom left);
  * top left: the official reverse logo, drawn from the shipped SVG file without changes (WRRF horizontal
    reverse logo, or the CalGames or Conference reverse plate), at least 360 px wide;
  * a Green rule, then the kicker in Gold (Barlow SemiBold 34 px) and the headline in White (Barlow ExtraBold,
    80 px shrinking to 56 px, two lines preferred, three at most, in 716 px); the word FIRST is set in italics;
  * the site address in Lavender at the bottom left; everything inside a 64 px safe area (X crops to 2:1).
No photographs (never students), no letter-spacing, palette colors only. Headlines and kickers come from WRRF's
own page text. Default cards:

    python -m app card wrrf --kicker "Volunteer-run California nonprofit" --headline "We host CalGames and the WRRF Conference"
    python -m app card calgames --kicker "Off-season robotics competition" --headline "A competition weekend each fall"
    python -m app card conference --kicker "Learning and networking" --headline "Sessions and workshops for teams"
"""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'public' / 'assets'
OUT_DIR = ASSETS / 'img' / 'og'
FONT_DIR = ASSETS / 'fonts'
W, H = 1200, 630
SAFE = 64
SUPERSAMPLE = 4

NIGHT = (0x2A, 0x0B, 0x3B)
PURPLE = (0x55, 0x1A, 0x73)
GOLD = (0xFF, 0xB8, 0x1C)
GREEN = (0x0B, 0x6E, 0x52)
LAVENDER = (0xEF, 0xE8, 0xF4)
WHITE = (0xFF, 0xFF, 0xFF)

SECTIONS = {
    'wrrf': {'logo': 'WRRF-Logo-Horizontal-Reverse.svg', 'logo_width': 380, 'address': 'wrrf.org',
             'kicker': 'Volunteer-run California nonprofit', 'headline': 'We host CalGames and the WRRF Conference'},
    'calgames': {'logo': 'CalGames-Logo-Reverse.svg', 'logo_width': 420, 'address': 'wrrf.org/calgames',
                 'kicker': 'Off-season robotics competition', 'headline': 'A competition weekend each fall'},
    'conference': {'logo': 'Conference-Logo-Reverse.svg', 'logo_width': 460, 'address': 'wrrf.org/conference',
                   'kicker': 'Learning and networking', 'headline': 'Sessions and workshops for teams'},
}


class CardError(RuntimeError):
    """A card cannot be rendered (missing development packages, fonts or logo files, or bad input)."""


# --------------------------------------------------------------------------------------------- fonts
@lru_cache(maxsize=None)
def _font_bytes(name: str) -> bytes:
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise CardError('Rendering share cards needs the development packages fontTools and brotli: '
                        'python -m pip install -r requirements-dev.txt') from exc
    path = FONT_DIR / name
    if not path.is_file():
        raise CardError(f'Font file missing: {path}')
    try:
        font = TTFont(str(path))
        font.flavor = None
        buf = io.BytesIO()
        font.save(buf)
    except ImportError as exc:
        raise CardError('Reading the woff2 fonts needs brotli: python -m pip install -r requirements-dev.txt') from exc
    return buf.getvalue()


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(io.BytesIO(_font_bytes(name)), size)


# --------------------------------------------------------------------------- a small SVG painter
# Enough of SVG for WRRF's own logo files: svg viewBox, g (translate transform, mask), mask (luminance), rect,
# circle, polygon (fill and round-joined stroke) and path (M L H V Q C Z, absolute or relative; non-zero fill).
_NUM = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_TOKEN = re.compile(r'[MmLlHhVvQqCcZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_NAMED = {'white': WHITE, 'black': (0, 0, 0), 'none': None}


def _tag(el) -> str:
    return el.tag.rsplit('}', 1)[-1]


def _color(value):
    if value is None:
        return None
    v = value.strip().lower()
    if v in _NAMED:
        return _NAMED[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v):
        return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))
    if re.fullmatch(r'#[0-9a-f]{3}', v):
        return tuple(int(c * 2, 16) for c in v[1:])
    return None


def _quad(p0, p1, p2, n=12):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(1, n + 1))]


def _cubic(p0, p1, p2, p3, n=16):
    out = []
    for i in range(1, n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def parse_path(d: str) -> list[list[tuple[float, float]]]:
    """Path data -> list of closed polygons (curves flattened)."""
    tokens = _TOKEN.findall(d or '')
    subpaths, cur, pos, start, cmd, i = [], [], (0.0, 0.0), (0.0, 0.0), None, 0

    def num():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in 'Zz':
                if cur:
                    subpaths.append(cur)
                cur, pos = [], start
                continue
        if cmd is None:
            raise ValueError('path data does not start with a command')
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = pos if rel else (0.0, 0.0)
        if c == 'M':
            if cur:
                subpaths.append(cur)
            pos = (ox + num(), oy + num())
            start, cur = pos, [pos]
            cmd = 'l' if rel else 'L'   # further pairs are line-tos
        elif c == 'L':
            pos = (ox + num(), oy + num())
            cur.append(pos)
        elif c == 'H':
            pos = ((pos[0] if rel else 0.0) + num(), pos[1])
            cur.append(pos)
        elif c == 'V':
            pos = (pos[0], (pos[1] if rel else 0.0) + num())
            cur.append(pos)
        elif c == 'Q':
            p1 = (ox + num(), oy + num())
            p2 = (ox + num(), oy + num())
            cur.extend(_quad(pos, p1, p2))
            pos = p2
        elif c == 'C':
            p1 = (ox + num(), oy + num())
            p2 = (ox + num(), oy + num())
            p3 = (ox + num(), oy + num())
            cur.extend(_cubic(pos, p1, p2, p3))
            pos = p3
        else:
            raise ValueError(f'unsupported path command {cmd}')
    if cur:
        subpaths.append(cur)
    return [s for s in subpaths if len(s) >= 3]


def _area(poly) -> float:
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) / 2


class _Painter:
    def __init__(self, svg_path: Path, width_px: int):
        self.root = ET.parse(svg_path).getroot()
        vb = [float(v) for v in _NUM.findall(self.root.get('viewBox') or '')]
        if len(vb) != 4:
            raise CardError(f'{svg_path.name} has no viewBox')
        self.vx, self.vy, self.vw, self.vh = vb
        self.scale = width_px * SUPERSAMPLE / self.vw
        self.size = (round(self.vw * self.scale), round(self.vh * self.scale))
        self.masks = {}
        for el in self.root.iter():
            if _tag(el) == 'mask' and el.get('id'):
                self.masks[el.get('id')] = el

    def pt(self, x, y, off):
        return ((x + off[0] - self.vx) * self.scale, (y + off[1] - self.vy) * self.scale)

    def shape_mask(self, el, off) -> tuple[Image.Image | None, Image.Image | None]:
        """(fill mask, stroke mask) for one element, in canvas pixels."""
        tag = _tag(el)
        fill = Image.new('L', self.size, 0)
        stroke = None
        draw = ImageDraw.Draw(fill)
        sw = float(el.get('stroke-width') or 0) * self.scale
        if tag == 'rect':
            x, y = float(el.get('x') or 0), float(el.get('y') or 0)
            w, h = float(el.get('width') or 0), float(el.get('height') or 0)
            draw.rectangle([self.pt(x, y, off), self.pt(x + w, y + h, off)], fill=255)
        elif tag == 'circle':
            cx, cy = self.pt(float(el.get('cx') or 0), float(el.get('cy') or 0), off)
            r = float(el.get('r') or 0) * self.scale
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
            if sw and _color(el.get('stroke')):
                stroke = Image.new('L', self.size, 0)
                sd = ImageDraw.Draw(stroke)
                sd.ellipse([cx - r - sw / 2, cy - r - sw / 2, cx + r + sw / 2, cy + r + sw / 2], fill=255)
                sd.ellipse([cx - r + sw / 2, cy - r + sw / 2, cx + r - sw / 2, cy + r - sw / 2], fill=0)
        elif tag == 'polygon':
            nums = [float(v) for v in _NUM.findall(el.get('points') or '')]
            pts = [self.pt(nums[k], nums[k + 1], off) for k in range(0, len(nums) - 1, 2)]
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
                if sw and _color(el.get('stroke')):
                    stroke = Image.new('L', self.size, 0)
                    sd = ImageDraw.Draw(stroke)
                    sd.line(pts + pts[:1], fill=255, width=max(1, round(sw)), joint='curve')
                    for p in pts:   # round joins at every corner
                        sd.ellipse([p[0] - sw / 2, p[1] - sw / 2, p[0] + sw / 2, p[1] + sw / 2], fill=255)
        elif tag == 'path':
            polys = [[self.pt(x, y, off) for x, y in sp] for sp in parse_path(el.get('d') or '')]
            if polys:
                total = sum(_area(p) for p in polys)
                outer = Image.new('L', self.size, 0)
                holes = Image.new('L', self.size, 0)
                od, hd = ImageDraw.Draw(outer), ImageDraw.Draw(holes)
                for p in polys:   # non-zero rule for glyph outlines: holes wind the other way
                    (od if (_area(p) >= 0) == (total >= 0) else hd).polygon(p, fill=255)
                fill = ImageChops.subtract(outer, holes)
        else:
            return None, None
        return fill, stroke

    def paint(self, canvas: Image.Image, parent, off=(0.0, 0.0), clip: Image.Image | None = None):
        for el in parent:
            tag = _tag(el)
            if tag in ('title', 'metadata', 'mask', 'desc', 'defs'):
                continue
            if tag == 'g':
                m = re.match(r'\s*translate\(\s*([-\d.eE]+)[\s,]+([-\d.eE]+)\s*\)', el.get('transform') or '')
                goff = (off[0] + float(m.group(1)), off[1] + float(m.group(2))) if m else off
                gclip = clip
                mref = re.match(r'url\(#([^)]+)\)', el.get('mask') or '')
                if mref and mref.group(1) in self.masks:
                    mask = Image.new('L', self.size, 0)
                    self._paint_mask(mask, self.masks[mref.group(1)], off)
                    gclip = mask if clip is None else ImageChops.multiply(clip, mask)
                self.paint(canvas, el, goff, gclip)
                continue
            fill_mask, stroke_mask = self.shape_mask(el, off)
            for mask, color in ((fill_mask, _color(el.get('fill', '#000000'))),
                                 (stroke_mask, _color(el.get('stroke')))):
                if mask is None or color is None:
                    continue
                if clip is not None:
                    mask = ImageChops.multiply(mask, clip)
                canvas.paste(Image.new('RGBA', self.size, color + (255,)), (0, 0), mask)

    def _paint_mask(self, mask: Image.Image, el, off):
        for child in el:
            fill_mask, _ = self.shape_mask(child, off)
            color = _color(child.get('fill', '#000000'))
            if fill_mask is None or color is None:
                continue
            lum = round(0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2])
            mask.paste(Image.new('L', self.size, lum), (0, 0), fill_mask)

    def render(self) -> Image.Image:
        canvas = Image.new('RGBA', self.size, (0, 0, 0, 0))
        self.paint(canvas, self.root)
        w = round(self.size[0] / SUPERSAMPLE)
        h = round(self.size[1] / SUPERSAMPLE)
        return canvas.resize((w, h), Image.BOX)   # area average: smooth edges, exact flat colors


def render_svg(svg_path: Path, width_px: int) -> Image.Image:
    """Rasterise one of WRRF's logo SVG files at `width_px` wide (transparent background)."""
    return _Painter(Path(svg_path), width_px).render()


# --------------------------------------------------------------------------------------------- layout
def _wrap(words: list[str], fonts: dict, max_width: int) -> list[list[str]]:
    lines, cur = [], []
    for w in words:
        trial = cur + [w]
        if cur and _line_width(trial, fonts) > max_width:
            lines.append(cur)
            cur = [w]
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def _is_first(word: str) -> bool:
    return re.sub(r'[^A-Za-z]', '', word) == 'FIRST' and 'FIRST' in word


def _line_width(words: list[str], fonts: dict) -> float:
    space = fonts['regular'].getlength(' ')
    return sum(fonts['italic' if _is_first(w) else 'regular'].getlength(w) for w in words) + space * (len(words) - 1)


def _draw_words(draw, xy, words, fonts, fill):
    x, y = xy
    space = fonts['regular'].getlength(' ')
    for w in words:
        f = fonts['italic' if _is_first(w) else 'regular']
        draw.text((x, y), w, font=f, fill=fill)
        x += f.getlength(w) + space


def _backdrop(img: Image.Image) -> None:
    d = ImageDraw.Draw(img, 'RGBA')
    # field-line grid on the right
    for x in range(800, W + 1, 56):
        d.line([(x, 0), (x, H)], fill=PURPLE + (120,), width=2)
    for y in range(14, H, 56):
        d.line([(800, y), (W, y)], fill=PURPLE + (120,), width=2)
    # node network: a gold node linked to smaller nodes
    hub = (984, 294)
    nodes = [(872, 182), (1096, 126), (1152, 406), (928, 518), (816, 350)]
    for n in nodes:
        d.line([hub, n], fill=GREEN + (255,), width=5)
    d.line([nodes[0], nodes[1]], fill=GREEN + (160,), width=3)
    d.line([nodes[2], nodes[3]], fill=GREEN + (160,), width=3)
    for n in nodes:
        d.ellipse([n[0] - 11, n[1] - 11, n[0] + 11, n[1] + 11], fill=LAVENDER + (255,), outline=PURPLE + (255,), width=4)
    d.ellipse([hub[0] - 34, hub[1] - 34, hub[0] + 34, hub[1] + 34], fill=GOLD + (255,), outline=PURPLE + (255,), width=8)
    d.ellipse([hub[0] - 11, hub[1] - 11, hub[0] + 11, hub[1] + 11], fill=PURPLE + (255,))
    # chamfered Field Plate corners
    d.polygon([(W - 120, 0), (W, 0), (W, 120)], fill=GOLD + (255,))
    d.polygon([(0, H - 96), (0, H), (96, H)], fill=GREEN + (255,))


def render_card(section: str, headline: str, kicker: str = '') -> Image.Image:
    """The card as an RGB image (1200 x 630)."""
    if section not in SECTIONS:
        raise CardError(f'Unknown section {section!r}: choose one of {", ".join(SECTIONS)}')
    headline = ' '.join((headline or '').split())
    kicker = ' '.join((kicker or '').split())
    if not headline:
        raise CardError('A headline is required.')
    if re.search('[–—]', headline + kicker):
        raise CardError('No en or em dashes in card text (WRRF brand rule): use a comma, colon or "to".')
    spec = SECTIONS[section]
    logo_path = ASSETS / 'img' / spec['logo']
    if not logo_path.is_file():
        raise CardError(f'Logo file missing: {logo_path}')

    img = Image.new('RGB', (W, H), NIGHT)
    _backdrop(img)
    logo = render_svg(logo_path, spec['logo_width'])
    img.paste(logo, (SAFE - 14, SAFE - 10), logo)   # the SVG viewBox carries its own clear space
    draw = ImageDraw.Draw(img)
    y = SAFE - 10 + logo.height + 12
    draw.rectangle([SAFE, y, SAFE + 96, y + 7], fill=GREEN)
    y += 32
    max_width = 780 - SAFE
    if kicker:
        kf = font('Barlow-SemiBold.woff2', 34)
        draw.text((SAFE, y), kicker, font=kf, fill=GOLD)
        y += 52
    bottom = H - SAFE - 52
    words = headline.split(' ')
    fit = None
    for max_lines in (2, 3):   # two big lines read better than three; three only when two cannot fit
        for size in range(80, 54, -4):
            fonts = {'regular': font('Barlow-ExtraBold.woff2', size), 'italic': font('Barlow-BoldItalic.woff2', size)}
            lines = _wrap(words, fonts, max_width)
            line_h = round(size * 1.08)
            if len(lines) <= max_lines and y + line_h * len(lines) <= bottom:
                fit = (fonts, lines, line_h)
                break
        if fit:
            break
    if not fit:
        raise CardError('The headline is too long for the card: keep it to about eight words.')
    fonts, lines, line_h = fit
    for line in lines:
        _draw_words(draw, (SAFE, y), line, fonts, WHITE)
        y += line_h
    af = font('Barlow-Medium.woff2', 28)
    draw.text((SAFE + 40, H - SAFE - 30), spec['address'], font=af, fill=LAVENDER)
    return img


def write_card(section: str, headline: str, kicker: str = '', out: Path | None = None) -> Path:
    out = Path(out) if out else OUT_DIR / f'og-{section}.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    render_card(section, headline, kicker).save(out, 'PNG', optimize=True)
    return out
