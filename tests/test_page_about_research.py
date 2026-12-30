"""About: research items E1 (nonprofit facts panel), E2 (public filings) and E3 (policies list with status).

* E1: the facts are the verified ones (legal name, legal form, incorporated June 2, 2003, IRS 501(c)(3)); the EIN is the
  Global Tax ID block; the four agency lookups are the one list shared with the Public Records page (records_verify),
  linked to each agency's own page, each with its status and the date WRRF last checked.
* E2: the filings line and files appear only once public files exist in the governance folder (no empty shelf).
* E3: only a policy whose status is 'adopted' (with a date) is shown as adopted; drafts sit under one
  'Draft for Board adoption' label (the document library's status chip block, reused); the 2010 non-discrimination policy is shown as dated, not adopted.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from page_support import main_html, set_list, visible_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VERIFIED_HOSTS = ('irs.gov', 'ca.gov', 'evokeplatform.com')


def _about(client) -> str:
    r = client.get('/about')
    assert r.status_code == 200
    return main_html(r.get_data(as_text=True))


def _section(body: str, anchor: str) -> str:
    start = body.index(f'id="{anchor}"')
    return body[start:body.index('</section>', start)]


# ------------------------------------------------------------------ E1 nonprofit facts
def test_facts_panel_states_only_verified_facts(client):
    facts = _section(_about(client), 'policies')
    panel = facts[facts.index('id="facts"'):facts.index('id="policy-list"')]
    text = visible_text(panel)
    for fact in ('Western Region Robotics Forum, Inc.', 'California nonprofit public benefit corporation',
                 'June 2, 2003', '501(c)(3)', '57-1167186'):
        assert fact in text, fact
    assert 'founded 2003' not in text.lower() and 'no paid staff' not in text.lower()


def test_ein_row_reads_the_tax_id_block_and_hides_when_blank(app):
    from app import cms_store, content
    rows = content.LISTS['about_legal_facts']
    assert not any('57-1167186' in r['text'] for r in rows)   # never retyped
    with app.app_context():
        cms_store.save_block('tax_id', '', None)
    panel = _section(_about(app.test_client()), 'policies')
    assert '<dt>EIN</dt>' not in panel


def test_agency_links_are_the_shared_records_list(client):
    from app import content
    checks = [r for r in content.LISTS['records_verify'] if r.get('agency') and r.get('url')]
    assert len(checks) == 4
    panel = _section(_about(client), 'policies')
    # the link also carries card-link since the Fable 5.2 visual pass (about-16: the whole tile is the hit area)
    links = re.findall(r'<a class="(?:card-link )?about-verify-link" href="([^"]+)" rel="noopener">', panel)
    assert links == [r['url'] for r in checks]
    for url in links:
        assert url.startswith('https://') and any(h in url for h in VERIFIED_HOSTS), url
    assert panel.count('chip--open') >= 4    # each agency's status at the last check
    assert 'Last checked' in panel


def test_about_defines_no_second_copy_of_the_agency_list():
    from app.content import about
    keys = [b['key'] if isinstance(b, dict) else b[0] for b in about.BLOCKS]
    assert not [k for k in keys if 'verify' in k and k != 'about_verify_checked_label']


# ------------------------------------------------------------------ E2 public filings
def test_no_filings_shelf_until_files_exist(client):
    body = _about(client)
    assert 'about-filings-text' not in body and 'about-docs' not in body


def test_filings_line_appears_with_public_files(app):
    from app import db
    with app.app_context():
        cat = db.scalar("SELECT id FROM doc_categories WHERE slug = 'governance'")
        db.run("INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at, "
               "status, adopted_on) VALUES (?, 'IRS determination letter', 'x.pdf', 'letter.pdf', 'application/pdf', 1200, "
               "'public', '2026-01-01', 'adopted', '2026-01-01')", [cat])
    body = _about(app.test_client())
    assert 'about-filings-text' in body and 'IRS determination letter' in body


# ------------------------------------------------------------------ E3 policies list
def test_drafts_share_one_label_and_nothing_claims_adoption(client):
    from app import content
    draft_chip = content.BY_KEY['documents_status_draft']['value']    # the document library's own status chip
    assert draft_chip.lower() == 'draft for board adoption'
    panel = _section(_about(client), 'policies')
    policies = panel[panel.index('id="policy-list"'):]
    assert policies.count(draft_chip) == 1
    drafts = policies[policies.index('about-policy-drafts'):]
    for name in ('Code of Conduct', 'Youth Protection', 'Conflict of Interest', 'Whistleblower Protection',
                 'Photo and Media Release', 'Privacy'):
        assert f'>{name}<' in drafts, name
    assert 'Adopted' not in visible_text(panel)
    assert 'Dated June 24, 2010' in visible_text(policies)
    assert 'Adopted June 24, 2010' not in visible_text(_about(client))


def test_a_policy_shows_as_adopted_only_with_status_and_date(app):
    set_list(app, 'about_policy_list', [
        {'icon': 'shield', 'title': 'Youth Protection', 'status': 'adopted', 'date': 'January 9, 2027', 'url': ''},
        {'icon': 'clipboard', 'title': 'Conflict of Interest', 'status': 'adopted', 'date': '', 'url': ''},
        {'icon': 'lock', 'title': 'Privacy', 'status': 'draft', 'date': '', 'url': '/privacy'},
    ])
    policies = _about(app.test_client())
    policies = policies[policies.index('id="policy-list"'):]
    text = visible_text(policies)
    assert 'Adopted January 9, 2027' in text
    drafts = policies[policies.index('about-policy-drafts'):]
    assert '>Conflict of Interest<' in drafts            # "adopted" without a date stays under the draft label
    assert 'href="/privacy"' in drafts


def test_policy_rows_link_to_their_summaries(client):
    body = _about(client)
    policies = body[body.index('id="policy-list"'):]
    assert 'href="#code-of-conduct"' in policies and 'href="#non-discrimination"' in policies
    assert 'id="code-of-conduct"' in body and 'id="non-discrimination"' in body


def test_sponsor_links_on_about_go_to_the_sponsor_page(client):
    give = _section(_about(client), 'give')
    assert 'href="/contact/sponsor"' in give and 'href="/contact#sponsor"' not in give


def test_files_pass_brand_rules():
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    assert 'letter-spacing' not in css and not re.search(r'#[0-9a-fA-F]{3,8}\b', css)
    for rel in ('app/templates/pages/about.html', 'app/content/about.py'):
        text = (ROOT / rel).read_text(encoding='utf-8')
        assert not re.search('[–—]|&mdash;|&ndash;', text), rel
