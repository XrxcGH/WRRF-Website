"""Public Records (/records): the financials and records shelf, HIDDEN until 'financials_open' is switched on.

Owner (2026-11-11): records can be supplied but will take time, so this stays an editable, hidden page until real
documents exist. The four standing checks (IRS, Secretary of State, Attorney General Registry, Franchise Tax Board) are
current, and a "verify WRRF's status" row linking to each agency's own lookup is allowed.

Sources: Bylaws (Draft) 9.5 (the exemption application, determination letter and the last three annual returns are
open to public inspection on request), State and Federal Registrations Record sections 1 and 5 (Form 990-N, incorporated
June 2, 2003; publish the documents and point requesters at the page), Annual Filing and Compliance Calendar, Website
Plan section 3 (IRC 6104(d)).

Rules kept here:
* A shelf row without a link says it is available on request (true: the law requires it); nothing is invented.
* The records custodian and the response time are PROPOSALS until the Board names them.
* Public files in the document library folder named in 'records_category' are listed automatically.
* Requests use the contact form topic "Records request" (contact.py), which also appears only while this is on.
"""

PAGE = 'About'

BLOCKS = [
    ('financials_open', PAGE, 'Publish the Public Records page', 'toggle', 'off',
     'Before switching on: the Board decides what WRRF posts and names the records custodian, and the first documents '
     'are uploaded. Switching on also adds the "Records request" topic to the contact form and a link on About.'),
    ('meta_records_title', PAGE, 'Records page: browser tab title', 'text', 'Public Records'),
    ('meta_records_description', PAGE, 'Records page: search engine and link preview description', 'textarea',
     'Filings and governing documents of the Western Region Robotics Forum, a California 501(c)(3), and how to ask '
     'for a copy.'),

    # ---- page head
    ('records_crumb_home', PAGE, 'Records page: breadcrumb, first item', 'text', 'Home'),
    ('records_crumb_about', PAGE, 'Records page: breadcrumb, second item', 'text', 'About'),
    ('records_eyebrow', PAGE, 'Records page: small label above the heading', 'text', 'Transparency'),
    ('records_title', PAGE, 'Records page: heading', 'text', 'Public Records'),
    ('records_summary', PAGE, 'Records page: one-line summary', 'textarea',
     'WRRF\'s filings and governing documents, how to check our status, and how to ask for a copy.'),

    # ---- shelf
    ('records_shelf_title', PAGE, 'Records page: shelf, heading', 'text', 'Filings and Governing Documents'),
    {'key': 'records_shelf', 'page': PAGE, 'label': 'Records page: shelf', 'type': 'list',
     'hint': 'One row per record. Add the link (a document library file or an agency page) when it is posted; a row '
             'without a link says "Available on request". Never post donor names.',
     'schema': [{'name': 'title', 'label': 'Record', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (optional, for example 2025 return)', 'type': 'text'},
                {'name': 'url', 'label': 'Link (optional)', 'type': 'url'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'}],
     'value': [
         {'title': 'IRS Determination Letter', 'text': 'Confirms WRRF\'s 501(c)(3) status.', 'as_of': '', 'url': '',
          'icon': 'award'},
         {'title': 'Annual IRS Returns', 'text': 'Form 990-N, the three most recent years.', 'as_of': '', 'url': '',
          'icon': 'document'},
         {'title': 'Articles of Incorporation', 'text': 'Filed in California on June 2, 2003.', 'as_of': '', 'url': '',
          'icon': 'clipboard'},
         {'title': 'Bylaws', 'text': 'How WRRF is governed.', 'as_of': '', 'url': '', 'icon': 'book'},
     ]},
    ('records_on_request', PAGE, 'Records page: label for a record without a link', 'text', 'Available on request'),
    ('records_category', PAGE, 'Records page: document library folder to list (folder short name)', 'text',
     'governance',
     'Public files in this folder are listed under the shelf. "governance" is the Governing Documents and Policies '
     'folder.'),
    ('records_library_title', PAGE, 'Records page: files from the library, heading', 'text', 'In the Document Library'),

    # ---- verify our status
    ('records_verify_title', PAGE, 'Records page: check our status, heading', 'text', 'Check our status yourself'),
    ('records_verify_text', PAGE, 'Records page: check our status, one line', 'text',
     'Each agency keeps its own public record. Search for Western Region Robotics Forum.'),
    {'key': 'records_verify', 'page': PAGE, 'label': 'Records page: agency lookups', 'type': 'list',
     'hint': "Links to each agency's own lookup page. Update the status after each yearly check. Checked November 12, 2026: "
             "the Attorney General page (linked from oag.ca.gov) and the Franchise Tax Board entity status letter page open; "
             "the IRS and Secretary of State pages turn away automated requests but are the agencies' own lookup addresses. "
             "The California Attorney General row is also the Donate page's Registry link (the Registry Search Tool "
             "that oag.ca.gov/charities links to; the old rct.doj.ca.gov search is gone), so keep the word "
             "Attorney General in its agency name.",
     'schema': [{'name': 'agency', 'label': 'Agency', 'type': 'text'},
                {'name': 'text', 'label': 'What it shows', 'type': 'text'},
                {'name': 'status', 'label': 'Status at the last check', 'type': 'text'},
                {'name': 'url', 'label': 'Lookup link', 'type': 'url'}],
     'value': [
         {'agency': 'Internal Revenue Service', 'text': 'Federal tax-exempt status', 'status': 'Current',
          'url': 'https://apps.irs.gov/app/eos/'},
         {'agency': 'California Attorney General', 'text': 'Registry of Charities and Fundraisers', 'status': 'Current',
          'url': 'https://ca-rcf.evokeplatform.com/app/publicPortal/verification'},
         {'agency': 'California Secretary of State', 'text': 'Nonprofit corporation status', 'status': 'Current',
          'url': 'https://bizfileonline.sos.ca.gov/search/business'},
         {'agency': 'Franchise Tax Board', 'text': 'State entity status letter', 'status': 'Current',
          'url': 'https://webapp.ftb.ca.gov/eletter/'},
     ]},
    ('records_verify_link', PAGE, 'Records page: agency lookup link text', 'text', 'Look us up'),
    ('records_verify_asof', PAGE, 'Records page: date of the last status check', 'text', 'November 2026'),

    # ---- ask for a copy
    ('records_request_title', PAGE, 'Records page: ask for a copy, heading', 'text', 'Ask for a copy'),
    ('records_request_text', PAGE, 'Records page: ask for a copy, text', 'textarea',
     'Use the contact form and pick Records request. Name the record and the years you need.'),
    ('records_request_button', PAGE, 'Records page: ask for a copy, button text', 'text', 'Request a record'),
    ('records_custodian_label', PAGE, 'Records page: custodian, label', 'text', 'Records custodian'),
    ('records_custodian', PAGE, 'Records page: custodian (proposed)', 'text', 'The Secretary',
     'Proposed: the Board names the custodian. A role, never a personal email address.'),
    ('records_response_label', PAGE, 'Records page: response time, label', 'text', 'Response time'),
    ('records_response', PAGE, 'Records page: response time (proposed)', 'text', 'Within 30 days of a written request',
     'Proposed: the Board confirms the response clock. Federal rules allow at most 30 days for a written request.'),
    ('records_image', PAGE, 'Records page: picture beside the request', 'image', '', 'Optional. Leave empty to show brand artwork.'),
    ('records_image_alt', PAGE, 'Records page: picture description (alt text)', 'text', ''),
]
