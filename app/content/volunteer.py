"""Volunteer page (/volunteer). Every visitor-facing string, link, stat, role, step and FAQ is a block here.

Keys start with `volunteer_` so site search maps them to /volunteer. The sign-up form itself posts to /contact
with form=volunteer (see app/routes/contact.py); its menu comes from the `volunteer_form_topics` list below.
"""

PAGE = 'Volunteer'

ICON_HINT = ('Icon name, for example field, route, clipboard, wrench, flag-checkered, hammer, video, ticket, mic, camera, '
             'food, team, graduation, handshake, hand-heart, gear, bolt, award, shield.')

ROLE_SCHEMA = [
    {'name': 'title', 'label': 'Role name', 'type': 'text'},
    {'name': 'text', 'label': 'What you do (one line of about six words)', 'type': 'textarea'},
    {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
    {'name': 'time', 'label': 'Time commitment chip (leave blank for none)', 'type': 'text'},
    {'name': 'ages', 'label': 'Age chip (leave blank unless the role has an official minimum age)', 'type': 'text'},
]


def _role(title, text, icon, time='', ages=''):
    return {'title': title, 'text': text, 'icon': icon, 'time': time, 'ages': ages}


LOADIN_SCHEMA = [
    {'name': 'kind', 'label': 'Shift (Load-In or Load-Out)', 'type': 'text'},
    {'name': 'day', 'label': 'Day (for example Thursday Night)', 'type': 'text'},
    {'name': 'text', 'label': 'What happens (one or two short sentences; optional)', 'type': 'textarea'},
    {'name': 'source', 'label': 'Source (staff only: where this comes from)', 'type': 'text', 'staff_only': True,
     'no_search': True, 'hint': 'Staff only: never shown on the website.'},
]
LOADIN_SOURCE = 'Owner decision, 2026-11-13 (CalGames load-in and load-out days)'


BLOCKS = [
    ('meta_volunteer_title', PAGE, 'Browser tab title', 'text', 'Volunteer'),
    ('meta_volunteer_description', PAGE, 'Search engine and link preview description', 'textarea',
     'Volunteer with WRRF at CalGames, the Conference, and year-round. Most roles need no robotics experience.'),

    # ---- page head
    ('volunteer_crumb_home', PAGE, 'Breadcrumb: first item', 'text', 'Home'),
    ('volunteer_crumb', PAGE, 'Breadcrumb: this page', 'text', 'Volunteer'),
    ('volunteer_hero_eyebrow', PAGE, 'Page head: small label', 'text', 'Get involved'),
    ('volunteer_hero_title', PAGE, 'Page head: heading', 'text', 'Volunteer with WRRF'),
    ('volunteer_hero_summary', PAGE, 'Page head: one-line summary', 'textarea',
     'Most roles need no robotics experience. A role card and a short briefing get you started.',
     'Say how a new volunteer gets started (role card, briefing). Do not say WRRF trains volunteers: the AB 506 card '
     'on this page says WRRF does not cover expenses or training.'),
    ('volunteer_hero_cta_label', PAGE, 'Page head: main button text', 'text', 'Sign up'),
    ('volunteer_hero_cta_url', PAGE, 'Page head: main button link', 'url', '#signup'),
    ('volunteer_hero_secondary_label', PAGE, 'Page head: second button text', 'text', 'See roles'),
    ('volunteer_hero_secondary_url', PAGE, 'Page head: second button link', 'url', '#roles'),
    ('volunteer_hero_image', PAGE, 'Page head: picture', 'image', '',
     'Leave empty to show the WRRF artwork. Upload a photo of volunteers at work (with a release on file) when you have one.'),
    ('volunteer_hero_image_alt', PAGE, 'Page head: picture description (alt text)', 'text', ''),

    # ---- numbers (volunteer-specific only: the About page owns WRRF-wide figures such as volunteers and participants a year)
    ('volunteer_show_stats', PAGE, 'Show the numbers band', 'toggle', 'on'),
    {'key': 'volunteer_stats', 'page': PAGE, 'label': 'Numbers band', 'type': 'list',
     'hint': 'Short figures about volunteering only. Do not repeat the numbers on the About page. Only numbers WRRF can '
             'back up. The figure {roles} fills in the number of role cards on this page, so it is typed nowhere. A '
             'figure that starts with a plain number counts up on screen.',
     'schema': [{'name': 'number', 'label': 'Figure', 'type': 'text'},
                {'name': 'label', 'label': 'What it counts', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (optional date, for example March 2026; shown under the figure)',
                 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source (staff only: where this figure comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}],
     'value': [{'number': '60 to 80', 'label': 'Volunteers at each CalGames',
                'source': 'Volunteer With WRRF - Company Teams fact sheet; CalGames 2026 Volunteer Plan'},
               {'number': '{roles}', 'label': 'Roles to choose from',
                'source': 'Counted from the role cards below'}]},

    # ---- roles (tabs)
    ('volunteer_roles_eyebrow', PAGE, 'Roles: small label', 'text', ''),
    ('volunteer_roles_title', PAGE, 'Roles: heading', 'text', 'Find your role'),
    # The first mention of the program on this page, so it carries the registered mark (Brand Standards; quality pass,
    # 2026-11-29). Later mentions on the page stay plain italics.
    ('volunteer_roles_lead', PAGE, 'Roles: one-line intro (minimum ages)', 'html',
     '<em>FIRST</em>&reg; sets the minimum ages, and WRRF follows them. The event Volunteer Coordinator can grant an '
     'exception.',
     'The one place the page states minimum ages, and the first mention of <em>FIRST</em> on the page, so it keeps the '
     'registered mark. Add an age chip to a role only when <em>FIRST</em> sets that minimum for it.'),
    ('volunteer_tab_calgames', PAGE, 'Tab 1: name', 'text', 'CalGames'),
    ('volunteer_tab_calgames_note', PAGE, 'Tab 1: one line above the cards (optional)', 'text', ''),
    {'key': 'volunteer_roles_calgames', 'page': PAGE, 'label': 'Tab 1: CalGames roles', 'type': 'list',
     'hint': 'One card per role. ' + ICON_HINT, 'schema': ROLE_SCHEMA,
     'value': [
         _role('Field Reset', 'Reset the field between matches.', 'field'),
         _role('Queuing', 'Line robots up for each match.', 'route'),
         _role('Pit Admin', 'Staff the pit desk.', 'clipboard'),
         _role('Robot Inspection', 'Check robots against the rules.', 'wrench'),
         _role('Referee', 'Apply the rules and explain calls.', 'flag'),
         _role('Scorekeeping', 'Run the scoring system.', 'flag-checkered'),
         _role('Judge', 'Interview teams and choose awards.', 'award'),
         _role('Load-In and Load-Out', 'Set up Thursday night and Friday. Pack up Sunday night.', 'hammer'),
     ]},

    # ---- CalGames load-in and load-out days (owner, 2026-11-13). THE ONE PLACE the website states them: the role card
    # above names the days in short, and the Quick Answers and other pages link to /volunteer#load-in.
    ('volunteer_loadin_show', PAGE, 'Tab 1: show the Load-In and Load-Out days', 'toggle', 'on'),
    ('volunteer_loadin_title', PAGE, 'Tab 1: Load-In and Load-Out days heading', 'text', 'Load-In and Load-Out Days'),
    {'key': 'volunteer_loadin', 'page': PAGE, 'label': 'Tab 1: Load-In and Load-Out days', 'type': 'list',
     'hint': 'The one place the website states the CalGames load-in and load-out days. The role card for these shifts '
             'names the same days in short, and the Quick Answers link here, so change the days here first. One row '
             'per shift, in order. Only what WRRF has confirmed: no clock times until they are set.',
     'schema': LOADIN_SCHEMA,
     'value': [
         {'kind': 'Load-In', 'day': 'Thursday Night',
          'text': 'Unload the PODS and set up floors with tarps or mats.', 'source': LOADIN_SOURCE},
         # Owner, 2026-11-13 (refined): "Friday load-in can just say pits and field setup".
         {'kind': 'Load-In', 'day': 'Friday, All Day',
          'text': 'Pits and field setup. Teams load in and set up in the afternoon and evening.',
          'source': LOADIN_SOURCE},
         {'kind': 'Load-Out', 'day': 'Sunday Night', 'text': 'Pack up and load out.', 'source': LOADIN_SOURCE},
     ]},
    ('volunteer_tab_conference', PAGE, 'Tab 2: name', 'text', 'Conference'),
    ('volunteer_tab_conference_note', PAGE, 'Tab 2: one line above the cards (optional)', 'text', ''),
    ('volunteer_workshop_show', PAGE, 'Tab 2: show the Workshop Series sign-up card', 'toggle', 'on',
     'The card also disappears by itself once the last Workshop Series day has passed. The text, button, and link come '
     'from the Conference page ("Volunteer" blocks), so they are typed once.'),
    ('volunteer_workshop_title', PAGE, 'Tab 2: Workshop Series card heading', 'text', 'Workshop Series 2026'),
    {'key': 'volunteer_roles_conference', 'page': PAGE, 'label': 'Tab 2: Conference roles', 'type': 'list',
     'hint': 'One card per role. ' + ICON_HINT, 'schema': ROLE_SCHEMA,
     # The three roles on the Workshop Series 2026 Volunteer Registration form (owner, 2026-11-11), so a visitor
     # who picks a card here finds the same role on the form that the button above the cards opens.
     'value': [
         _role('Workshop Instructor', 'Lead a session on your topic.', 'presentation'),
         _role('Setup Crew Member', 'Prepare rooms, then restore them.', 'hammer'),
         _role('Welcome Staff Member', 'Greet attendees as they arrive.', 'ticket'),
     ]},
    ('volunteer_tab_year', PAGE, 'Tab 3: name', 'text', 'Year-Round'),
    ('volunteer_tab_year_note', PAGE, 'Tab 3: one line above the cards (optional)', 'text', ''),
    {'key': 'volunteer_roles_year', 'page': PAGE, 'label': 'Tab 3: Year-Round roles', 'type': 'list',
     'hint': 'One card per role. ' + ICON_HINT, 'schema': ROLE_SCHEMA,
     'value': [
         _role('Planning Committee', 'Plan sessions, venues, and announcements.', 'team'),
         _role('Intern Mentor', 'Meet weekly with one intern.', 'graduation'),
         _role('Company Team Day', 'Bring a team to staff CalGames.', 'handshake'),
     ]},

    # ---- how to join
    ('volunteer_show_steps', PAGE, 'Show the "how to join" steps', 'toggle', 'on'),
    ('volunteer_steps_title', PAGE, 'Steps: heading', 'text', 'How to join'),
    {'key': 'volunteer_steps', 'page': PAGE, 'label': 'Steps: how to join', 'type': 'list',
     'hint': 'Three or four steps. ' + ICON_HINT,
     'schema': [{'name': 'title', 'label': 'Step name', 'type': 'text'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'textarea'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'}],
     'value': [
         {'title': 'Sign up', 'text': 'Send the form below.', 'icon': 'clipboard'},
         {'title': 'Get matched', 'text': 'We send a one-page role card.', 'icon': 'puzzle'},
         {'title': 'Train', 'text': 'Complete the training for your role.', 'icon': 'graduation'},
         {'title': 'Work a shift', 'text': 'Work beside someone trained.', 'icon': 'check-circle'},
     ]},

    # ---- volunteer path (hidden until the Board adopts the Volunteer Policy)
    ('volunteer_show_path', PAGE, 'Show the volunteer path (Observer to Trainer)', 'toggle', 'off',
     'Off until the Board adopts the Volunteer Policy and the ladder is in use. Source: Volunteer Policy and '
     'Expectations, section 6 (draft for Board adoption, August 10, 2026).'),
    ('volunteer_path_title', PAGE, 'Path: heading', 'text', 'A path, not a one-off'),
    {'key': 'volunteer_path', 'page': PAGE, 'label': 'Path: steps in order', 'type': 'list',
     'hint': 'Five short names, lowest first. The page numbers them.',
     'schema': [{'name': 'label', 'label': 'Step name', 'type': 'text'}],
     'value': [{'label': 'Observer'}, {'label': 'Trained'}, {'label': 'Certified'}, {'label': 'Lead'},
               {'label': 'Trainer'}]},
    # Owner, 2026-11-13: WRRF does not log volunteer hours; the Volunteer Coordinator knows the day or days and the role
    # or roles each volunteer works. The steps are about event roles: they are not AB 506 screening or training, which
    # WRRF does not cover.
    ('volunteer_path_text', PAGE, 'Path: text', 'textarea',
     'The Volunteer Coordinator knows the day or days and the role or roles each volunteer works. Certified '
     'volunteers fill the event schedule. Leads have trained someone else. Students can reach Trainer.',
     'WRRF does not log volunteer hours, so do not say it does. Say only what the Volunteer Coordinator knows: the '
     'day or days and the role or roles each volunteer works. Hidden until the owner confirms how the ladder works.'),

    # ---- working with students, and safety (one card each; the safety card shows once the Safety page exists)
    ('volunteer_screening_title', PAGE, 'Students: heading', 'text', 'Youth Protection and AB 506'),
    ('volunteer_screening_text', PAGE, 'Students: text', 'html',
     '<p>All WRRF volunteers follow AB 506, California\'s child-safety law. Adults with youth contact must '
     'meet its training and screening rules. WRRF does not cover expenses or training.</p>',
     'Who does what, in three short sentences: the law, the volunteer, and WRRF. Plain words, no legal advice. Keep '
     'the sentence "WRRF does not cover expenses or training." Do not say WRRF pays for screening or that counsel '
     'reviewed this.'),
    ('volunteer_screening_image', PAGE, 'Students: picture beside the card', 'image', '',
     'Leave empty to show the WRRF artwork (a volunteer badge). A photo of people needs a signed media release on '
     'file.'),
    ('volunteer_screening_image_alt', PAGE, 'Students: picture description (alt text)', 'text', ''),
    ('volunteer_screening_link_label', PAGE, 'Students: link text', 'html', '<em>FIRST</em> Youth Protection Program'),
    ('volunteer_screening_link_url', PAGE, 'Students: link', 'url',
     'https://www.firstinspires.org/programs/youth-protection-program'),
    ('volunteer_show_safety', PAGE, 'Show the link to Safety and Reporting (the only one on this page)', 'toggle', 'on',
     'The link text comes from the Safety and Reporting page (About group), so it is typed once. It prints only when '
     'the link below resolves, so it never points at a missing page.'),
    ('volunteer_safety_link_url', PAGE, 'Safety link: address', 'url', '/safety'),

    # ---- sign-up
    ('volunteer_signup_eyebrow', PAGE, 'Sign-up: small label', 'text', ''),
    ('volunteer_signup_title', PAGE, 'Sign-up: heading', 'text', 'Tell us how you can help'),
    ('volunteer_form_name_label', PAGE, 'Form: name label', 'text', 'Name'),
    ('volunteer_form_email_label', PAGE, 'Form: email label', 'text', 'Email'),
    ('volunteer_form_team_label', PAGE, 'Form: team label', 'text', 'Team or organization'),
    ('volunteer_form_team_hint', PAGE, 'Form: team hint (optional)', 'text', ''),
    ('volunteer_form_topic_label', PAGE, 'Form: choice label', 'text', 'I would like to help with'),
    ('volunteer_form_topic_empty', PAGE, 'Form: choice menu first line', 'text', 'Choose one'),
    ('volunteer_form_message_label', PAGE, 'Form: message label', 'text', 'Tell us about your availability'),
    ('volunteer_form_message_placeholder', PAGE, 'Form: message hint inside the box', 'text',
     'Dates, experience, questions'),
    ('volunteer_form_submit', PAGE, 'Form: send button text', 'text', 'Send sign-up'),
    ('volunteer_form_note', PAGE, 'Form: line under the button (optional)', 'text', ''),
    ('volunteer_form_error_title', PAGE, 'Form: heading above errors', 'text', 'Please check the form'),
    ('volunteer_error_topic', PAGE, 'Form errors: nothing is picked in the menu', 'text', 'Choose one from the list.',
     'Shown under the menu and in the list above the form, after its label. Leave blank to use the Contact form '
     'sentence here too.'),
    ('volunteer_error_message', PAGE, 'Form errors: the availability box is empty', 'text',
     'Add your dates or a short note.',
     'Shown under the box and in the list above the form, after its label. The name and email sentences are shared '
     'with the Contact form (Contact group). Leave blank to use the Contact form sentence here too.'),
    ('volunteer_success_message', PAGE, 'After sending: sentence under the heading', 'text',
     'Thank you, we received your sign-up. We will be in touch soon.'),
    ('volunteer_sent_title', PAGE, 'After sending: heading', 'text', 'Sign-up received'),
    ('volunteer_sent_again', PAGE, 'After sending: "send another" text', 'text', 'Sign up someone else'),
    ('volunteer_aside_title', PAGE, 'Beside the form: heading', 'text', 'Have a question?'),
    ('volunteer_aside_text', PAGE, 'Beside the form: short text (optional)', 'textarea', ''),
    ('volunteer_aside_button', PAGE, 'Beside the form: button text (opens the contact form)', 'text',
     'Ask on the contact form'),
    ('volunteer_aside_button_url', PAGE, 'Beside the form: button link', 'url', '/contact?topic=volunteer#message',
     'The contact form is the dependable channel while WRRF email addresses are being set up.'),
    ('volunteer_aside_calendar_text', PAGE, 'Beside the form: calendar link text (optional)', 'text', '',
     'Blank: no calendar link in this card (the Calendar is in the menu). Type a few words to add the link back.'),

    # ---- team duty
    ('volunteer_show_teams', PAGE, 'Show the note for competing teams', 'toggle', 'on'),
    # The heading names the subject, in the words the CalGames page uses for its link here ("Team shifts"); the
    # sentence under it states the commitment (quality pass, 2026-11-29).
    ('volunteer_teams_title', PAGE, 'Teams note: heading', 'text', 'Team Shifts at CalGames'),
    ('volunteer_teams_text', PAGE, 'Teams note: text', 'textarea',
     'Each CalGames team fills a volunteer role.',
     'The one place on the website that states the team volunteer commitment. Other pages link here.'),
    ('volunteer_role_time_label', PAGE, 'Roles: time chip label (read by screen readers)', 'text', 'Time:'),
    ('volunteer_role_age_label', PAGE, 'Roles: age chip label (read by screen readers)', 'text', 'Minimum age:'),
    ('volunteer_teams_link_label', PAGE, 'Teams note: link text', 'text', 'Code of Conduct'),
    ('volunteer_teams_link_url', PAGE, 'Teams note: link', 'url', '/about#code-of-conduct'),

    # (Questions and answers live in the shared FAQ list, Global group, tag volunteer: app/content/faq.py.)

    # ---- sign-up menu (core also defines this list; this definition wins)
    {'key': 'volunteer_form_topics', 'page': PAGE, 'label': 'Sign-up menu choices', 'type': 'list',
     'hint': 'The choices in the "I would like to help with" menu of the sign-up form.',
     'schema': [{'name': 'label', 'label': 'Choice', 'type': 'text'}],
     'value': [{'label': t} for t in ('CalGames, event day', 'CalGames, load-in or load-out', 'CalGames, judging',
                                      'Conference, event day', 'Conference, planning committee',
                                      'Presenting a Conference session', 'Helping run WRRF',
                                      'Year-round, wherever needed')]},
]

# Old defaults that move to the current one on sites where staff never changed them (an edited value is left alone).
SUPERSEDED = {
    # The Load-In and Load-Out card said "Set up Friday, pack up Sunday."; load-in starts Thursday night and load-out is
    # Sunday night (owner, 2026-11-13).
    'volunteer_roles_calgames': [[
        _role('Field Reset', 'Reset the field between matches.', 'field'),
        _role('Queuing', 'Line robots up for each match.', 'route'),
        _role('Pit Admin', 'Staff the pit desk.', 'clipboard'),
        _role('Robot Inspection', 'Check robots against the rules.', 'wrench'),
        _role('Referee', 'Apply the rules and explain calls.', 'flag'),
        _role('Scorekeeping', 'Run the scoring system.', 'flag-checkered'),
        _role('Judge', 'Interview teams and choose awards.', 'award'),
        _role('Load-In and Load-Out', 'Set up Friday, pack up Sunday.', 'hammer'),
    ]],
    # The Conference tab listed five general roles; the Workshop Series form offers three (owner, 2026-11-11).
    'volunteer_roles_conference': [[
        _role('Check-In', 'Greet attendees and hand out badges.', 'ticket'),
        _role('Room Host', 'Keep one room on time.', 'mic'),
        _role('Setup and Teardown', 'Prepare rooms, then restore them.', 'hammer'),
        _role('Photography', 'Document the day for WRRF.', 'camera'),
        _role('Food and Logistics', 'Run coffee and lunch.', 'food'),
    ]],
    # The AB 506 card ran its two facts together ("..., so WRRF does not cover expenses or training."); it now says who
    # does what in three sentences (quality pass, 2026-11-29). An older wording is retired in copyedit.py.
    'volunteer_screening_text': [
        # how many adults have completed it is not known: the card and the FAQ now state the rule, as Safety does
        '<p>All WRRF volunteers follow AB\u00a0506, California\'s child-safety law. Adults already complete its '
        'requirements for <em>FIRST</em>. WRRF does not cover expenses or training.</p>',
        '<p>All WRRF volunteers follow AB 506, California\'s child-safety law. Adults already complete it for '
        '<em>FIRST</em>, so WRRF does not cover expenses or training.</p>',
        # a draft of the three-sentence form added a clause the owner did not write
        '<p>All WRRF volunteers follow AB 506, California\'s child-safety law. Adults already complete it for '
        '<em>FIRST</em>, so each volunteer takes care of their own requirements. WRRF does not cover expenses or '
        'training.</p>',
    ],
    # The page head said "we train you first" one screen above the card that says WRRF does not cover training.
    'volunteer_hero_summary': ['Most roles need no robotics experience, and we train you first.'],
    # The first mention of the program on the page had no registered mark.
    'volunteer_roles_lead': [
        '<em>FIRST</em> sets the minimum ages, and WRRF follows them. The event Volunteer Coordinator can grant an '
        'exception.',
    ],
    # The team note opened with the rule ("Team shifts are required"); the heading now names the subject and the
    # sentence under it states the commitment.
    'volunteer_teams_title': ['Team shifts are required'],
    # The card is about every volunteer and AB 506; it never mentions students.
    'volunteer_screening_title': ['Students and AB\u00a0506', 'Students and AB 506'],
    # A calendar link beside "Ask on the contact form" did not answer a question; the link is optional now.
    'volunteer_aside_calendar_text': ['Calendar'],
    # The Friday row listed "Pit gym setup, field gym setup, AV, and volunteers."; the owner shortened it to pits and
    # field setup (2026-11-13). The other two rows are unchanged.
    'volunteer_loadin': [[
        {'kind': 'Load-In', 'day': 'Thursday Night',
         'text': 'Unload the PODS and set up floors with tarps or mats.', 'source': LOADIN_SOURCE},
        {'kind': 'Load-In', 'day': 'Friday, All Day',
         'text': 'Pit gym setup, field gym setup, AV, and volunteers. Teams load in and set up in the afternoon '
                 'and evening.', 'source': LOADIN_SOURCE},
        {'kind': 'Load-Out', 'day': 'Sunday Night', 'text': 'Pack up and load out.', 'source': LOADIN_SOURCE},
    ]],
    # The hidden path text said "We log your shifts, training, and hours."; WRRF does not log volunteer hours (owner,
    # 2026-11-13).
    'volunteer_path_text': [
        'We log your shifts, training, and hours. Certified volunteers fill the event schedule. Leads have trained '
        'someone else. Students can reach Trainer.',
    ],
}
