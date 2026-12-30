"""Accessibility (/accessibility): the website's accessibility TARGET, how to ask for an accommodation at an event,
and how to report a barrier on the site.

Sources (WRRF library): Website Plan section 3 (target WCAG 2.2 Level AA: contrast, alt text, headings, keyboard use,
captions on videos), Non-Discrimination and Equal Opportunity Policy section 3 (reasonable accommodation; v1.0, DRAFT
FOR BOARD ADOPTION), CalGames 2026 Facility and Site Plan (venue access is checked per venue; the facts belong on the
CalGames page, so this page only links there).

Rules kept here:
* WCAG 2.2 AA is a TARGET. Never claim the site conforms: it has not been audited. The page says so in plain
  words, and no copy promises an audit.
* The known-issues list starts EMPTY and stays hidden while empty. Fill it only from a real keyboard and screen
  reader check of the live site.
* The accommodation steps summarize a draft policy until 'accessibility_policy_adopted' is on.
* No new address: 'accessibility_email' is blank, so the primary contact address (Global) is used.
"""

PAGE = 'Privacy'

BLOCKS = [
    ('meta_accessibility_title', PAGE, 'Accessibility page: browser tab title', 'text', 'Accessibility'),
    ('meta_accessibility_description', PAGE, 'Accessibility page: search engine and link preview description',
     'textarea',
     'How WRRF works to make its website and events usable for everyone, how to ask for an accommodation, and how '
     'to report a barrier.'),

    # ---- page head
    ('accessibility_crumb_home', PAGE, 'Accessibility page: breadcrumb, first item', 'text', 'Home'),
    ('accessibility_eyebrow', PAGE, 'Accessibility page: small label above the heading', 'text', 'Access for everyone'),
    ('accessibility_title', PAGE, 'Accessibility page: heading', 'text', 'Accessibility'),
    ('accessibility_summary', PAGE, 'Accessibility page: one-line summary', 'textarea',
     'How to ask for what you need at a WRRF event, and how to tell us when this website gets in your way.'),
    ('accessibility_target_label', PAGE, 'Accessibility page: target card, label', 'text', 'Our target'),
    ('accessibility_target_value', PAGE, 'Accessibility page: target card, standard', 'text', 'WCAG 2.2 Level AA'),
    ('accessibility_target_note', PAGE, 'Accessibility page: target card, note', 'text',
     'The standard we build toward. This site has not been audited, so your reports help.',
     'Keep this honest: change it only after a real audit, never say the site "conforms" without one, and never '
     'promise an audit that is not booked.'),

    # ---- what the target covers
    ('accessibility_points_title', PAGE, 'Accessibility page: what the target covers, heading', 'text',
     'What the target covers'),
    {'key': 'accessibility_points', 'page': PAGE, 'label': 'Accessibility page: what the target covers', 'type': 'list',
     'hint': 'Short titles with an icon name (eye, image, list, check-circle, video, accessibility). Website Plan section 3.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'text'}],
     'value': [
         {'icon': 'eye', 'title': 'Readable Contrast', 'text': 'Text that stands out from its background.'},
         {'icon': 'image', 'title': 'Text for Images', 'text': 'A description for every picture that carries meaning.'},
         {'icon': 'list', 'title': 'Clear Headings', 'text': 'Pages that are easy to scan and navigate.'},
         {'icon': 'check-circle', 'title': 'Keyboard Use', 'text': 'Every link and form usable without a mouse.'},
         {'icon': 'video', 'title': 'Captions', 'text': 'Captions on the videos we publish.'},
     ]},
    ('accessibility_image', PAGE, 'Accessibility page: picture beside the target', 'image', '',
     'Optional. Leave empty to show brand artwork.'),
    ('accessibility_image_alt', PAGE, 'Accessibility page: picture description (alt text)', 'text', ''),

    # ---- accommodations at events
    ('accessibility_ask_eyebrow', PAGE, 'Accessibility page: accommodations, small label', 'text', 'At our events'),
    ('accessibility_ask_title', PAGE, 'Accessibility page: accommodations, heading', 'text', 'Ask for an accommodation'),
    {'key': 'accessibility_ask_steps', 'page': PAGE, 'label': 'Accessibility page: how to ask', 'type': 'list',
     'hint': 'Three short steps. Non-Discrimination Policy section 3.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Step', 'type': 'text'},
                {'name': 'text', 'label': 'One or two short sentences', 'type': 'textarea'}],
     'value': [
         {'icon': 'mail', 'title': 'Tell us what you need',
          'text': 'Use the contact form or ask the program lead. No diagnosis or paperwork is needed.'},
         {'icon': 'handshake', 'title': 'We work it out together',
          'text': 'A program lead replies and finds what works. It is a conversation, not an application.'},
         {'icon': 'map-pin', 'title': 'Venues are checked',
          'text': 'Entrances, restrooms, seating, and a path to the pits are confirmed with each host school.'},
     ]},
    ('accessibility_ask_button', PAGE, 'Accessibility page: accommodations, button text', 'text',
     'Ask for an accommodation'),
    ('accessibility_venue_link', PAGE, 'Accessibility page: venue details, link text', 'text', 'CalGames at a Glance',
     'Name what the link opens. Change it to "CalGames venue details" once the CalGames page has a venue section.'),
    ('accessibility_venue_url', PAGE, 'Accessibility page: venue details, link', 'url', '/calgames#info',
     'Where visitors find access details for the next event. Leave blank to hide the link.'),
    ('accessibility_policy_adopted', PAGE, 'Accessibility page: the Non-Discrimination Policy has been adopted by the Board',
     'toggle', 'off', 'Leave off until the Board adopts the policy. Off: the steps are called a summary of a draft policy.'),
    ('accessibility_status_draft', PAGE, 'Accessibility page: status line while the policy is a draft', 'text',
     'Summary of a draft policy. The policy the Board adopts governs.'),
    ('accessibility_status_adopted', PAGE, 'Accessibility page: status line once the policy is adopted', 'text',
     'Summary of the Non-Discrimination Policy adopted by the Board.'),

    # ---- report a barrier on the site
    ('accessibility_report_title', PAGE, 'Accessibility page: report a barrier, heading', 'text',
     'Report a barrier on this site'),
    ('accessibility_report_text', PAGE, 'Accessibility page: report a barrier, text', 'textarea',
     'Tell us three things, and we fix barriers as fast as our volunteers can.',
     'The three things are the chips below this line (the next block).'),
    {'key': 'accessibility_report_points', 'page': PAGE, 'label': 'Accessibility page: report a barrier, what to tell us',
     'type': 'list',
     'hint': 'Three short chips under the text, each a few words. Icon names: document, target, flag, link, eye, list. '
             'Leave the list empty to hide the chips (then say what to tell us in the text above).',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'What to tell us (a few words)', 'type': 'text'}],
     'value': [
         {'icon': 'document', 'title': 'The page'},
         {'icon': 'target', 'title': 'What you were trying to do'},
         {'icon': 'flag', 'title': 'What got in the way'},
     ]},
    ('accessibility_report_button', PAGE, 'Accessibility page: report a barrier, button text', 'text', 'Report a barrier'),
    ('accessibility_address_label', PAGE, 'Accessibility page: label before the address', 'text', 'Or write to'),
    ('accessibility_email', PAGE, 'Accessibility contact email: proposed address (not live yet)', 'text', '',
     'Leave blank to use the primary contact email (Global). Fill in only when a WRRF group address for accessibility '
     'exists and reaches at least two people.'),
    ('accessibility_issues_title', PAGE, 'Accessibility page: known issues, heading', 'text', 'Known Issues'),
    {'key': 'accessibility_known_issues', 'page': PAGE, 'label': 'Accessibility page: known issues', 'type': 'list',
     'hint': 'EMPTY by default, and the section stays hidden while empty. Add a row only for a barrier found in a real '
             'keyboard or screen reader check of this site, with its status and the planned fix.',
     'schema': [{'name': 'issue', 'label': 'Barrier (where and what)', 'type': 'text'},
                {'name': 'status', 'label': 'Status (for example Being fixed)', 'type': 'text'},
                {'name': 'fix', 'label': 'Planned fix or workaround', 'type': 'text'}],
     'value': []},
]

# Old defaults that move to the current one where staff never reworded them (an edited text is left alone).
# The button said "CalGames venue details" and opened the top of the CalGames overview, which has no venue section
# (the venue is not set yet): the label now names what the link opens, the At a Glance facts.
SUPERSEDED = {
    'accessibility_venue_link': ['CalGames venue details'],
    'accessibility_venue_url': ['/calgames'],
    # Final review pass: the target note led with what the site is not; it now leads with the standard and turns the
    # same fact (no audit) into an invitation. The report text listed three things in one sentence; they are chips now.
    'accessibility_target_note': ['A target, not a certificate. This site has not been audited.'],
    'accessibility_report_text': ['Tell us the page, what you were trying to do, and what got in the way. We fix '
                                  'barriers as fast as our volunteers can.'],
}
