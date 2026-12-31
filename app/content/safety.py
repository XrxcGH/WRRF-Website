"""Safety and Reporting (/safety): how to report a concern about a young person, and what WRRF does next.

Sources (WRRF library): Youth Protection and Child Abuse Prevention Policy sections 4 and 5 (v1.0, DRAFT FOR BOARD
ADOPTION), Code of Conduct section 4, Harassment Reporting and Response Procedure, Photo, Video and Media Release
Policy, Media Consent and Opt-Out Procedure, CalGames 2026 Safety and Youth Protection Plan, Website Plan (sitemap row
"Report a concern"). Owner decisions: volunteers follow California AB 506 through their own robotics program, and WRRF does not cover
those expenses or that training; safety@wrrf.org is a proposal (see 'safety_address_live' in contact.py).

Rules kept here:
* The reporting steps come first and are right whatever the policy's status: 911, then the county agency or law
  enforcement, then WRRF. WRRF is told, it never approves.
* The page calls itself a summary of a DRAFT policy until 'safety_policy_adopted' is switched on.
* No county hotline number is typed anywhere. Numbers are venue-specific: 'safety_hotline' stays blank (and hidden)
  until staff add the one for the current venue, read from that county's own page.
* The Code of Conduct is not retyped: the page lists the rule titles from About ('about_conduct_rules') and links there.
"""

PAGE = 'About'

_ICON_HINT = 'Icon names: phone, shield, mail, check-circle, user, clock, users, lock, camera, clipboard, heart, flag.'

BLOCKS = [
    ('meta_safety_title', PAGE, 'Safety page: browser tab title', 'text', 'Safety and Reporting'),
    ('meta_safety_description', PAGE, 'Safety page: search engine and link preview description', 'textarea',
     'How to report a concern about a young person at a WRRF event or program, in the right order, and what WRRF '
     'does next.'),

    # ---- page head
    ('safety_crumb_home', PAGE, 'Safety page: breadcrumb, first item', 'text', 'Home'),
    ('safety_crumb_about', PAGE, 'Safety page: breadcrumb, second item', 'text', 'About'),
    ('safety_eyebrow', PAGE, 'Safety page: small label above the heading', 'text', 'Youth protection'),
    ('safety_title', PAGE, 'Safety page: heading', 'text', 'Safety and Reporting'),
    ('safety_summary', PAGE, 'Safety page: one-line summary', 'textarea',
     'How to raise a concern about a young person at a WRRF event or program, and what happens next.'),
    ('safety_policy_adopted', PAGE, 'Safety page: the Youth Protection Policy has been adopted by the Board', 'toggle',
     'off', 'Leave off until the Board adopts the policy. Off: the page says it summarizes a draft policy.'),
    ('safety_status_draft', PAGE, 'Safety page: status line while the policy is a draft', 'text',
     'Summary of a draft policy. The policy the Board adopts governs.'),
    ('safety_status_adopted', PAGE, 'Safety page: status line once the policy is adopted', 'text',
     'Summary of the Youth Protection Policy adopted by the Board.'),
    ('safety_emergency_label', PAGE, 'Safety page: emergency card, label', 'text', 'Immediate danger'),
    ('safety_emergency_number', PAGE, 'Safety page: emergency card, number', 'text', '911'),
    ('safety_emergency_text', PAGE, 'Safety page: emergency card, one line', 'text',
     'Call first. Then find the event Safety Lead.'),

    # ---- reporting steps (first band)
    ('safety_steps_eyebrow', PAGE, 'Safety page: reporting steps, small label', 'text', 'Report a concern'),
    ('safety_steps_title', PAGE, 'Safety page: reporting steps, heading', 'text', 'Three steps, in this order'),
    ('safety_steps_lead', PAGE, 'Safety page: reporting steps, one line under the heading', 'text',
     'Steps 1 and 2 never wait for anyone at WRRF.'),
    {'key': 'safety_report_steps', 'page': PAGE, 'label': 'Safety page: reporting steps', 'type': 'list',
     'hint': 'Keep the order: emergency, outside report, then WRRF. Youth Protection Policy section 5.2. ' + _ICON_HINT,
     'schema': [{'name': 'when', 'label': 'When (short)', 'type': 'text'},
                {'name': 'title', 'label': 'Step', 'type': 'text'},
                {'name': 'text', 'label': 'One or two short sentences', 'type': 'textarea'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'address', 'label': 'Show the safety address under this step', 'type': 'toggle'},
                {'name': 'hotline', 'label': 'Show the county hotline (when filled in) under this step', 'type': 'toggle'}],
     'value': [
         {'when': 'Now', 'title': 'Call 911 if anyone is in danger', 'icon': 'phone', 'address': 'off', 'hotline': 'off',
          'text': 'Do not wait for permission from anyone.'},
         {'when': 'Right away', 'title': 'Report suspected abuse outside WRRF', 'icon': 'shield', 'address': 'off',
          'hotline': 'on',
          'text': 'Call the county child welfare agency or local law enforcement where the child is. '
                  'Do not investigate first.'},
         {'when': 'Within 24 hours', 'title': 'Tell WRRF', 'icon': 'mail', 'address': 'on', 'hotline': 'off',
          'text': 'Say that a report was made, when, and to which agency. The details stay with the agency.'},
     ]},
    ('safety_hotline_label', PAGE, 'Safety page: county hotline, label', 'text', 'County hotline for the current event'),
    ('safety_hotline', PAGE, 'Safety page: county hotline number for the current venue', 'text', '',
     'Leave blank between events (the line is hidden while blank). Venue-specific: read it from that county\'s own '
     'page, and check it before each event. Never reuse a number from another organization.'),
    ('safety_address_label', PAGE, 'Safety page: label before the safety address', 'text', 'Write to'),
    ('safety_boundary_title', PAGE, 'Safety page: "not abuse" callout, heading', 'text',
     'Something felt wrong, but it is not abuse?'),
    ('safety_boundary_text', PAGE, 'Safety page: "not abuse" callout, text', 'textarea',
     'Tell WRRF anyway. An adult often alone with one student, private texting with a participant, or a photo posted '
     'without a release are early signs we want to hear about.'),
    ('safety_image', PAGE, 'Safety page: picture beside the "not abuse" callout', 'image', '',
     'Optional. Leave empty to show brand artwork. Never a photo of an identifiable student.'),
    ('safety_image_alt', PAGE, 'Safety page: picture description (alt text)', 'text', ''),

    # ---- reporting principles
    ('safety_principles_title', PAGE, 'Safety page: principles, heading', 'text', 'Four things to know'),
    {'key': 'safety_principles', 'page': PAGE, 'label': 'Safety page: reporting principles', 'type': 'list',
     'hint': 'Four short cards. Youth Protection Policy section 5.1 and Code of Conduct section 4. ' + _ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'textarea'}],
     'value': [
         {'icon': 'check-circle', 'title': 'A concern is enough', 'text': 'You do not need proof. Good-faith reports are protected.'},
         {'icon': 'user', 'title': 'Report it yourself', 'text': 'Telling a lead does not replace your own report.'},
         {'icon': 'clock', 'title': 'Nobody can make you wait', 'text': 'No officer or director may delay or stop a report.'},
         {'icon': 'heart', 'title': 'Retaliation is never allowed', 'text': 'Raising a concern in good faith never costs anyone their place.'},
     ]},

    # ---- standards strip (hidden until the Safety Lead approves the summary)
    ('safety_show_standards', PAGE, 'Publish the safety standards summary on the Safety page', 'toggle', 'off',
     'Turn on once the Safety Lead has checked each card against the policy WRRF follows.'),
    ('safety_standards_title', PAGE, 'Safety page: standards, heading', 'text', 'How WRRF protects students'),
    {'key': 'safety_standards', 'page': PAGE, 'label': 'Safety page: standards cards', 'type': 'list',
     'hint': 'Three or four cards. Only practices WRRF follows today. ' + _ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One or two short sentences', 'type': 'textarea'}],
     'value': [
         {'icon': 'clipboard', 'title': 'Screening and Training',
          'text': 'Adults with youth contact must meet California AB 506 training and screening rules.'},
         {'icon': 'users', 'title': 'Two Adults Present',
          'text': 'Adults work with students in pairs, in person and online.'},
         {'icon': 'lock', 'title': 'No Private Messages',
          'text': 'Adults do not message a student privately. Group chats include two adults.'},
         {'icon': 'camera', 'title': 'Photos With Permission',
          'text': 'A student appears in published photos only with a signed release. Opt-outs are honored.'},
     ]},

    # ---- Code of Conduct and the policy
    ('safety_conduct_title', PAGE, 'Safety page: Code of Conduct, heading', 'text', 'Code of Conduct'),
    ('safety_conduct_text', PAGE, 'Safety page: Code of Conduct, one line', 'text',
     'It applies to everyone at a WRRF event. The rules live on the About page.'),
    ('safety_conduct_link', PAGE, 'Safety page: Code of Conduct, link text', 'text', 'Read the Code of Conduct'),
    ('safety_conduct_url', PAGE, 'Safety page: Code of Conduct, link', 'url', '/about#code-of-conduct'),
    ('safety_policy_link', PAGE, 'Safety page: full policy, link text', 'text', 'Read the full policy'),
    ('safety_policy_url', PAGE, 'Safety page: full policy, link', 'url', '',
     'Leave blank until the adopted policy is in the document library (the link is hidden while blank).'),
    ('safety_documents_category', PAGE, 'Safety page: document library folder to list (folder short name)', 'text',
     'safety',
     'Public files in this folder (for example a one-page reporter card, once adopted) are listed on this page. '
     'Create the folder in Staff > Documents with this short name. Nothing shows while the folder is empty.'),
    ('safety_documents_title', PAGE, 'Safety page: printable guides, heading', 'text', 'Printable Guides'),
    ('safety_accessibility_link', PAGE, 'Safety page: link to the Accessibility page (accommodations), text', 'text',
     'How to ask for an accommodation', 'Leave blank to hide the link.'),

    # ---- under the safety address in step 3
    ('safety_contact_live_text', PAGE, 'Safety page: line under the safety address once it is live', 'text',
     'This address reaches three people, so a concern about one of them still reaches the others.',
     'Shown only while "Safety address is live" is on. Keep it true: the group must have at least three members.'),

    # ---- staff-only note above a hidden section of a live page (the standards strip here, the media kit on Contact).
    # The staff_ prefix keeps it out of site search.
    ('staff_preview_note', PAGE, 'Note staff see above a hidden section on the Safety and Contact pages (never shown to visitors)',
     'text', 'Preview for staff: visitors do not see this section until it is published in Website Content.'),

    # ---- cross-links from other pages (Volunteer, CalGames)
    ('safety_link_label', PAGE, 'Link to the Safety page from Volunteer and CalGames: text', 'text',
     'How to report a safety concern'),
]

# Old defaults that move to the current one where staff never reworded them (an edited list is left alone).
# The four principle titles are sentences in sentence case; the standards cards below them are names in Title Case
# (the owner's capitalization rule). "No retaliation" was the one name-like title among the sentences.
SUPERSEDED = {
    # The first standards card ran five lines beside cards of two and three (four across at 1440px), which left the
    # other three cards half empty, and its title wrapped. It now says the same rule in one sentence under a title
    # that fits on one line; how most adults meet the rule (through their own robotics program) stays on the
    # Volunteer page, the one place that explains it.
    'safety_standards': [[
        # the card states the rule, not how many adults have met it (2026-12-31)
        {'icon': 'clipboard', 'title': 'Screened and Trained',
         'text': 'Adults with youth contact meet California AB 506 training and screening rules.'},
        {'icon': 'users', 'title': 'Two Adults Present',
         'text': 'Adults work with students in pairs, in person and online.'},
        {'icon': 'lock', 'title': 'No Private Messages',
         'text': 'Adults do not message a student privately. Group chats include two adults.'},
        {'icon': 'camera', 'title': 'Photos With Permission',
         'text': 'A student appears in published photos only with a signed release. Opt-outs are honored.'},
    ], [
        {'icon': 'clipboard', 'title': 'Screened, Trained Adults',
         'text': 'Adults with youth contact meet the California AB 506 training and screening rules, most through '
                 'their own robotics program.'},
        {'icon': 'users', 'title': 'Two Adults Present',
         'text': 'Adults work with students in pairs, in person and online.'},
        {'icon': 'lock', 'title': 'No Private Messages',
         'text': 'Adults do not message a student privately. Group chats include two adults.'},
        {'icon': 'camera', 'title': 'Photos With Permission',
         'text': 'A student appears in published photos only with a signed release. Opt-outs are honored.'},
    ]],
    'safety_principles': [[
        {'icon': 'check-circle', 'title': 'A concern is enough', 'text': 'You do not need proof. Good-faith reports are protected.'},
        {'icon': 'user', 'title': 'Report it yourself', 'text': 'Telling a lead does not replace your own report.'},
        {'icon': 'clock', 'title': 'Nobody can make you wait', 'text': 'No officer or director may delay or stop a report.'},
        {'icon': 'heart', 'title': 'No retaliation', 'text': 'Raising a concern in good faith never costs anyone their place.'},
    ]],
}
