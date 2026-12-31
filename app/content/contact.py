"""Contact page (/contact). Contact details live in full here and in the footer only; other pages link here.

Keys start with `contact_` so site search maps them to /contact. The email addresses for CalGames, registration,
volunteering and the Conference are Global blocks (app/content/core.py); this module adds the three that had no
home: sponsorship, media and safety. The topic list drives the form menu, the quick-switch chips and the
"write to the right person" panel, so one row is edited in one place.
"""

PAGE = 'Contact'

TOPIC_SCHEMA = [
    {'name': 'label', 'label': 'Topic (saved with the message)', 'type': 'text'},
    {'name': 'key', 'label': 'Short key (letters only, used for links)', 'type': 'text'},
    {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
    {'name': 'note', 'label': 'One line shown when the topic is picked', 'type': 'text'},
    {'name': 'email', 'label': 'Email override (blank uses the standard address for this topic)', 'type': 'text'},
    {'name': 'feature_key', 'label': 'Show only while this switch is on (staff setting: leave as it is)', 'type': 'text',
     'hint': 'The key of a "Publish ..." switch, for a topic that belongs to a hidden page. Blank: always shown.'},
]


def _topic(label, key, icon, note, feature_key=''):
    return {'label': label, 'key': key, 'icon': icon, 'note': note, 'email': '', 'feature_key': feature_key}


BLOCKS = [
    ('meta_contact_title', PAGE, 'Browser tab title', 'text', 'Contact'),
    ('meta_contact_description', PAGE, 'Search engine and link preview description', 'textarea',
     'Contact the Western Region Robotics Forum about CalGames, the Conference, volunteering, sponsorship, or press.'),

    # ---- page head
    ('contact_crumb_home', PAGE, 'Breadcrumb: first item', 'text', 'Home'),
    ('contact_crumb', PAGE, 'Breadcrumb: this page', 'text', 'Contact'),
    ('contact_hero_eyebrow', PAGE, 'Page head: small label', 'text', 'Get in touch'),
    ('contact_hero_title', PAGE, 'Page head: heading', 'text', 'Contact WRRF'),
    ('contact_hero_summary', PAGE, 'Page head: one-line summary', 'textarea',
     'Pick a topic, write your message, and the right volunteer answers.'),
    ('contact_hero_image', PAGE, 'Page head: picture', 'image', '', 'Leave empty to show the WRRF artwork.'),
    ('contact_hero_image_alt', PAGE, 'Page head: picture description (alt text)', 'text', ''),

    # ---- form
    ('contact_form_title', PAGE, 'Form: heading', 'text', 'Send a message'),
    ('contact_form_topic_legend', PAGE, 'Form: topic question', 'text', 'What is this about?'),
    ('contact_form_name_label', PAGE, 'Form: name label', 'text', 'Name'),
    ('contact_form_email_label', PAGE, 'Form: email label', 'text', 'Email'),
    ('contact_form_team_label', PAGE, 'Form: team label', 'text', 'Team or organization'),
    ('contact_form_subject_label', PAGE, 'Form: subject label', 'text', 'Subject'),
    ('contact_form_message_label', PAGE, 'Form: message label', 'text', 'Message'),
    ('contact_form_submit', PAGE, 'Form: send button text', 'text', 'Send message'),
    ('contact_form_error_title', PAGE, 'Form: heading above errors', 'text', 'Please check the form'),
    # What the forms say when a field is wrong. The same sentences are printed on the inputs, so the check in the
    # browser and the check on the server use the same words (the Volunteer sign-up form shares them).
    ('contact_error_name', PAGE, 'Form errors: the name is missing', 'text', 'Enter your name.',
     'Also used by the Volunteer sign-up form.'),
    ('contact_error_email', PAGE, 'Form errors: the email is missing or is not an address', 'text',
     'Enter a valid email address, like name@example.org.', 'Also used by the Volunteer sign-up form.'),
    ('contact_error_topic', PAGE, 'Form errors: no topic is picked', 'text', 'Choose a topic from the list.',
     'Also used by the Volunteer sign-up form.'),
    ('contact_error_message', PAGE, 'Form errors: the message is empty', 'text', 'Write a message.',
     'Also used by the Volunteer sign-up form.'),
    ('contact_form_expired', PAGE, 'Form: the form expired before it was sent', 'text',
     'This form expired. Your text is still here. Please send it again.', 'Also used by the Volunteer sign-up form.'),
    ('contact_form_cookies', PAGE, 'Form: the browser sent no cookie', 'text',
     'Your browser did not send the cookie this form needs. Your text is still here. Allow cookies for this site, '
     'then send it again.', 'Also used by the Volunteer sign-up form.'),
    ('contact_form_wait', PAGE, 'Form: too many messages in a short time', 'text',
     'Too many messages from this connection. Your text is still here. Please wait {wait}, then send it again.',
     'Keep {wait}: it becomes the number of minutes. Also used by the Volunteer sign-up form.'),
    ('contact_sent_title', PAGE, 'After sending: heading', 'text', 'Message sent'),
    ('contact_sent_again', PAGE, 'After sending: "send another" text', 'text', 'Send another message'),

    # ---- topics (core also defines this list; this definition wins)
    {'key': 'contact_form_topics', 'page': PAGE, 'label': 'Topics', 'type': 'list',
     'hint': 'One row per topic. It becomes a choice in the form, a quick-switch chip and a row in "write to the right '
             'person". The address comes from the matching email block (Global group: general, CalGames, registration, '
             'volunteer, Conference; this page: sponsor, media) unless you fill in an override.',
     'schema': TOPIC_SCHEMA,
     'value': [
         _topic('General question', 'general', 'question', 'Anything about WRRF. We pass it to the right volunteer.'),
         _topic('CalGames', 'calgames', 'trophy', 'The next CalGames, the rules, and the schedule.'),
         _topic('Team registration', 'registration', 'ticket', 'Registration status, the waitlist, and payment.'),
         _topic('Conference', 'conference', 'presentation', 'Workshop days, presenting, and venue offers.'),
         _topic('Volunteering', 'volunteer', 'hand-heart', 'Roles, shifts, ages, and company team days.'),
         _topic('Sponsorship', 'sponsor', 'handshake', 'Sponsorship, donations, in-kind gifts, and matching gifts.'),
         _topic('Media and press', 'press', 'newspaper', 'Press questions, photo requests, and logo requests.'),
         _topic('Media or photo removal', 'photos', 'image',
                'Tell us which photo or video, and the page or channel where you saw it.'),
         _topic('Language help', 'language', 'globe', 'Name the language and the page or form you need help with.'),
         _topic('Accessibility or accommodation', 'accessibility', 'accessibility',
                'A barrier on this site, or what you need to take part in an event.'),
         _topic('Safety concern', 'safety', 'shield',
                'Something at a WRRF event or program worried you. If anyone is in danger, call 911 first.'),
         _topic('Records request', 'records', 'document', 'Name the record and the years you need.',
                feature_key='financials_open'),
     ]},

    # ---- reach us directly
    ('contact_direct_title', PAGE, 'Direct contact: heading', 'text', 'Write to the right person'),
    ('contact_direct_copy', PAGE, 'Direct contact: copy button label (read by screen readers)', 'text', 'Copy address'),
    ('contact_direct_pending_lead', PAGE, 'Direct contact: line above the rows while the addresses are not live', 'text',
     'Each row opens the form with its topic picked.',
     'Shown while "WRRF email addresses are live" is off, when every row is a link to the contact form. It says what '
     'a row does, once, and screen readers read it with each row. Leave blank to hide it.'),
    ('contact_direct_pending_chip', PAGE, 'Direct contact: chip shown while the addresses are not live', 'text',
     'Proposed',
     'Shown beside the note under the rows while "WRRF email addresses are live" is off. Each row then opens the '
     'contact form with its topic picked, and the copy buttons are hidden. Leave blank for no chip.'),
    # Every address is one Global block (owner, 2026-11-11), edited in one place and used site-wide.
    ('contact_sponsor_email', 'Global', 'Sponsorship email: proposed address (not live yet)', 'text', 'sponsors@wrrf.org'),
    ('contact_media_email', 'Global', 'Media and press email: proposed address (not live yet)', 'text', 'media@wrrf.org'),
    # The safety address is ONE block used everywhere (Contact, Safety and Reporting, and the pages that link there).
    # It is a proposal for the Board, so it stays behind its own switch: while off, the primary contact address shows.
    ('contact_safety_email', 'Global', 'Safety concerns email: proposed address (not live yet)', 'text', 'safety@wrrf.org',
     'Shown only while "Safety address is live" is on. The group must reach at least three people (President, '
     'Secretary, and Safety Lead) so a concern about one still reaches the others.'),
    ('safety_address_live', 'Global', 'Safety address is live', 'toggle', 'off',
     'Turn on once the safety group exists and a test message reaches every member. Off: every page shows the '
     'primary contact email instead, with the note below.'),
    ('safety_address_pending', 'Global', 'Safety address: note shown while it is not live', 'text',
     'A dedicated safety address is being set up. Until then, use this one and put Safety in the subject.'),
    ('safety_address_pending_form', 'Global',
     'Safety address: note shown while it is not live and no WRRF address is live yet', 'text',
     'A dedicated safety address is being set up. Until then, use the contact form and pick the topic Safety concern.',
     'Used instead of the note above while "WRRF email addresses are live" is off, because no address can be used yet.'),
    {'key': 'contact_facts', 'page': PAGE, 'label': 'Response facts', 'type': 'list',
     'hint': 'What visitors can expect. Keep to promises WRRF can keep. The "Replies" row is also the reply promise '
             'in the confirmation email. Icon names: clock, users, mail, check-circle, heart (blank: no icon).',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'}, {'name': 'text', 'label': 'Text', 'type': 'text'},
                {'name': 'icon', 'label': 'Icon name (optional)', 'type': 'text'}],
     'value': [{'term': 'Replies', 'text': 'We aim to answer within three business days.', 'icon': 'clock'},
               {'term': 'Who answers', 'text': 'Volunteers, like everyone at WRRF.', 'icon': 'users'}]},
    ('contact_address_title', PAGE, 'Mailing address: heading', 'text', 'Mailing Address'),
    ('contact_safety_title', PAGE, 'Safety note: heading', 'text', 'Safety concern?'),
    ('contact_safety_text', PAGE, 'Safety note: text', 'textarea',
     'If a young person is in immediate danger, call 911. Report suspected abuse to the county child welfare agency or '
     'local law enforcement first, then tell WRRF.',
     'Keep this order: emergency and the outside report first, then WRRF (Youth Protection Policy section 5.2). '
     'Never add a county hotline number here: numbers are venue-specific and live on the Safety page.'),
    ('contact_safety_link', PAGE, 'Safety note: link text to the Safety and Reporting page', 'text',
     'How to report a concern'),

    # ---- sponsorship (#sponsor)
    ('contact_show_sponsor', PAGE, 'Show the sponsorship band', 'toggle', 'on'),
    # One line and a button: the details live on the Sponsor WRRF page (/contact/sponsor, app/content/sponsor.py).
    ('contact_sponsor_title', PAGE, 'Sponsorship: heading', 'text', 'Sponsor WRRF'),
    ('contact_sponsor_text', PAGE, 'Sponsorship: one line', 'text',
     'Sponsors fund the field, event insurance, and rides that get students to events.',
     'Volunteers complete AB 506 through their robotics program, so WRRF does not pay for screening: never say sponsors fund it.'),
    ('contact_sponsor_button', PAGE, 'Sponsorship: button text', 'text', 'See how to sponsor'),
    ('contact_sponsor_url', PAGE, 'Sponsorship: button link', 'url', '/contact/sponsor'),
    ('contact_donate_button', PAGE, 'Sponsorship: Donate page button text (shown only once the Donate page is published)',
     'text', 'Give as an individual'),

    # ---- press (#press)
    ('contact_show_press', PAGE, 'Show the media and press card', 'toggle', 'on'),
    ('contact_press_title', PAGE, 'Media and press: heading', 'text', 'Media and Press'),
    ('contact_press_text', PAGE, 'Media and press: text', 'textarea',
     'Press questions, photo requests, and logo requests all go to one team.'),
    ('contact_media_button', PAGE, 'Media and press: button text while email addresses are not live', 'text',
     'Media inquiries',
     'The button opens the contact form with the Media and press topic picked. Once "WRRF email addresses are live" '
     'is on, it shows the media address instead and opens a mail program.'),
]

# Old defaults that move to the current one on sites where staff never changed them (an edited text is left alone).
SUPERSEDED = {
    # The form has topics, not a subject line, and the button beside the note opens it with this one picked.
    'safety_address_pending_form': ['A dedicated safety address is being set up. Until then, use the contact form and put '
                                    'Safety in the subject.'],
    # The old note sent people to WRRF first; WRRF's Youth Protection Policy (section 5.2) puts 911 and the county
    # agency or law enforcement first, and the safety address is not live yet.
    'contact_safety_text': ['Write to the safety address. It reaches three people, and nobody is punished for raising '
                            'a concern.'],
    # No address is live yet, so the text no longer promises an address (the button opens the contact form).
    'contact_press_text': ['Press questions, photo requests and logo requests go to one address.'],
    # "Who answers" said what WRRF lacks ("WRRF has no paid staff."); it now says what WRRF is (final review pass).
    'contact_facts': [[{'term': 'Replies', 'text': 'We aim to answer within three business days.'},
                       {'term': 'Who answers', 'text': 'Volunteers. WRRF has no paid staff.'}]],
    # The team packet is internal, so the CalGames topic no longer names it.
    'contact_form_topics': [[
        _topic('General question', 'general', 'question', 'Anything about WRRF. We pass it to the right volunteer.'),
        _topic('CalGames', 'calgames', 'trophy', 'The next CalGames, the rules, the schedule, and the team packet.'),
        _topic('Team registration', 'registration', 'ticket', 'Registration status, the waitlist, and payment.'),
        _topic('Conference', 'conference', 'presentation', 'Workshop days, presenting, and venue offers.'),
        _topic('Volunteering', 'volunteer', 'hand-heart', 'Roles, shifts, ages, and company team days.'),
        _topic('Sponsorship', 'sponsor', 'handshake', 'Sponsorship, donations, in-kind gifts, and matching gifts.'),
        _topic('Media and press', 'press', 'newspaper', 'Press questions, photo requests, and logo requests.'),
        _topic('Media or photo removal', 'photos', 'image',
               'Tell us which photo or video, and the page or channel where you saw it.'),
        _topic('Language help', 'language', 'globe', 'Name the language and the page or form you need help with.'),
        _topic('Accessibility or accommodation', 'accessibility', 'accessibility',
               'A barrier on this site, or what you need to take part in an event.'),
        _topic('Safety concern', 'safety', 'shield',
               'Something at a WRRF event or program worried you. If anyone is in danger, call 911 first.'),
        _topic('Records request', 'records', 'document', 'Name the record and the years you need.',
               feature_key='financials_open'),
    ]],
}
