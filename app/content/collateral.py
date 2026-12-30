"""Printable sheets: the volunteer flyer (/volunteer/flyer) and the sponsor one-pager (/sponsor/one-pager).

Hidden until staff turn on `flyer_open` (Volunteer group). Both sheets are built from the blocks the Volunteer page
and the Sponsor WRRF band already use, so a fact is never typed twice: the headline, summary, numbers, roles and
steps come from Volunteer; the summary, ways to give and sponsor commitments from the Sponsor WRRF page (app/content/sponsor.py)
and the tax ID from Global; the WRRF numbers and the mission line from Home and About. The blocks here hold only what is particular to paper: the
call to scan, the QR targets and the print instructions. Each QR code is drawn on the server as inline SVG and
points only at a page of this site (SITE_URL plus a path). There is no public QR address.

Keys start with `flyer_`, `onepager_` or `collateral_` so site search never indexes sheet text as a page.
"""

VOL = 'Volunteer'
CONTACT = 'Contact'
GLOBAL = 'Global'

_PATH_HINT = ('A path on this site only, starting with / (for example /volunteer#signup). The QR code always points '
              'at this website; links to other sites are refused.')

BLOCKS = [
    ('flyer_open', VOL, 'Publish the printable volunteer flyer and sponsor one-pager', 'toggle', 'off',
     'Off: both sheets are a staff preview (/volunteer/flyer and /sponsor/one-pager) and nothing links to them. On: '
     'the Volunteer page links to the flyer. The sheets reuse the Volunteer and Sponsor WRRF text, so check that '
     'text first. Never add photos of identifiable students to a sheet.'),
    ('meta_volunteer_flyer_title', VOL, 'Printable flyer: browser tab title', 'text', 'Volunteer Flyer'),
    ('meta_volunteer_flyer_description', VOL, 'Printable flyer: search engine description', 'textarea',
     'A printable flyer that invites people to volunteer at WRRF events, with a code to scan.'),
    ('flyer_link_label', VOL, 'Printable flyer: link text on the Volunteer page', 'text', 'Printable flyer'),
    ('flyer_headline', VOL, 'Printable flyer: headline (blank uses the Volunteer page heading)', 'text', ''),
    ('flyer_subline', VOL, 'Printable flyer: line under the headline (blank uses the page head summary)',
     'textarea', ''),
    ('flyer_show_stats', VOL, 'Printable flyer: show the numbers', 'toggle', 'on'),
    ('flyer_show_roles', VOL, 'Printable flyer: show the roles', 'toggle', 'on'),
    ('flyer_show_steps', VOL, 'Printable flyer: show the "how to join" steps', 'toggle', 'on'),
    ('flyer_scan_text', VOL, 'Printable flyer: words beside the QR code', 'text', 'Scan to sign up'),
    ('flyer_qr_path', VOL, 'Printable flyer: page the QR code opens', 'text', '/volunteer#signup', _PATH_HINT),

    ('meta_sponsor_one_pager_title', CONTACT, 'Sponsor one-pager: browser tab title', 'text', 'Sponsor One-Pager'),
    ('meta_sponsor_one_pager_description', CONTACT, 'Sponsor one-pager: search engine description', 'textarea',
     'A printable page about sponsoring WRRF, with a code to scan.'),
    ('onepager_link_label', CONTACT, 'Sponsor one-pager: link text', 'text', 'Printable one-pager'),
    ('onepager_show_mission', CONTACT, 'Sponsor one-pager: show the mission line from About', 'toggle', 'on'),
    ('onepager_show_stats', CONTACT, 'Sponsor one-pager: show the WRRF numbers from Home', 'toggle', 'on'),
    ('onepager_stats_title', CONTACT, 'Sponsor one-pager: numbers heading', 'text', 'WRRF at a Glance'),
    ('onepager_scan_text', CONTACT, 'Sponsor one-pager: words beside the QR code', 'text',
     'Scan to start a conversation'),
    ('onepager_qr_path', CONTACT, 'Sponsor one-pager: page the QR code opens', 'text', '/contact/sponsor', _PATH_HINT),

    # ---- screen-only tools above each sheet (never printed)
    ('collateral_print_help', GLOBAL, 'Printable sheets: print instructions (screen only)', 'textarea',
     'Print with your browser: Ctrl+P, or Command+P on a Mac. The sheet fits Letter and A4 paper and reads well in '
     'black and white.'),
    ('collateral_layout_label', GLOBAL, 'Printable sheets: label before the layout choice', 'text', 'Layout'),
    ('collateral_full_label', GLOBAL, 'Printable sheets: one sheet per page', 'text', 'One per page'),
    ('collateral_half_label', GLOBAL, 'Printable sheets: two half-page flyers per page', 'text', 'Two per page'),
    ('collateral_cut_label', GLOBAL, 'Printable sheets: label on the cut line (read by screen readers)', 'text',
     'Cut here'),
    {'key': 'collateral_codes', 'page': GLOBAL, 'label': 'Print codes (staff only): QR codes for signs and handouts',
     'type': 'list',
     'hint': 'The codes listed on Staff > Print Codes, ready to save or print for signs. Paths on this site only.',
     'schema': [{'name': 'label', 'label': 'What the code opens', 'type': 'text'},
                {'name': 'path', 'label': 'Path on this site (starts with /)', 'type': 'text'}],
     'value': [{'label': 'Volunteer Sign-Up', 'path': '/volunteer#signup'},
               {'label': 'CalGames', 'path': '/calgames'},
               {'label': 'Workshop Series', 'path': '/conference'},
               {'label': 'Event Calendar', 'path': '/calendar'},
               {'label': 'Sponsor WRRF', 'path': '/contact/sponsor'},
               {'label': 'Contact', 'path': '/contact'}]},
]
