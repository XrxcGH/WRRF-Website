"""About, Board and Interns: every visitor-facing string, link, list and image on those three pages.

Facts here come from the WRRF library (Guiding Principles, Sponsorship Prospectus, Student Internship Program
Description, Website Plan) and the previous site: founded 2000 as an informal consortium, incorporated 2003 as a
California 501(c)(3), CalGames on record since 2008, 100+ volunteers, 1,000+ participants, no paid staff, two annual events.
The EIN is not retyped here: it is the Global block `tax_id`.
"""
from __future__ import annotations

from ..data.conference_data import SESSIONS_2025_COUNT

PAGE = 'About'

_SUBNAV_SCHEMA = [
    {'name': 'label', 'label': 'Link text', 'type': 'text'},
    {'name': 'url', 'label': 'Link', 'type': 'url'},
]
_ACTION_SCHEMA = [
    {'name': 'label', 'label': 'Button text', 'type': 'text'},
    {'name': 'url', 'label': 'Link', 'type': 'url'},
]
_ICON_CARD_SCHEMA = [
    {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
    {'name': 'title', 'label': 'Title', 'type': 'text'},
    {'name': 'text', 'label': 'Text (one or two short sentences)', 'type': 'textarea'},
    {'name': 'url', 'label': 'Link (optional)', 'type': 'url'},
    {'name': 'link_label', 'label': 'Link text', 'type': 'text'},
]
_ICON_HINT = ('Icon names: trophy, presentation, handshake, team, school, bulb, heart, hand-heart, gift, flag-checkered, '
              'megaphone, code, clipboard, puzzle, award, book, star, users, calendar, map.')

BLOCKS = [
    # ------------------------------------------------------------------ shared by About, Board and Interns
    ('about_crumb_home', PAGE, 'Breadcrumb: home label', 'text', 'Home'),
    ('about_crumb_about', PAGE, 'Breadcrumb: About label', 'text', 'About'),
    ('about_subnav_label', PAGE, 'About sections strip: name for screen readers', 'text', 'About sections'),
    {'key': 'about_subnav', 'page': PAGE,
     'label': 'About sections strip (shown on About, Board, Interns, and Safety and Reporting)',
     'type': 'list', 'schema': _SUBNAV_SCHEMA,
     'hint': 'The pill links under the page heading. The current page is marked automatically. Use the same words as '
             'the About menu and the page titles.',
     'value': [{'label': 'Mission', 'url': '/about'},
               {'label': 'Board of Directors', 'url': '/board'},
               {'label': 'Interns', 'url': '/interns'},
               {'label': 'Policies and Filings', 'url': '/about#policies'},
               {'label': 'Safety and Reporting', 'url': '/safety'}]},
    ('about_bio_label', PAGE, 'Person card: bio button text', 'text', 'Read bio'),
    ('about_bio_hide_label', PAGE, 'Person card: bio button text while the bio is open', 'text', 'Hide bio'),

    # ------------------------------------------------------------------ About: page head
    ('about_eyebrow', PAGE, 'About: label above the heading', 'text', 'Who we are'),
    ('about_title', PAGE, 'About: page heading', 'text', 'About WRRF'),
    ('about_summary', PAGE, 'About: one-line summary under the heading', 'textarea',
     'An all-volunteer California nonprofit that helps students learn STEM through robotics.',
     'One sentence, 35 words at most.'),
    ('about_hero_image', PAGE, 'About: page head picture', 'image', '',
     'Leave empty to show the brand illustration. Wide pictures (3 by 2) work best.'),
    ('about_hero_image_alt', PAGE, 'About: page head picture description (alt text)', 'text', ''),
    {'key': 'about_head_actions', 'page': PAGE, 'label': 'About: page head buttons', 'type': 'list',
     'schema': _ACTION_SCHEMA, 'hint': 'The first button is gold, the others are outlined. Empty by default: the board and sponsor links sit further down the page.',
     'value': []},

    # ------------------------------------------------------------------ About: mission statement band
    ('about_mission_eyebrow', PAGE, 'Mission: label', 'text', 'Our mission'),
    ('about_mission', PAGE, 'Mission statement', 'text',
     'WRRF\'s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, '
     'and mathematics (STEM) education for K-16 students in the United States.',
     'The one place the full mission appears. Other pages use a short line or link here.'),
    ('about_mission_note', PAGE, 'Mission: line under the statement (optional)', 'text', '',
     'Empty by default: the Tax ID already appears in the nonprofit facts below and in the footer. If you add a line, {ein} is '
     'replaced by the Tax ID block (Global), so the number is still typed only once.'),

    # ------------------------------------------------------------------ About: what we do
    ('about_do_eyebrow', PAGE, 'What we do: label (optional)', 'text', ''),
    ('about_do_title', PAGE, 'What we do: heading', 'text', 'Three ways we support teams'),
    {'key': 'about_do_cards', 'page': PAGE, 'label': 'What we do: cards', 'type': 'list', 'schema': _ICON_CARD_SCHEMA,
     'hint': 'Three cards fit best. ' + _ICON_HINT,
     'value': [
         {'icon': 'trophy', 'title': 'Off-Season Competitions',
          'text': 'CalGames keeps teams building after the season.',
          'url': '/calgames', 'link_label': 'See CalGames'},
         {'icon': 'presentation', 'title': 'Conferences and Workshops',
          'text': 'Workshops on technical and team skills.',
          'url': '/conference', 'link_label': 'See the Conference'},
         {'icon': 'handshake', 'title': 'Community Connections',
          'text': 'We help schools pick programs and teams find grants.',
          'url': '/resources', 'link_label': 'See resources'}]},

    # ------------------------------------------------------------------ About: numbers
    ('about_stats_show', PAGE, 'Show the numbers band', 'toggle', 'on', 'Only use numbers WRRF can back up.'),
    ('about_stats_title', PAGE, 'Numbers: heading', 'text', 'WRRF in Numbers'),
    {'key': 'about_stats', 'page': PAGE, 'label': 'Numbers: tiles', 'type': 'list',
     'schema': [{'name': 'number', 'label': 'Number (digits first, for the count-up)', 'type': 'text'},
                {'name': 'label', 'label': 'Label', 'type': 'text'},
                {'name': 'note', 'label': 'Short note (optional)', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (optional date, for example March 2026; shown under the number)',
                 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source (staff only: where this number comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}],
     'hint': 'Three or four tiles. Each number counts up from zero, so avoid a zero. Leave the list empty to hide the band. '
             'The tiles of a row are the same height: give every tile a short note or none, so none looks half empty.',
     'value': [{'number': '100+', 'label': 'Volunteers', 'note': ''},
               {'number': '1,000+', 'label': 'Participants each year', 'note': ''},
               {'number': '2', 'label': 'Annual events', 'note': ''}]},

    # ------------------------------------------------------------------ About: where we work
    ('about_reach_title', PAGE, 'Where we work: heading', 'text', 'Where we work'),
    ('about_reach_big', PAGE, 'Where we work: big word on the map panel', 'text', 'California'),
    ('about_reach_small', PAGE, 'Where we work: small label on the map panel', 'text', 'Service area'),
    ('about_reach_image', PAGE, 'Where we work: picture behind the map panel', 'image', '',
     'Optional. Leave empty to show the brand pattern.'),
    ('about_reach_image_alt', PAGE, 'Where we work: picture description (alt text)', 'text', ''),
    {'key': 'about_reach_facts', 'page': PAGE, 'label': 'Where we work: facts', 'type': 'list',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'}, {'name': 'text', 'label': 'Text', 'type': 'text'}],
     'value': [{'term': 'Home Base', 'text': 'San Francisco Bay Area'}]},

    # ------------------------------------------------------------------ About: story timeline
    ('about_story_eyebrow', PAGE, 'Story: label', 'text', 'Our story'),
    ('about_story_title', PAGE, 'Story: heading', 'text', 'From a team consortium to a nonprofit'),
    ('about_story_image', PAGE, 'Story: picture beside the timeline', 'image', '',
     'Optional. Leave empty to show brand artwork.'),
    ('about_story_image_alt', PAGE, 'Story: picture description (alt text)', 'text', ''),
    {'key': 'about_story', 'page': PAGE, 'label': 'Story: timeline entries', 'type': 'list',
     'schema': [{'name': 'year', 'label': 'Year or label', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'textarea'},
                {'name': 'current', 'label': 'Highlight as the current step', 'type': 'toggle'}],
     'hint': 'Oldest first. Dated facts only. Add the next entry when WRRF announces a date.',
     'value': [
         {'year': '2000', 'title': 'Founded', 'text': 'An informal group of regional teams.', 'current': 'off'},
         {'year': '2003', 'title': 'Incorporated', 'text': '', 'current': 'off'},
         {'year': '2025', 'title': 'WRRF Conference', 'text': f'{SESSIONS_2025_COUNT} presentations and workshops in San Jose.', 'current': 'off'},
         # the year is the entry's label, so the title does not repeat it (the 2025 entry reads the same way)
         {'year': '2026', 'title': 'WRRF Workshop Series', 'text': 'Three workshop days in Sunnyvale and Saratoga.', 'current': 'on'}]},

    # ------------------------------------------------------------------ About: leadership teasers
    ('about_people_eyebrow', PAGE, 'Leadership: label', 'text', 'Leadership'),
    ('about_people_title', PAGE, 'Leadership: heading', 'text', 'The Volunteers Behind WRRF'),
    ('about_board_card_title', PAGE, 'Leadership: board card title', 'text', 'Board of Directors'),
    ('about_board_card_text', PAGE, 'Leadership: board card text', 'text', 'Volunteers who set the course.'),
    ('about_board_card_link', PAGE, 'Leadership: board card link text', 'text', 'Meet the board'),
    ('about_board_card_count', PAGE, 'Leadership: word after the number of directors', 'text', 'directors'),
    ('about_interns_card_title', PAGE, 'Leadership: interns card title', 'text', 'Interns'),
    ('about_interns_card_text', PAGE, 'Leadership: interns card text', 'text', 'Students who support events.'),
    ('about_interns_card_link', PAGE, 'Leadership: interns card link text', 'text', 'Meet the interns',
     'Shown while at least one intern is listed in Staff, People.'),
    ('about_interns_card_link_empty', PAGE, 'Leadership: interns card link text while no interns are listed', 'text',
     'See the internship',
     'The card links to a page with no roster then, so the link names the program. Leave empty to reuse the text above.'),
    ('about_interns_card_count', PAGE, 'Leadership: word after the number of interns', 'text', 'interns'),
    ('about_interns_card_count_one', PAGE, 'Leadership: that word when there is one intern', 'text', 'intern'),

    # ------------------------------------------------------------------ About: ways to give or partner
    ('about_give_show', PAGE, 'Show the give and partner band', 'toggle', 'on'),
    ('about_give_eyebrow', PAGE, 'Give and partner: label (optional)', 'text', ''),
    ('about_give_title', PAGE, 'Give and partner: heading', 'text', 'Help more teams compete and learn'),
    {'key': 'about_give', 'page': PAGE, 'label': 'Give and partner: options', 'type': 'list',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'Short line', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'},
                {'name': 'link_label', 'label': 'Link text', 'type': 'text'}],
     'hint': 'Two or three options, each with one short line (about five words) that says more than its title. '
             + _ICON_HINT,
     'value': [{'icon': 'hand-heart', 'title': 'Sponsor', 'text': 'Every gift goes to events.',
                'url': '/contact/sponsor', 'link_label': 'Sponsor WRRF'},
               {'icon': 'users', 'title': 'Volunteer', 'text': 'Join an event crew.',
                'url': '/volunteer', 'link_label': 'See volunteer roles'}]},

    # ------------------------------------------------------------------ About: policies and filings
    ('about_policies_eyebrow', PAGE, 'Policies: label', 'text', ''),
    ('about_policies_title', PAGE, 'Policies: heading', 'text', 'Policies and Filings'),
    ('about_policies_text', PAGE, 'Policies: one sentence under the heading (optional)', 'text', ''),
    ('about_policies_button', PAGE, 'Policies: library button text', 'text', 'Open the library'),
    ('about_policies_url', PAGE, 'Policies: library button link', 'url', '/documents'),

    # Nonprofit facts (verified: State and Federal Registrations Record). The EIN is the Global Tax ID block ({ein}).
    # The agency links and the date of the last check are the Public Records blocks (records_verify,
    # records_verify_title, records_verify_text, records_verify_asof in app/content/financials.py): one list, two pages.
    ('about_facts_title', PAGE, 'Nonprofit facts: heading', 'text', 'Nonprofit Facts'),
    {'key': 'about_legal_facts', 'page': PAGE, 'label': 'Nonprofit facts: rows', 'type': 'list',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'},
                {'name': 'text', 'label': 'Text ({ein} shows the Tax ID block)', 'type': 'text'}],
     'hint': 'Only facts WRRF can back up. Write "incorporated 2003", never "founded 2003" (WRRF began informally in 2000).',
     'value': [{'term': 'Legal Name', 'text': 'Western Region Robotics Forum, Inc.'},
               {'term': 'Organized as', 'text': 'California nonprofit public benefit corporation'},
               {'term': 'Incorporated', 'text': 'June 2, 2003'},
               {'term': 'Federal Status', 'text': 'IRS 501(c)(3) public charity'},
               {'term': 'EIN', 'text': '{ein}'}]},
    ('about_verify_checked_label', PAGE, 'Nonprofit facts: words before the date of the last status check', 'text',
     'Last checked'),
    # The agency tiles leave the site in the same tab, like every external link on the public pages: the icon shows it
    # and these words say it to screen readers (the CalGames, Conference, and mailing-list links work the same way).
    ('about_status_external_note', PAGE, 'Status checks: words read by screen readers after each agency name', 'text',
     'external site', 'The agency links open on each agency website. Leave empty to say nothing.'),

    # Policies list (E3): only a policy the Board has adopted is shown as adopted. The status words are the document
    # library's status chips (documents_status_draft, documents_status_adopted in app/content/cms.py) plus 'dated' below.
    ('about_policy_list_title', PAGE, 'Policies list: heading', 'text', 'Our Policies'),
    {'key': 'about_policy_list', 'page': PAGE, 'label': 'Policies list: rows', 'type': 'list',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Policy name', 'type': 'text'},
                {'name': 'status', 'label': 'Status: adopted, draft, or dated', 'type': 'text', 'no_search': True},
                {'name': 'date', 'label': 'Date (adopted on, or the date the policy carries)', 'type': 'text'},
                {'name': 'url', 'label': 'Link (optional)', 'type': 'url'}],
     'hint': 'Set the status to adopted, with the date, only after the Board adopts a policy. Every policy in the '
             'library is a draft for Board adoption dated August 10, 2026. Icons: handshake, shield, users, clipboard, '
             'megaphone, camera, lock.',
     'value': [{'icon': 'handshake', 'title': 'Code of Conduct', 'status': 'draft', 'date': '', 'url': '#code-of-conduct'},
               # the summary of the draft Youth Protection policy is the Safety and Reporting page
               {'icon': 'shield', 'title': 'Youth Protection', 'status': 'draft', 'date': '', 'url': '/safety'},
               {'icon': 'users', 'title': 'Non-Discrimination', 'status': 'dated', 'date': 'June 24, 2010',
                'url': '#non-discrimination'},
               {'icon': 'clipboard', 'title': 'Conflict of Interest', 'status': 'draft', 'date': '', 'url': ''},
               {'icon': 'megaphone', 'title': 'Whistleblower Protection', 'status': 'draft', 'date': '', 'url': ''},
               {'icon': 'camera', 'title': 'Photo and Media Release', 'status': 'draft', 'date': '', 'url': ''},
               {'icon': 'lock', 'title': 'Privacy', 'status': 'draft', 'date': '', 'url': '/privacy'}]},
    ('about_policy_status_dated', PAGE, 'Policies list: word for a dated policy (the date follows)', 'text', 'Dated'),

    # Public filings (E2): the governance folder's public files are listed automatically once they are uploaded.
    ('about_filings_text', PAGE, 'Filings: one line above the public files (shows only when files exist)', 'text',
     'Our IRS determination letter and recent annual filings are public. Download them here.'),
    ('about_conduct_title', PAGE, 'Code of Conduct: heading', 'text', 'Code of Conduct'),
    ('about_conduct_intro', PAGE, 'Code of Conduct: introduction', 'textarea',
     'These apply at every WRRF event. WRRF may limit participation when they are not followed.'),
    {'key': 'about_conduct_rules', 'page': PAGE, 'label': 'Code of Conduct: rules', 'type': 'list',
     'schema': [{'name': 'title', 'label': 'Rule', 'type': 'text'}, {'name': 'text', 'label': 'Text', 'type': 'textarea'},
                {'name': 'url', 'label': 'Link (optional)', 'type': 'url'},
                {'name': 'link_label', 'label': 'Words in the text that carry the link (optional)', 'type': 'text',
                 'no_search': True,
                 'hint': 'Type the words exactly as they appear in the text. Leave empty to make the whole text the link.'}],
     'value': [{'title': 'Gracious Professionalism',
                'text': 'Treat everyone with courtesy and respect.'},
               {'title': 'Respect Between Students and Adults',
                'text': 'It runs both ways.'},
               {'title': 'Team Volunteer Commitments',
                'text': 'See the Volunteer page.', 'url': '/volunteer', 'link_label': 'Volunteer page'}]},
    ('about_nondisc_title', PAGE, 'Non-discrimination: heading', 'text', 'Non-Discrimination Policy'),
    ('about_nondisc_text', PAGE, 'Non-discrimination: text', 'textarea',
     'WRRF does not discriminate on the basis of race, color, national origin, gender, sexual orientation, age, '
     'disability, veteran status, or religion.',
     'The date the policy carries is in the policies list above (research check: the source gives a date, not an '
     'adoption).'),

    # ------------------------------------------------------------------ Board
    ('board_eyebrow', PAGE, 'Board: label above the heading', 'text', 'Governance'),
    ('board_title', PAGE, 'Board: page heading', 'text', 'Board of Directors'),
    ('board_summary', PAGE, 'Board: one-line summary under the heading', 'textarea',
     'WRRF is governed by volunteer directors drawn from the engineering and robotics-mentor community.'),
    ('board_hero_image', PAGE, 'Board: page head picture', 'image', '', 'Leave empty to show the brand illustration.'),
    ('board_hero_image_alt', PAGE, 'Board: page head picture description (alt text)', 'text', ''),
    ('board_list_title', PAGE, 'Board: heading for the list of directors (read by screen readers)', 'text',
     'Directors and Officers'),
    ('board_empty_title', PAGE, 'Board: message when no directors are listed', 'text', 'The board roster is being updated.'),
    ('board_empty_text', PAGE, 'Board: text when no directors are listed', 'text',
     'Ask us anything about WRRF governance in the meantime.'),
    ('board_empty_button', PAGE, 'Board: button when no directors are listed', 'text', 'Contact WRRF'),
    ('board_empty_url', PAGE, 'Board: button link when no directors are listed', 'url', '/contact#message'),
    ('board_cta_title', PAGE, 'Board: closing heading', 'text', 'Interested in serving?'),
    ('board_cta_text', PAGE, 'Board: closing text', 'textarea',
     'WRRF is always looking for people who care about STEM education and robotics. Join the board, a planning committee, or the intern program.'),
    {'key': 'board_cta_actions', 'page': PAGE, 'label': 'Board: closing buttons', 'type': 'list', 'schema': _ACTION_SCHEMA,
     # Director cards show no address while WRRF addresses are not live (a role address once they are), so the
     # first button is the way to reach the board: it opens the contact form.
     'value': [{'label': 'Contact the board', 'url': '/contact#message'},
               {'label': 'See the internship', 'url': '/interns'}]},

    # ------------------------------------------------------------------ Interns
    ('interns_eyebrow', PAGE, 'Interns: label above the heading', 'text', 'Student programs'),
    ('interns_title', PAGE, 'Interns: page heading', 'text', 'Interns'),
    ('interns_summary', PAGE, 'Interns: one-line summary under the heading', 'textarea',
     'Interns help run events, communications, technology, and programs behind the scenes.'),
    ('interns_hero_image', PAGE, 'Interns: page head picture', 'image', '', 'Leave empty to show the brand illustration.'),
    ('interns_hero_image_alt', PAGE, 'Interns: page head picture description (alt text)', 'text', ''),
    ('interns_list_title', PAGE, 'Interns: heading for the list of interns (read by screen readers)', 'text', 'Current Interns'),
    ('interns_empty_title', PAGE, 'Interns: one short line shown only while no interns are listed', 'text',
     'New interns are introduced here as they join.',
     'Say what the page will show, not what is missing. Leave empty to show nothing.'),
    ('interns_perks_title', PAGE, 'Interns: what interns get, heading', 'text', 'What an intern gets'),
    ('interns_perks_image', PAGE, 'Interns: picture beside what interns get', 'image', '',
     'Optional. Leave empty to show brand artwork. Square pictures work best.'),
    ('interns_perks_image_alt', PAGE, 'Interns: picture description (alt text)', 'text', ''),
    {'key': 'interns_perks', 'page': PAGE, 'label': 'Interns: what interns get', 'type': 'list', 'schema': _ICON_CARD_SCHEMA,
     'hint': 'Three or four cards. ' + _ICON_HINT,
     'value': [{'icon': 'puzzle', 'title': 'A Real Project', 'text': 'Work WRRF wants and would not otherwise have.', 'url': '', 'link_label': ''},
               {'icon': 'team', 'title': 'A Mentor', 'text': 'An adult who meets with you every week.', 'url': '', 'link_label': ''},
               {'icon': 'flag-checkered', 'title': 'An Event Role', 'text': 'A crewed role at CalGames or the Conference.', 'url': '', 'link_label': ''},
               {'icon': 'award', 'title': 'A Reference', 'text': 'A letter that says what you did.', 'url': '', 'link_label': ''}]},
    ('interns_note', PAGE, 'Interns: note under the cards', 'text',
     'The internship is unpaid.', 'Keep the fact that the internship is unpaid. WRRF does not cover expenses.'),
    ('interns_cta_title', PAGE, 'Interns: closing heading', 'text', 'Become an intern'),
    ('interns_cta_text', PAGE, 'Interns: closing text', 'textarea',
     'Tell us about yourself and how you would like to contribute. We will follow up about current openings.'),
    {'key': 'interns_cta_actions', 'page': PAGE, 'label': 'Interns: closing buttons', 'type': 'list', 'schema': _ACTION_SCHEMA,
     # lands on the form itself, with the volunteering topic picked (app/routes/contact.py reads ?topic=)
     'value': [{'label': 'Express interest', 'url': '/contact?topic=volunteer#message'},
               {'label': 'Meet the board', 'url': '/board'}]},
]

# Earlier defaults that staff may have saved unchanged: the migration brings such rows up to the current default.
SUPERSEDED = {
    # The card said more than the Interns page does ("Interns help run events, communications, technology, and programs").
    'about_interns_card_text': ['Students who run events.'],
    'about_nondisc_text': [
        'WRRF does not discriminate on the basis of race, color, national origin, gender, sexual orientation, age, '
        'disability, veteran status, or religion. Adopted June 24, 2010.'],
    'about_policies_title': ['Policies and filings'],
    'board_cta_actions': [[{'label': 'Contact the board', 'url': '/contact'}, {'label': 'Meet the interns', 'url': '/interns'}],
                          # final quality pass: the second button names the program, since the roster may be empty
                          [{'label': 'Contact the board', 'url': '/contact#message'}, {'label': 'Meet the interns', 'url': '/interns'}]],
    # final quality pass: the empty roster line says what the page will show
    'interns_empty_title': ['No interns are listed right now.'],
    'interns_note': ['The internship is unpaid. Documented expenses are reimbursed.',
                     # owner, 2026-12-28: WRRF does not cover expenses
                     'Documented expenses are reimbursed. The internship itself is unpaid.'],
    # final quality pass: the Youth Protection row gained its link to the Safety and Reporting page
    'about_policy_list': [[
        {'icon': 'handshake', 'title': 'Code of Conduct', 'status': 'draft', 'date': '', 'url': '#code-of-conduct'},
        {'icon': 'shield', 'title': 'Youth Protection', 'status': 'draft', 'date': '', 'url': ''},
        {'icon': 'users', 'title': 'Non-Discrimination', 'status': 'dated', 'date': 'June 24, 2010', 'url': '#non-discrimination'},
        {'icon': 'clipboard', 'title': 'Conflict of Interest', 'status': 'draft', 'date': '', 'url': ''},
        {'icon': 'megaphone', 'title': 'Whistleblower Protection', 'status': 'draft', 'date': '', 'url': ''},
        {'icon': 'camera', 'title': 'Photo and Media Release', 'status': 'draft', 'date': '', 'url': ''},
        {'icon': 'lock', 'title': 'Privacy', 'status': 'draft', 'date': '', 'url': '/privacy'}]],
    # Fable 5.2 visual pass (about-18, about-05, about-22, about-24): the strip uses the words of the menu and gains Safety
    # and Reporting; "each year" moved from a note into its label so the three number tiles match; the interns button
    # and the empty board button land on the contact form itself; the give tiles gained a line each.
    'about_subnav': [[{'label': 'Mission', 'url': '/about'}, {'label': 'Board', 'url': '/board'},
                      {'label': 'Interns', 'url': '/interns'}, {'label': 'Policies and Filings', 'url': '/about#policies'}]],
    'about_stats': [[{'number': '100+', 'label': 'Volunteers', 'note': ''},
                     {'number': '1,000+', 'label': 'Participants', 'note': 'each year'},
                     {'number': '2', 'label': 'Annual events', 'note': ''}],
                    # the same rows as a staff save stores them (every field of the schema)
                    [{'number': '100+', 'label': 'Volunteers', 'note': '', 'as_of': '', 'source': ''},
                     {'number': '1,000+', 'label': 'Participants', 'note': 'each year', 'as_of': '', 'source': ''},
                     {'number': '2', 'label': 'Annual events', 'note': '', 'as_of': '', 'source': ''}]],
    'about_give': [[{'icon': 'hand-heart', 'title': 'Sponsor', 'text': '', 'url': '/contact/sponsor', 'link_label': 'Sponsor WRRF'},
                    {'icon': 'users', 'title': 'Volunteer', 'text': '', 'url': '/volunteer', 'link_label': 'See volunteer roles'}]],
    'interns_cta_actions': [[{'label': 'Express interest', 'url': '/contact'}, {'label': 'Meet the board', 'url': '/board'}]],
    'board_empty_url': ['/contact'],
    # about-24: the 2026 timeline entry no longer repeats its year. about-27: only the words "Volunteer page" carry the
    # link in the third rule (the second shape is the rows as a staff save stores them, every schema field present).
    'about_story': [[
        # the first CalGames year is not known, so the 2008 entry left the timeline
        {'year': '2000', 'title': 'Founded', 'text': 'An informal group of regional teams.', 'current': 'off'},
        {'year': '2003', 'title': 'Incorporated', 'text': '', 'current': 'off'},
        {'year': '2008', 'title': 'First CalGames', 'text': '', 'current': 'off'},
        {'year': '2025', 'title': 'WRRF Conference', 'text': f'{SESSIONS_2025_COUNT} presentations and workshops in San Jose.', 'current': 'off'},
        {'year': '2026', 'title': 'WRRF Workshop Series', 'text': 'Three workshop days in Sunnyvale and Saratoga.', 'current': 'on'}], [
        {'year': '2000', 'title': 'Founded', 'text': 'An informal group of regional teams.', 'current': 'off'},
        {'year': '2003', 'title': 'Incorporated', 'text': '', 'current': 'off'},
        {'year': '2008', 'title': 'First CalGames', 'text': '', 'current': 'off'},
        {'year': '2025', 'title': 'WRRF Conference', 'text': f'{SESSIONS_2025_COUNT} presentations and workshops in San Jose.', 'current': 'off'},
        {'year': '2026', 'title': 'WRRF Workshop Series 2026', 'text': 'Three workshop days in Sunnyvale and Saratoga.', 'current': 'on'}]],
    'about_conduct_rules': [
        [{'title': 'Gracious Professionalism', 'text': 'Treat everyone with courtesy and respect.'},
         {'title': 'Respect Between Students and Adults', 'text': 'It runs both ways.'},
         {'title': 'Team Volunteer Commitments', 'text': 'See the Volunteer page.', 'url': '/volunteer'}],
        [{'title': 'Gracious Professionalism', 'text': 'Treat everyone with courtesy and respect.', 'url': ''},
         {'title': 'Respect Between Students and Adults', 'text': 'It runs both ways.', 'url': ''},
         {'title': 'Team Volunteer Commitments', 'text': 'See the Volunteer page.', 'url': '/volunteer'}]],
    'about_do_eyebrow': ['What we do'],
    'about_give_eyebrow': ['Give or partner'],
    'about_nondisc_title': ['Non-discrimination policy'],
    'about_conduct_intro': ['These guidelines apply at every WRRF-hosted event. Teams review them with all members. '
                            'WRRF may limit participation when they are not followed.',
                            'These apply at every WRRF event, and teams review them with all members. WRRF may limit '
                            'participation when they are not followed.'],
}
