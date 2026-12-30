"""Quality gate: WRRF's own voice and naming rules for everything a visitor reads.

The rules come from WRRF's library, not from any other organisation:

* Brand and Document Standards v2.0, section 1 (our name): "Western Region Robotics Forum (WRRF). After that, WRRF."
  CalGames is one word with a capital C and G, WRRF Conference is the other event name, and the year follows the
  event name ("CalGames 2027").
* Standards section 6 (voice and writing): say the specific thing, no "unforgettable celebration of innovation",
  no filler phrases, no claims of outcomes WRRF has not measured, students are participants and operators and never
  beneficiaries or recipients of charity.
* Social Media Guidelines section 4 ("Avoid": superlatives and hype, charity framing, unmeasured outcomes).
* The owner's concise-pages rule: a text block is at most about 60 words, a lede at most 35, a page about 350
  words of body copy (400 here, the "about").
* The owner's tagline decision: "Empowering Robotics Communities" is a proposal that lives only in the editable
  block `footer_tagline`.

Deliberately NOT adopted from other organisations: bans on exclamation points, "we" versus "WRRF" rules or any other
house style that WRRF's documents do not state. The owner's COPY STANDARDS (serial comma, American spelling,
capitalization, times and dates) are enforced separately by tests/test_copy_standards.py with app/copycheck.py.

Allowances (each has a reason in the tables below): the privacy policy is a legal text; the 2025 session list and the
two archives are data (presenter-supplied session titles, historical citations) so tone rules and word limits skip
them, while the naming rules (CalGames, the full name) apply everywhere.
"""
from __future__ import annotations

import html as html_mod
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from conftest import base_env

ROOT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------------------------------------- allowances
# Content-block key prefixes whose copy is data or legal text: exempt from the 60-word block limit and the tone rules.
LEGAL_PREFIXES = ('privacy_',)
DATA_PREFIXES = ('calgames_archive', 'conference_archive', 'conference_2025_')
EXEMPT_PREFIXES = LEGAL_PREFIXES + DATA_PREFIXES
# List fields that hold staff-only citations and notes (never shown to visitors).
STAFF_ONLY_FIELDS = {'sources', 'staff_notes'}
# List fields that hold machine values (keys, slugs, filter tags), not words a visitor reads.
MACHINE_FIELDS = {'key', 'section', 'topics', 'slug', 'icon', 'kind', 'feature_key', 'status', 'id', 'target'}
# Public pages that are exempt from the page word limit, with the reason.
WORD_LIMIT_EXEMPT = {
    '/privacy': 'a legal text; chunked into accordions',
    '/conference/2025': 'the 2025 session archive (presenter-supplied titles and descriptions)',
    '/conference/archive': 'past conferences: session lists by year',
    '/calgames/archive': 'every CalGames since 2008: year by year data',
}
# A higher limit for a page whose body is a catalogue of short data rows; ratchets: lower it when the page shrinks.
WORD_LIMIT_OVERRIDES = {
    '/volunteer': (480, 'the role catalogue: 16 roles, each a title, one line, a time and an age; a table, not prose'),
}
# Pages exempt from the tone rules (presenter-supplied titles, historical data); naming rules still apply.
TONE_EXEMPT_PATHS = {'/conference/2025', '/conference/archive', '/calgames/archive', '/privacy'}

BLOCK_WORD_LIMIT = 60
LEDE_WORD_LIMIT = 35
PAGE_WORD_LIMIT = 400          # the rule says "about 350"; 400 is the point where a page is clearly too long

# ---------------------------------------------------------------------------------------------------- the rules
FULL_NAME = 'Western Region Robotics Forum'

# Naming (Standards section 1). Each entry: (rule name, compiled pattern). Matched against plain text.
def _calgames_misspellings(text: str):
    """CalGames is one word with a capital C and G. Lowercase is fine inside a web address or e-mail address."""
    found = []
    for m in re.finditer(r'(?<![\w/@#.-])cal[\s-]*games?(?![\w-])', text, re.I):
        word = m.group(0)
        after = text[m.end():m.end() + 6].lower()
        if word == 'CalGames' or (word == 'calgames' and after.startswith(('.org', '.com', '@'))):
            continue
        found.append(word)
    return found


NAME_PATTERNS = [
    ('WRRF is upper case, no dots', re.compile(r'\b(?:Wrrf|W\.R\.R\.F\.?)\b')),
    ('the event is the WRRF Conference (capital C), not the "WRRF conference"', re.compile(r'\bWRRF conference\b')),
]
FULL_NAME_VARIANTS = re.compile(r'\bwestern\s+region(?:al)?\s+robotics\s+forum\b', re.I)
# The year follows the event name in a TITLE ("CalGames 2027"). Running sentences say "the 2025 WRRF Conference"
# naturally, so only headings are checked for the year-first form.
YEAR_FIRST = re.compile(r'\b(20\d\d) (?:CalGames|WRRF Conference)\b(?! \1)')   # "2025 WRRF Conference 2025" is a year column, not a title


TONE_PATTERNS = [
    ('hype (Standards section 6: say the specific thing)', re.compile(
        r"\b(?:unforgettable|celebration of innovation|world[- ]class|cutting[- ]edge|state[- ]of[- ]the[- ]art|"
        r"game[- ]chang\w+|revolutionary|groundbreaking|ground-breaking|amazing|incredible|awesome|"
        r"thrilled|excited to (?:announce|share|welcome|invite)|second to none|best[- ]in[- ]class|unparalleled|"
        r"unmatched|next[- ]level|life[- ]changing|unleash\w*|ignite\w*|inspiring the next generation|"
        r"once[- ]in[- ]a[- ]lifetime|epic)\b", re.I)),
    ('filler phrase (Standards section 6: no filler phrases)', re.compile(
        r"\b(?:in order to|it is important to note|it should be noted|needless to say|at the end of the day|"
        r"and much more|so much more|something for everyone|a plethora of|a myriad of|utili[sz]e[sd]?|"
        r"leverag(?:e|es|ed|ing)\b(?! (?:from|the) )|synerg\w+|very unique|please note that|feel free to|"
        r"do not hesitate|don't hesitate|in today's world|in this day and age|going forward|"
        r"at this point in time|due to the fact that|look no further|we are pleased to|we are delighted|"
        r"we are proud to|we're proud to|passionate about)\b", re.I)),
    ('charity framing (students are participants and operators, never beneficiaries)', re.compile(
        r"\b(?:beneficiar(?:y|ies)|less fortunate|underprivileged|disadvantaged|needy|at[- ]risk|charity|"
        r"charity case|children in need|kids in need|students in need|help(?:ing)? (?:the )?(?:poor|needy)|"
        r"give back to (?:the )?(?:kids|children|students)|recipients? of (?:our )?(?:charity|aid|help))\b", re.I)),
    ('an outcome WRRF has not measured', re.compile(
        r"\b(?:countless|guaranteed? (?:to|success|results)|proven track record|changes? lives|transforms? lives|"
        r"thousands of (?:students|lives)|millions of (?:students|lives))\b", re.I)),
]


def naming_problems(text: str) -> list[str]:
    out = [f'{rule}: "{m.group(0)}"' for rule, pat in NAME_PATTERNS for m in pat.finditer(text)]
    out += [f'write the full name exactly: "{m.group(0)}"' for m in FULL_NAME_VARIANTS.finditer(text)
            if m.group(0) != FULL_NAME]
    out += [f'CalGames is one word with a capital C and G: "{w}"' for w in _calgames_misspellings(text)]
    return out


def tone_problems(text: str) -> list[str]:
    text = text.replace('public charity', 'public benefit status')   # the IRS term for WRRF's 501(c)(3) status
    return [f'{rule}: "{m.group(0)}"' for rule, pat in TONE_PATTERNS for m in pat.finditer(text)]


# ------------------------------------------------------------------------------------------------- text helpers
def plain(html: str) -> str:
    """HTML (or plain text) to the words a reader sees: tags dropped, entities decoded, white space collapsed."""
    html = re.sub(r'<!--.*?-->', ' ', html, flags=re.S)
    html = re.sub(r'<[^>]+>', ' ', html)
    return ' '.join(html_mod.unescape(html).split())


def words(text: str) -> int:
    return len(re.findall(r"\S*\w\S*", text))


class VisibleText(HTMLParser):
    """The body copy of a page: text outside navigation, forms, scripts, styles, templates, menus and artwork."""

    SKIP = {'script', 'style', 'template', 'select', 'svg', 'nav', 'form', 'noscript', 'head', 'title'}
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_tag = None
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self._skip_tag:
            if tag == self._skip_tag and tag not in self.VOID:
                self._depth += 1
            return
        classes = (a.get('class') or '').split()
        if tag in self.SKIP or 'visually-hidden' in classes or 'hp' in classes or 'hidden' in a:
            if tag not in self.VOID:
                self._skip_tag, self._depth = tag, 1
            return
        if tag in ('br', 'p', 'li', 'div'):
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if self._skip_tag and tag == self._skip_tag:
            self._depth -= 1
            if self._depth == 0:
                self._skip_tag = None
        elif not self._skip_tag:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self._skip_tag:
            self.parts.append(data)


def main_text(html: str) -> str:
    m = re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S)
    assert m, 'page has no <main>'
    v = VisibleText()
    v.feed(m.group(1))
    v.close()
    return ' '.join(''.join(v.parts).split())


def meta_description(html: str) -> str:
    m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html)
    return html_mod.unescape(m.group(1)) if m else ''


# -------------------------------------------------------------------------------------------------- the content
def iter_copy():
    """Every default text a visitor can read, as (where, key, text): block values and the text fields of list rows."""
    from app import content
    for b in content.CONTENT_BLOCKS:
        if b['type'] in ('text', 'textarea', 'html'):
            if b['value']:
                yield b['key'], b['key'], plain(b['value']), b['type']
        elif b['type'] == 'list':
            fields = [f for f in (b.get('schema') or []) if f['type'] in ('text', 'textarea', 'html')
                      and f['name'] not in STAFF_ONLY_FIELDS | MACHINE_FIELDS]
            for i, row in enumerate(b['value']):
                for f in fields:
                    v = row.get(f['name'])
                    if isinstance(v, str) and v:
                        yield f'{b["key"]}[{i}].{f["name"]}', b['key'], plain(v), f['type']


def exempt(key: str) -> bool:
    return key.startswith(EXEMPT_PREFIXES)


@pytest.fixture(scope='module')
def pages(tmp_path_factory):
    """Every public page, rendered for an anonymous visitor on a freshly seeded site."""
    import logging
    from app import create_app
    from app.config import load_settings
    from app.routes.resources import PUBLIC_PATHS
    from app.security import reset_rate_limits
    from app.seed import seed
    d = tmp_path_factory.mktemp('copylint')
    settings = load_settings(base_env(d), use_dotenv=False)
    app = create_app(settings=settings)
    app.config['TESTING'] = True
    with app.app_context():
        seed(settings, out=lambda *a, **k: None)
    reset_rate_limits()
    client = app.test_client()
    out = {}
    for path in PUBLIC_PATHS:
        r = client.get(path)
        assert r.status_code == 200, (path, r.status_code)
        out[path] = r.get_data(as_text=True)
    # The module fixture used to leave the access logger at WARNING for every later test module, so
    # tests/test_public_routes.py::test_request_log_file_written found no "GET /about 200" line in a full run. Restore it.
    logging.getLogger('wrrf.access').setLevel(logging.NOTSET)
    return out


# ============================================================================================== the detectors work
@pytest.mark.parametrize('text', ['Cal Games 2026', 'Calgames', 'CALGAMES', 'Cal-Games', 'calGames', 'the CalGame day'])
def test_the_calgames_detector_flags_wrong_spellings(text):
    assert naming_problems(text), text


@pytest.mark.parametrize('text', ['CalGames 2026', 'Visit calgames.org for the packet', 'write to calgames@wrrf.org',
                                  'a CalGames team', '#calgames', 'wrrf.org/calgames'])
def test_the_calgames_detector_allows_the_real_forms(text):
    assert naming_problems(text) == [], naming_problems(text)


def test_the_name_detector_catches_the_usual_slips():
    assert naming_problems('Western Regional Robotics Forum')
    assert naming_problems('western region robotics forum')
    assert naming_problems('the WRRF conference')
    assert naming_problems('Wrrf')
    assert naming_problems('Western Region Robotics Forum (WRRF) runs CalGames 2027 and the WRRF Conference.') == []


@pytest.mark.parametrize('text', [
    'an unforgettable celebration of innovation', 'a world-class event', 'in order to join', 'and much more',
    'students are the beneficiaries', 'support the less fortunate', 'countless students', 'it changes lives',
    'we are passionate about robotics', 'cutting-edge tools',
])
def test_the_tone_detector_flags_hype_filler_charity_and_unmeasured_claims(text):
    assert tone_problems(text), text


@pytest.mark.parametrize('text', [
    '40 teams, October 16 to 18, Woodside High School.', 'Students run the field as volunteers and operators.',
    'Donations are tax deductible to the extent the law allows.', 'The charitable purpose is STEM education.',
    'Wow, that was loud!',     # exclamation points are NOT banned by WRRF's documents
])
def test_the_tone_detector_leaves_plain_wrrf_voice_alone(text):
    assert tone_problems(text) == [], tone_problems(text)


# ================================================================================================ naming rules
def test_default_copy_follows_the_naming_rules():
    bad = []
    for where, key, text, _ in iter_copy():
        for p in naming_problems(text):
            bad.append(f'{where}: {p}')
    assert not bad, 'Standards section 1 (our name):\n' + '\n'.join(sorted(set(bad))[:40])


def test_rendered_pages_follow_the_naming_rules(pages):
    bad = []
    for path, html in pages.items():
        for p in naming_problems(main_text(html) + ' ' + meta_description(html)):
            bad.append(f'{path}: {p}')
    assert not bad, 'Standards section 1 (our name):\n' + '\n'.join(sorted(set(bad))[:40])


def test_headings_name_an_event_with_the_year_after_it(pages):
    bad = []
    for path, html in pages.items():
        for h in re.findall(r'<h[1-3]\b[^>]*>(.*?)</h[1-3]>', html, re.S):
            if YEAR_FIRST.search(plain(h)):
                bad.append(f'{path}: {plain(h)}')
    assert not bad, 'Standards section 1: name the year after the event (CalGames 2027):' + chr(10) + chr(10).join(bad)


def test_the_full_name_comes_before_the_abbreviation_on_every_page(pages):
    """Document order, header included: the logo's accessible name is the first mention on every page."""
    bad = []
    for path, html in pages.items():
        text = html_mod.unescape(re.sub(r'<[^>]+>', lambda m: ' ' + ' '.join(
            re.findall(r'(?:alt|aria-label)="([^"]*)"', m.group(0))) + ' ', re.sub(r'<head\b.*?</head>', ' ', html, flags=re.S | re.I)))
        first_abbr = re.search(r'\bWRRF\b', text)
        first_full = text.find(FULL_NAME)
        if first_abbr and not (0 <= first_full < first_abbr.start()):
            bad.append(path)
    assert not bad, f'"WRRF" appears before "{FULL_NAME}" on: {bad}'


def test_the_header_logo_names_the_organisation_in_full():
    from app import content
    assert FULL_NAME in content.DEFAULTS['layout_logo_alt']


@pytest.mark.parametrize('path', ['/', '/about'])
def test_the_entry_pages_introduce_the_organisation_in_full_in_their_search_description(pages, path):
    """A search snippet or link preview is read on its own, away from the logo: the entry pages spell the name out."""
    d = meta_description(pages[path])
    assert d, path
    if 'WRRF' in d:
        assert FULL_NAME in d and d.index(FULL_NAME) < d.index('WRRF'), d


# ================================================================================================== tone rules
def test_default_copy_has_no_hype_filler_charity_framing_or_unmeasured_claims():
    bad = []
    for where, key, text, _ in iter_copy():
        if exempt(key):
            continue
        for p in tone_problems(text):
            bad.append(f'{where}: {p}')
    assert not bad, 'Standards section 6 and Social Media Guidelines section 4:\n' + '\n'.join(sorted(set(bad))[:40])


def test_rendered_pages_have_no_hype_filler_charity_framing_or_unmeasured_claims(pages):
    bad = []
    for path, html in pages.items():
        if path in TONE_EXEMPT_PATHS:
            continue
        for p in tone_problems(main_text(html) + ' ' + meta_description(html)):
            bad.append(f'{path}: {p}')
    assert not bad, 'Standards section 6 and Social Media Guidelines section 4:\n' + '\n'.join(sorted(set(bad))[:40])


# ======================================================================================= the concise-pages rule
def test_no_text_block_is_longer_than_60_words():
    bad = []
    for where, key, text, _ in iter_copy():
        if exempt(key):
            continue
        n = words(text)
        if n > BLOCK_WORD_LIMIT:
            bad.append(f'{where}: {n} words')
    assert not bad, f'Page economy: a text block is at most about {BLOCK_WORD_LIMIT} words:\n' + '\n'.join(bad[:40])


def test_no_lede_is_longer_than_35_words():
    bad = []
    for where, key, text, kind in iter_copy():
        if exempt(key):
            continue
        if re.search(r'_(?:lead|lede)$', key) and words(text) > LEDE_WORD_LIMIT:
            bad.append(f'{where}: {words(text)} words')
    assert not bad, f'Page economy: a lede is at most {LEDE_WORD_LIMIT} words:\n' + '\n'.join(bad)


def test_ledes_marked_lead_inside_html_blocks_are_short_too():
    from app import content
    bad = []
    for b in content.CONTENT_BLOCKS:
        if b['type'] != 'html' or exempt(b['key']):
            continue
        for m in re.finditer(r'<p class="lead">(.*?)</p>', b['value'], re.S):
            if words(plain(m.group(1))) > LEDE_WORD_LIMIT:
                bad.append(f'{b["key"]}: {words(plain(m.group(1)))} words')
    assert not bad, '\n'.join(bad)


def test_no_public_page_is_a_wall_of_text(pages):
    bad = []
    for path, html in pages.items():
        if path in WORD_LIMIT_EXEMPT:
            continue
        n = words(main_text(html))
        limit = WORD_LIMIT_OVERRIDES.get(path, (PAGE_WORD_LIMIT, ''))[0]
        if n > limit:
            bad.append(f'{path}: {n} words of body copy (limit about 350, hard stop {limit})')
    assert not bad, 'Page economy:\n' + '\n'.join(bad)


def test_the_word_limit_allowances_are_real_pages_with_a_reason():
    from app.routes.resources import PUBLIC_PATHS
    assert set(WORD_LIMIT_EXEMPT) | set(WORD_LIMIT_OVERRIDES) <= set(PUBLIC_PATHS)
    assert all(reason for _, reason in WORD_LIMIT_OVERRIDES.values())
    assert all(WORD_LIMIT_EXEMPT.values())
    assert TONE_EXEMPT_PATHS <= set(PUBLIC_PATHS)


def test_the_body_copy_counter_ignores_navigation_forms_and_scripts():
    html = ('<main><nav>Home About Contact</nav><h1>Title here</h1><p>Two words</p><form><label>Name</label>'
            '<select><option>One</option></select></form><script>var x = 1;</script>'
            '<div class="visually-hidden">hidden words</div><svg><title>icon</title></svg></main>')
    assert main_text(html) == 'Title here Two words'


# ============================================================================================= the tagline rule
TAGLINE = re.compile(r'Empowering\s+Robotics', re.I)
TAGLINE_SCAN = ('app', 'public', 'ops')
TAGLINE_SUFFIXES = {'.py', '.html', '.js', '.css', '.svg', '.json', '.txt', '.md', '.toml', '.yml', '.yaml', '.cfg', '.ini'}


def _tagline_files():
    for top in TAGLINE_SCAN:
        base = ROOT / top
        if not base.exists():
            continue
        for p in base.rglob('*'):
            if p.is_file() and p.suffix.lower() in TAGLINE_SUFFIXES and '__pycache__' not in p.parts:
                yield p
    for p in ROOT.glob('*'):
        if p.is_file() and p.suffix.lower() in TAGLINE_SUFFIXES:
            yield p


def test_the_proposed_tagline_is_never_hard_coded():
    """It is a proposal the Board has not approved. It lives in the block footer_tagline and nowhere else."""
    bad = []
    for p in _tagline_files():
        text = p.read_text(encoding='utf-8', errors='replace')
        in_superseded = False
        for i, line in enumerate(text.splitlines(), 1):
            if line.startswith('SUPERSEDED = {'):
                in_superseded = True
            elif in_superseded and line.startswith('}'):
                in_superseded = False
            if not TAGLINE.search(line):
                continue
            rel = p.relative_to(ROOT).as_posix()
            # A SUPERSEDED table lists old defaults so an unedited site moves to the current text: it is migration data.
            if in_superseded and rel.startswith('app/content/'):
                continue
            # The allowed places: the default of the footer_tagline block itself (the line after its key) and the two
            # home hero heading blocks (owner decision: the hero heading reads "Empowering Robotics" + "Communities").
            if rel in ('app/content/core.py', 'app/content/home.py'):
                before = ' '.join(text.splitlines()[max(0, i - 3):i])
                if "'footer_tagline'" in before or "'home_hero_title" in before:
                    continue
            bad.append(f'{rel}:{i}: {line.strip()[:100]}')
    assert not bad, ('"Empowering Robotics Communities" is a proposal; keep it only in the footer_tagline block '
                     '(and never split across two blocks):\n' + '\n'.join(bad))


def test_the_tagline_appears_on_a_page_only_inside_the_footer_tagline(pages):
    bad = []
    for path, html in pages.items():
        stripped = re.sub(r'<p class="footer-tagline">.*?</p>', '', html, flags=re.S)
        if path == '/':
            stripped = re.sub(r'<h1 class="display">.*?</h1>', '', stripped, flags=re.S)  # the hero heading is the owner's choice
        if TAGLINE.search(re.sub(r'<[^>]+>', ' ', stripped)):
            bad.append(path)
    assert not bad, f'the proposed tagline shows outside the footer on: {bad}'


def test_the_tagline_is_one_editable_block_and_clearly_a_proposal():
    from app import content
    b = content.BY_KEY['footer_tagline']
    assert b['type'] == 'text'
    assert 'proposed' in b['label'].lower() and 'not yet approved' in b['label'].lower()
    # ... and no other block default repeats it, whole or in two halves.
    others = [k for k, v in content.DEFAULTS.items() if k not in ('footer_tagline', 'home_hero_title') and TAGLINE.search(v)]
    assert not others, others
