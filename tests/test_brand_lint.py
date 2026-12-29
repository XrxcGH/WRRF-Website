"""Brand and copy lint for the whole site (WRRF Brand and Document Standards v2.0).

Scans templates, content defaults, CSS and JS for things the standards forbid:
letter-spacing, off-palette colours (including any red or blue), em and en dashes in copy,
inline event handlers and inline scripts, forbidden FIRST wording, and bare 'FIRST' without emphasis.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = sorted((ROOT / "app" / "templates").rglob("*.html"))
CONTENT = sorted((ROOT / "app" / "content").glob("*.py"))
CSS = sorted((ROOT / "public" / "assets" / "css").glob("*.css"))
JS = sorted((ROOT / "public" / "assets" / "js").glob("*.js"))

# Brand palette plus the derived shades the design system may declare as tokens.
PALETTE = {
    "#2a0b3b", "#551a73", "#ffb81c", "#0b6e52", "#1e1726", "#625b6b", "#efe8f4",
    "#fff2cf", "#e1f1ea", "#f4f2f6", "#b8452a", "#ffffff", "#fff", "#000", "#000000",
}
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def read(p):
    return p.read_text(encoding="utf-8", errors="replace")


def rel(p):
    return str(p.relative_to(ROOT)).replace("\\", "/")


def test_no_letter_spacing():
    bad = [rel(p) for p in CSS + TEMPLATES if re.search(r"letter-spacing\s*:\s*(?!normal|0\b|0px|initial|unset)", read(p))]
    assert not bad, f"letter-spacing is forbidden by the standards: {bad}"


def test_css_colours_are_brand_tokens():
    problems = []
    for p in CSS:
        text = read(p)
        # Hex literals are allowed only in the token declaration block (custom property definitions).
        for m in HEX.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            line = text[line_start:text.find("\n", m.end())]
            if re.match(r"\s*--[\w-]+\s*:", line):
                if m.group(0).lower() not in PALETTE and "color-mix" not in line:
                    problems.append(f"{rel(p)}: {m.group(0)} is not a palette colour")
            elif m.group(0).lower() not in PALETTE:
                problems.append(f"{rel(p)}: off-palette literal {m.group(0)} outside the token block")
        for m in re.finditer(r"\b(?:red|blue|crimson|navy|royalblue|dodgerblue|tomato)\b\s*[;,)]", text):
            problems.append(f"{rel(p)}: named red or blue colour '{m.group(0)}'")
    assert not problems, "\n".join(problems[:40])


def test_no_inline_handlers_or_scripts():
    bad = []
    for p in TEMPLATES:
        t = read(p)
        if re.search(r"\son[a-z]+\s*=\s*[\"']", t):
            bad.append(f"{rel(p)}: inline on* handler")
        for m in re.finditer(r"<script\b([^>]*)>", t):
            if "src=" not in m.group(1) and "application/ld+json" not in m.group(1):
                bad.append(f"{rel(p)}: inline <script>")
        if re.search(r"javascript:", t, re.I):
            bad.append(f"{rel(p)}: javascript: URL")
    assert not bad, "\n".join(bad)


def _visible_copy(text: str) -> str:
    text = re.sub(r"\{#.*?#\}", "", text, flags=re.S)  # jinja comments
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<(script|style)\b.*?</\1>", "", text, flags=re.S)
    return text


def test_no_em_or_en_dashes_in_copy():
    bad = []
    for p in TEMPLATES + CONTENT:
        t = _visible_copy(read(p)) if p.suffix == ".html" else read(p)
        for i, line in enumerate(t.splitlines(), 1):
            if p.suffix == ".py" and line.lstrip().startswith("#"):
                continue
            if re.search(r"[–—]|&mdash;|&ndash;|&#8211;|&#8212;|&#x2013;|&#x2014;", line):
                bad.append(f"{rel(p)}:{i}: {line.strip()[:90]}")
    assert not bad, "em or en dash in copy (write ranges as 'October 16 to 18'):\n" + "\n".join(bad[:40])


def test_first_is_emphasised():
    bad = []
    for p in TEMPLATES + CONTENT:
        t = read(p)
        for m in re.finditer(r"(?<![\w<>/&;-])FIRST(?![\w-])", t):
            before = t[max(0, m.start() - 6):m.start()]
            if "<em>" in before:
                continue
            ctx = t[max(0, m.start() - 40):m.end() + 12].replace("\n", " ")
            # allow in CSS-ish/py identifiers and the legal notice wording handled in the footer block
            if re.search(r"[A-Z_]{3,}FIRST|FIRST_[A-Z]", ctx):
                continue
            bad.append(f"{rel(p)}: ...{ctx}...")
    assert not bad, "Write <em>FIRST</em> (italic) in copy:\n" + "\n".join(bad[:30])


def test_no_forbidden_claims():
    bad = []
    for p in TEMPLATES + CONTENT:
        t = read(p).lower()
        for phrase in ("endorsed by first", "official first event", "first-sanctioned", "unforgettable celebration"):
            if phrase in t:
                bad.append(f"{rel(p)}: '{phrase}'")
    assert not bad, "\n".join(bad)


def test_no_placeholder_text_in_public_templates():
    bad = []
    for p in TEMPLATES:
        if "admin" in p.parts or "styleguide" in p.name:
            continue
        t = read(p)
        for phrase in ("drop image here", "Intern Name", "Lorem ipsum", "Highlight 1", "TODO", "FIXME", "placeholder text"):
            if phrase.lower() in t.lower():
                bad.append(f"{rel(p)}: '{phrase}'")
    assert not bad, "\n".join(bad)


def test_fonts_only_barlow():
    bad = []
    for p in CSS:
        t = read(p)
        for m in re.finditer(r"font-family\s*:\s*([^;}]+)", t):
            val = m.group(1).strip().lower()
            if val.startswith("var(") or "barlow" in val or val in ("inherit", "monospace"):
                continue
            bad.append(f"{rel(p)}: font-family {val[:60]}")
        for m in re.finditer(r"font-weight\s*:\s*(\d+)", t):
            if int(m.group(1)) not in (400, 500, 600, 700, 800):
                bad.append(f"{rel(p)}: unshipped weight {m.group(1)}")
    assert not bad, "\n".join(bad[:30])
