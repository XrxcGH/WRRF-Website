"""Editable strings for the pages the cms agent owns: staff sign-in, error pages (the helper links;
headings and texts are core.py's error_* blocks) and custom pages (/p/<slug>).

Also the site-wide pieces the cms agent runs: the email switch ('emails_live': while off, no address is a mailto:
link anywhere; app/views.py), the removal-request line under every photo gallery (partials/gallery-removal.html), and
the document adoption-status wording on the Document Library (routes/resources.py, migrations/110_doc_status.py)."""

STAFF = 'Staff Sign-In'
ERRORS = 'Search and errors'
PAGES = 'Custom Pages'
GLOBAL = 'Global'
RESOURCES = 'Resources'

BLOCKS = [
    ('meta_staff_login_title', STAFF, 'Browser tab title', 'text', 'Staff Sign-In'),
    ('meta_staff_login_description', STAFF, 'Search engine description', 'textarea',
     'Sign in to the WRRF staff area.'),
    ('staff_login_eyebrow', STAFF, 'Small label above the heading', 'text', 'Staff area'),
    ('staff_login_title', STAFF, 'Heading', 'text', 'Sign in to edit the WRRF website'),
    ('staff_login_text', STAFF, 'Text under the heading', 'textarea',
     'For WRRF board members, staff, and volunteers with an account. Everything on the public site is edited here.'),
    {'key': 'staff_login_points', 'page': STAFF, 'label': 'What the staff area is for (short points)', 'type': 'list',
     'schema': [{'name': 'text', 'label': 'Point', 'type': 'text'}],
     'value': [{'text': 'Edit every page, list, and image'},
               {'text': 'Publish events, people, and documents'},
               {'text': 'Answer contact form messages'}]},
    ('staff_login_form_title', STAFF, 'Form heading', 'text', 'Sign in'),
    ('staff_login_email_label', STAFF, 'Email field label', 'text', 'Email'),
    ('staff_login_password_label', STAFF, 'Password field label', 'text', 'Password'),
    ('staff_login_button', STAFF, 'Sign-in button', 'text', 'Sign in'),
    ('staff_login_back', STAFF, 'Link back to the public site', 'text', 'Back to the public site'),
    ('staff_login_help', STAFF, 'Help under the form', 'textarea',
     'Forgot your password, or need an account? Ask a WRRF administrator to issue a temporary password. '
     'Sign-in pauses for a few minutes after several failed attempts.'),

    ('error_help_title', ERRORS, 'Error pages: heading above the helpful links', 'text', 'Where to next?'),
    ('error_search_label', ERRORS, 'Error pages: search box label', 'text', 'Search the site'),
    {'key': 'error_help_links', 'page': ERRORS, 'label': 'Error pages: helpful links', 'type': 'list',
     'hint': 'Shown on "page not found" and the other error pages.',
     'schema': [{'name': 'label', 'label': 'Link text', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'},
                {'name': 'note', 'label': 'One-line note', 'type': 'text'}],
     'value': [{'label': 'Home', 'url': '/', 'note': 'What WRRF does and what is coming up'},
               {'label': 'CalGames', 'url': '/calgames', 'note': 'The off-season robotics competition'},
               {'label': 'WRRF Conference', 'url': '/conference', 'note': 'Workshops for students and mentors'},
               {'label': 'Calendar', 'url': '/calendar', 'note': 'Dates and deadlines'},
               {'label': 'Contact', 'url': '/contact', 'note': 'Ask us anything'}]},

    ('custom_page_home_crumb', PAGES, 'Page head: first breadcrumb link', 'text', 'Home'),
    {'key': 'custom_page_image', 'page': PAGES, 'label': 'Page head: picture for pages without their own header image',
     'type': 'image', 'value': '',
     'hint': 'Shown beside the heading of every custom page that has no header image. Empty: brand artwork.'},
    ('custom_page_image_alt', PAGES, 'Page head: picture description (alt text)', 'text', ''),
    ('custom_page_toc_title', PAGES, 'Beside the text: heading above the list of sections', 'text', 'On this page'),
    ('custom_page_more_title', PAGES, 'Beside the text: heading above links to other custom pages', 'text',
     'More From WRRF'),
    {'key': 'custom_page_cta_title', 'page': PAGES, 'label': 'Closing band: heading', 'type': 'text',
     'value': 'Questions about this page?', 'hint': 'Leave the heading empty to hide the closing band.'},
    ('custom_page_cta_text', PAGES, 'Closing band: one line under the heading', 'text',
     'Write to the WRRF team and we will point you the right way.'),
    ('custom_page_cta_label', PAGES, 'Closing band: button text', 'text', 'Contact WRRF'),
    ('custom_page_cta_url', PAGES, 'Closing band: button link', 'url', '/contact'),
    ('custom_page_draft_note', PAGES, 'Banner staff see on a draft page', 'text',
     'Draft: only signed-in staff can see this page. Publish it under Staff, Custom Pages.'),

    # ---- WRRF email addresses (owner, 2026-11-11: no address is live yet; every one is a proposal)
    ('emails_live', GLOBAL, 'Email addresses: WRRF email addresses are live', 'toggle', 'off',
     'Off until Google Workspace is set up and a test message reaches every address in this group. While off, '
     'addresses show as plain text with no email link, and every email button opens the contact form instead. '
     'One switch covers every address except the safety address, which has its own switch.'),
    ('emails_pending_note', GLOBAL, 'Email addresses: note shown while they are not live', 'text',
     'These addresses are not active yet. The contact form reaches us today.',
     'Shown once beside the list of addresses on the Contact page while "WRRF email addresses are live" is off.'),
    ('emails_form_button', GLOBAL, 'Email addresses: button text used instead of an address while they are not live',
     'text', 'Use the contact form',
     'A button that would show an address (and open a mail program) shows this and opens the contact form instead.'),

    # ---- photo galleries (Media Consent and Opt-Out Procedure, SOP-007, section 4)
    ('gallery_removal_text', GLOBAL, 'Photo galleries: line under every gallery', 'text',
     'See yourself or your child in a photo?'),
    ('gallery_removal_link', GLOBAL, 'Photo galleries: removal request link text', 'text', 'Ask us to remove it'),
    ('gallery_removal_url', GLOBAL, 'Photo galleries: removal request link', 'url', '/contact?topic=photos#message',
     'The Contact form with the "Media or photo removal" topic picked.'),
    ('gallery_removal_promise', GLOBAL, 'Photo galleries: removal time WRRF commits to', 'text', '',
     'Leave blank until the Board adopts a time. The draft Media Consent and Opt-Out Procedure proposes two business '
     'days. Write the whole sentence, for example "We remove photos within two business days."'),

    # ---- document library: adoption status (Staff > Documents sets it per file)
    ('documents_status_draft', RESOURCES, 'Document status: chip on a draft', 'text', 'Draft for Board Adoption'),
    ('documents_status_superseded', RESOURCES, 'Document status: chip on a superseded file', 'text', 'Superseded'),
    ('documents_status_adopted', RESOURCES, 'Document status: word before the adoption date', 'text', 'Adopted'),
    ('documents_status_filed', RESOURCES, 'Document status: chip on a filed document', 'text', 'Filed'),
    ('documents_drafts_folder', RESOURCES, 'Document status: folder name for governing drafts', 'text',
     'Drafts for Board Adoption',
     'Drafts filed under Governing Documents and Policies are listed under this name instead, so only adopted '
     'documents ever appear under that heading.'),
    ('documents_superseded_folder', RESOURCES, 'Document status: folder name for superseded governing files', 'text',
     'Superseded Documents'),
    ('documents_reference_folder', RESOURCES, 'Document status: folder name for reference files filed under governance',
     'text', 'Reference Documents',
     'Reference files filed under Governing Documents and Policies are listed under this name instead. They show no chip.'),
]

SUPERSEDED = {
    # On Contact the note is the footnote under rows that already open the form; it ends on what works today.
    'emails_pending_note': ['These addresses are not active yet. Please use the contact form.'],
    'error_help_title': ['Where to next'],
    'meta_staff_login_title': ['Staff sign in'],
    'staff_login_text': ['For WRRF board members, staff and volunteers with an account. '
                         'Everything on the public site is edited here.'],
    'staff_login_points': [[{'text': 'Edit every page, list and image'},
                            {'text': 'Publish events, people and documents'},
                            {'text': 'Answer contact form messages'}]],
    'custom_page_draft_note': ['Draft: only signed-in staff can see this page. Publish it under Staff, Custom pages.'],
}
