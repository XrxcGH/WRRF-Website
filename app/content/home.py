"""Home page: every visitor-facing string, link, list, statistic and image on `/`.

The page follows the site order (Home, About, CalGames, Conference, Resources, Volunteer, Calendar, Merch, Contact):
hero, next events, About snapshot, CalGames and Conference panels, photos (only when the gallery has some),
resource quick links, volunteer call to action, calendar preview, merch strip, sponsors (only when there are some)
and the join band. Each optional section has a toggle.

Facts here come from the WRRF library and the previous site: incorporated 2003 as a California 501(c)(3),
CalGames results on this site from 2008, the typical CalGames field (the median of the years held, worked out from the archive), 29 sessions at the 2025 Conference, a Friday
to Sunday CalGames weekend, events run by volunteers. Dates, venues, the mission in full and contact details are
NOT retyped here: dates come from the events table, the mission lives on the About page, contact details in the
Global group, and the join buttons are the mailing lists (list block maillists, Global group, app/content/lists.py).
"""
from __future__ import annotations

from ..data.conference_data import SESSIONS_2025_COUNT
from ..data.history import team_counts

PAGE = 'Home'

_ICON_HINT = ('Icon names: trophy, flag-checkered, wrench, hammer, gear, robot, field, stage, presentation, mic, '
              'puzzle, book, clipboard, folder, document, video, calendar, team, users, handshake, hand-heart, '
              'route, map, shirt, bag, gift, megaphone, star.')

_POINTS = [
    {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
    {'name': 'title', 'label': 'Bold word or two', 'type': 'text'},
    {'name': 'text', 'label': 'A few words', 'type': 'text'},
]

BLOCKS = [
    ('meta_home_title', PAGE, 'Browser tab title', 'text', 'Western Region Robotics Forum'),
    ('meta_home_description', PAGE, 'Page description (search engines and link previews)', 'textarea',
     'Western Region Robotics Forum (WRRF) is a volunteer-run California nonprofit. We host CalGames and the WRRF '
     'Conference and support student robotics teams all year.'),

    # ------------------------------------------------------------------ hero
    ('home_hero_eyebrow', PAGE, 'Hero: small label', 'text', 'Western Region Robotics Forum'),
    ('home_hero_title', PAGE, 'Hero: heading, first part (white)', 'text', 'Empowering Robotics',
     'Keep the whole heading to about five words. It is the largest type on the site.'),
    ('home_hero_title_accent', PAGE, 'Hero: heading, second part (gold)', 'text', 'Communities'),
    ('home_hero_text', PAGE, 'Hero: one sentence under the heading', 'textarea',
     'WRRF is a volunteer-run California nonprofit. We host CalGames and the WRRF Conference, and connect student '
     'robotics teams with mentors and resources.',
     'Say what WRRF does and for whom. 35 words at most.'),
    ('home_hero_primary_label', PAGE, 'Hero: first button text', 'text', 'See what is next'),
    ('home_hero_primary_url', PAGE, 'Hero: first button link', 'url', '#next',
     '#next jumps to the next events on this page.'),
    ('home_hero_secondary_label', PAGE, 'Hero: second button text', 'text', 'Sponsor WRRF'),
    ('home_hero_secondary_url', PAGE, 'Hero: second button link', 'url', '/contact/sponsor'),
    ('home_hero_image', PAGE, 'Hero: picture', 'image', '',
     'Leave empty to show the brand illustration. Wide pictures (3 by 2) work best.'),
    ('home_hero_image_alt', PAGE, 'Hero: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ next events
    ('home_next_show', PAGE, 'Show the next events strip', 'toggle', 'on'),
    ('home_next_eyebrow', PAGE, 'Next events: small label', 'text', 'Coming up'),
    ('home_next_title', PAGE, 'Next events: heading', 'text', 'Next Events'),
    ('home_next_calgames_name', PAGE, 'Next events: CalGames tile name', 'text', 'CalGames',
     'Shown when the calendar has no upcoming CalGames event. Otherwise the tile shows that event: its title, '
     'date, place, and a live countdown come from Staff, Events. Until the event has a start date the tile shows '
     'the "date to be announced" label, the place, and when the last one was held.'),
    ('home_next_calgames_link', PAGE, 'Next events: CalGames tile link text', 'text', 'CalGames details'),
    ('home_next_calgames_url', PAGE, 'Next events: CalGames tile link', 'url', '/calgames',
     'Used when the event itself has no link.'),
    ('home_next_conference_name', PAGE, 'Next events: Conference tile name', 'text', 'WRRF Conference',
     'Shown when the calendar has no upcoming Conference.'),
    ('home_next_conference_link', PAGE, 'Next events: Conference tile link text', 'text', 'Conference details'),
    ('home_next_conference_url', PAGE, 'Next events: Conference tile link', 'url', '/conference',
     'Used when the event itself has no link.'),
    ('home_next_none', PAGE, 'Next events: text when nothing is scheduled', 'text',
     'The next date will be posted here.',
     'Shown on a tile while the calendar has no upcoming event of that kind. Say where the date will appear, not '
     'what is missing.'),
    ('home_next_last_label', PAGE, 'Next events: words before the last date held', 'text', 'Last event:',
     'Shown on a tile until its next event has a date, followed by the date of the most recent past event of that '
     'kind from Staff, Events (for example "Last event: October 16 to 18, 2026").'),
    ('home_next_countdown_label', PAGE, 'Next events: label above the countdown', 'text', 'Starts in'),
    ('home_next_countdown_done', PAGE, 'Next events: countdown text after the event', 'text', 'This event has wrapped up.'),

    # ------------------------------------------------------------------ About snapshot
    ('home_about_show', PAGE, 'Show the About snapshot', 'toggle', 'on'),
    ('home_about_eyebrow', PAGE, 'About: small label', 'text', 'About WRRF'),
    ('home_about_title', PAGE, 'About: heading', 'text', 'A Nonprofit Run by Volunteers'),
    ('home_intro_html', PAGE, 'About: one-line mission', 'html',
     '<p>We work to improve <strong>STEM education</strong> for K-16 students through competitive robotics.</p>',
     'One sentence. The mission in full lives on the About page.'),
    {'key': 'home_stats', 'page': PAGE, 'label': 'About: number tiles', 'type': 'list',
     'schema': [{'name': 'number', 'label': 'Number (digits first, for the count-up)', 'type': 'text'},
                {'name': 'label', 'label': 'Label', 'type': 'text'},
                {'name': 'note', 'label': 'Short note (optional)', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (optional date, for example March 2026; shown under the number)',
                 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source (staff only: where this number comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}],
     'hint': 'Four tiles. Only numbers WRRF can back up. Leave the list empty to hide the tiles.',
     'value': [{'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'},
               {'number': '2008', 'label': 'Earliest Results', 'note': 'in our CalGames archive'},
               {'number': str(team_counts()['typical']), 'label': 'Teams at CalGames', 'note': 'in a typical season'},
               {'number': str(SESSIONS_2025_COUNT), 'label': 'Conference Sessions', 'note': 'at the 2025 Conference'}]},
    ('home_about_link_label', PAGE, 'About: button text', 'text', 'More about WRRF'),
    ('home_about_link_url', PAGE, 'About: button link', 'url', '/about'),

    # ------------------------------------------------------------------ CalGames panel
    ('home_calgames_show', PAGE, 'Show the CalGames panel', 'toggle', 'on'),
    ('home_calgames_eyebrow', PAGE, 'CalGames: small label', 'text', 'Off-season competition'),
    ('home_calgames_title', PAGE, 'CalGames: heading', 'text', 'A Competition Weekend Each Fall'),
    ('home_calgames_text', PAGE, 'CalGames: short text', 'html',
     '<p>CalGames is our <em>FIRST</em>&reg; Robotics Competition off-season event in the San Francisco Bay Area. '
     'Teams play the most recent season game, and new members get a low-pressure first look at competition.</p>',
     'About 35 words. Dates and venue are not typed here: they come from Staff, Events.'),
    {'key': 'home_calgames_points', 'page': PAGE, 'label': 'CalGames: the weekend in three steps', 'type': 'list',
     'schema': _POINTS, 'hint': 'Three short steps. ' + _ICON_HINT,
     'value': [{'icon': 'wrench', 'title': 'Friday', 'text': 'Load-in and practice matches'},
               {'icon': 'flag-checkered', 'title': 'Saturday', 'text': 'Qualification matches'},
               {'icon': 'trophy', 'title': 'Sunday', 'text': 'Final qualification matches, playoffs, and awards'}]},
    ('home_calgames_button_label', PAGE, 'CalGames: button text', 'text', 'Explore CalGames'),
    ('home_calgames_button_url', PAGE, 'CalGames: button link', 'url', '/calgames'),
    ('home_calgames_image', PAGE, 'CalGames: picture', 'image', '',
     'Leave empty to show the brand illustration.'),
    ('home_calgames_image_alt', PAGE, 'CalGames: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ Conference panel
    ('home_conference_show', PAGE, 'Show the Conference panel', 'toggle', 'on'),
    ('home_conference_eyebrow', PAGE, 'Conference: small label', 'text', 'Learning and networking'),
    ('home_conference_title', PAGE, 'Conference: heading', 'text', 'Sessions and Workshops for Teams'),
    ('home_conference_text', PAGE, 'Conference: short text', 'html',
     '<p>The WRRF Conference brings together middle and high school robotics students and their mentors, from '
     'schools and community organizations across the region.</p>',
     'About 35 words. The date and venue come from Staff, Events.'),
    {'key': 'home_conference_points', 'page': PAGE, 'label': 'Conference: three points', 'type': 'list',
     'schema': _POINTS, 'hint': 'Three short points. ' + _ICON_HINT,
     'value': [{'icon': 'presentation', 'title': 'Presentations', 'text': 'From students, mentors, and alumni'},
               {'icon': 'hammer', 'title': 'Workshops', 'text': 'Hands-on sessions'},
               {'icon': 'mic', 'title': 'Panels', 'text': 'And time to meet other teams'}]},
    ('home_conference_button_label', PAGE, 'Conference: button text', 'text', 'Explore the Conference'),
    ('home_conference_button_url', PAGE, 'Conference: button link', 'url', '/conference'),
    ('home_conference_image', PAGE, 'Conference: picture', 'image', '',
     'Leave empty to show the brand illustration.'),
    ('home_conference_image_alt', PAGE, 'Conference: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ From the Field (gallery collection)
    ('home_gallery_show', PAGE, 'Show "From the Field" photos', 'toggle', 'on',
     'The section appears only when Staff, Photos has at least one photo.'),
    ('home_gallery_eyebrow', PAGE, 'Photos: small label', 'text', 'Photos'),
    ('home_gallery_title', PAGE, 'Photos: heading', 'text', 'From the Field'),

    # ------------------------------------------------------------------ Resources quick links
    ('home_resources_show', PAGE, 'Show the resource quick links', 'toggle', 'on'),
    ('home_resources_eyebrow', PAGE, 'Resources: small label', 'text', 'Resources'),
    ('home_resources_title', PAGE, 'Resources: heading', 'text', 'Find it fast'),
    {'key': 'home_resources_links', 'page': PAGE, 'label': 'Resources: quick links', 'type': 'list',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'}],
     'hint': 'Four cards work best, each with a line of two to four words so the cards match in height. ' + _ICON_HINT,
     'value': [{'icon': 'book', 'title': 'Team Guides', 'text': 'Running a team',
                'url': '/resources'},
               {'icon': 'folder', 'title': 'Document Library', 'text': 'Bylaws and filings',
                'url': '/documents'},
               {'icon': 'clipboard', 'title': 'CalGames Rules', 'text': 'Rules and schedule',
                'url': '/calgames#rules'},
               {'icon': 'video', 'title': 'Conference Sessions', 'text': '2025 program',
                'url': '/conference/2025'}]},

    # ------------------------------------------------------------------ Volunteer call to action
    ('home_volunteer_show', PAGE, 'Show the volunteer call to action', 'toggle', 'on'),
    ('home_volunteer_eyebrow', PAGE, 'Volunteer: small label', 'text', 'Volunteer'),
    ('home_volunteer_title', PAGE, 'Volunteer: heading', 'text', 'Crew a match or host a session',
     'The Volunteer page says the rest in full: give this band its own short line rather than repeating it.'),
    ('home_volunteer_text', PAGE, 'Volunteer: one short line under the roles (optional)', 'text', '',
     'Leave empty when the heading and roles say enough. Do not repeat the Volunteer page summary.'),
    {'key': 'home_volunteer_roles', 'page': PAGE, 'label': 'Volunteer: example roles', 'type': 'list',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'label', 'label': 'Role (two or three words)', 'type': 'text'}],
     'hint': 'Three to five roles, shown as a row of icons. ' + _ICON_HINT,
     'value': [{'icon': 'field', 'label': 'Field Reset'},
               {'icon': 'clipboard', 'label': 'Scorekeeping'},
               {'icon': 'mic', 'label': 'Workshop Instructor'},
               {'icon': 'route', 'label': 'Load-In'}]},
    ('home_volunteer_button_label', PAGE, 'Volunteer: button text', 'text', 'See volunteer roles'),
    ('home_volunteer_button_url', PAGE, 'Volunteer: button link', 'url', '/volunteer'),

    # ------------------------------------------------------------------ Calendar preview (events table)
    ('home_calendar_show', PAGE, 'Show the calendar preview', 'toggle', 'on',
     'Lists the next three dates from Staff, Events that are not already in the next events strip. When there are '
     'none, the band shrinks to one line with the subscribe and full calendar buttons.'),
    ('home_calendar_eyebrow', PAGE, 'Calendar: small label', 'text', 'Calendar'),
    ('home_calendar_title', PAGE, 'Calendar: heading', 'text', 'On the Calendar'),
    ('home_calendar_button_label', PAGE, 'Calendar: button text', 'text', 'Full calendar'),
    ('home_calendar_button_url', PAGE, 'Calendar: button link', 'url', '/calendar'),
    ('home_calendar_quiet_title', PAGE, 'Calendar: heading when no other dates are set', 'text',
     'Add every new date to your calendar',
     'Replaces the date cards while the calendar has nothing beyond the next events strip.'),
    ('home_calendar_subscribe_label', PAGE, 'Calendar: subscribe button text', 'text', 'Subscribe',
     'Opens the calendar feed in the calendar app of the visitor. Shown with the heading above.'),

    # ------------------------------------------------------------------ Merch strip
    ('home_merch_show', PAGE, 'Show the merch strip', 'toggle', 'on'),
    ('home_merch_eyebrow', PAGE, 'Merch: small label', 'text', 'Merch'),
    ('home_merch_title', PAGE, 'Merch: heading', 'text', 'WRRF and CalGames Gear'),
    ('home_merch_text', PAGE, 'Merch: one sentence', 'text', 'Proceeds support our events.'),
    ('home_merch_button_label', PAGE, 'Merch: button text', 'text', 'See the merch'),
    ('home_merch_button_url', PAGE, 'Merch: button link', 'url', '/merch'),
    ('home_merch_image', PAGE, 'Merch: picture', 'image', '', 'Leave empty to show the brand illustration.'),
    ('home_merch_image_alt', PAGE, 'Merch: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ Sponsors (sponsors collection)
    ('home_sponsors_show', PAGE, 'Show sponsors and partners', 'toggle', 'on',
     'The strip appears only when Staff, Sponsors has at least one active entry. Names and logos only.'),
    ('home_sponsors_eyebrow', PAGE, 'Sponsors: small label', 'text', 'Thank you'),
    ('home_sponsors_title', PAGE, 'Sponsors: heading', 'text', 'Sponsors and Partners'),

    # ------------------------------------------------------------------ Follow WRRF (social feeds)
    ('home_social_show', PAGE, 'Show the Follow WRRF band (recent posts)', 'toggle', 'off',
     'The accounts and feeds are set in the Social media group. The footer always links the accounts.'),

    # ------------------------------------------------------------------ Contact and join band
    # The closing band has two states (owner, November 2026: "keep a contact-only band by default that links to the
    # contact form"). With no mailing list set for Home it is a contact band: the Contact blocks below and the one
    # contact button. Once a list in Mailing lists (Google Groups) has a join link or a group address and "Show on"
    # includes home, it becomes the join band: the Join blocks, the join button, and the same contact button.
    ('home_join_show', PAGE, 'Show the closing band (contact, and the mailing list once one exists)', 'toggle', 'on',
     'With no mailing list the band invites people to the contact form. It becomes the join band by itself once a '
     'list in Mailing lists (Google Groups), in the Global group, has a join link or a group address and "Show on" '
     'includes home. Set the join link there, not here.'),
    ('home_contact_eyebrow', PAGE, 'Contact: small label', 'text', 'Contact',
     'The Contact blocks show while no mailing list is set for Home.'),
    ('home_contact_title', PAGE, 'Contact: heading', 'text', 'Have a question for WRRF?',
     'Leave blank to hide the band while no mailing list is set for Home.'),
    ('home_contact_text', PAGE, 'Contact: one sentence', 'text',
     'Ask about events, volunteering, or sponsorship through the contact form.'),
    ('home_join_eyebrow', PAGE, 'Join: small label', 'text', 'Stay in touch',
     'The Join blocks show once a mailing list is set for Home.'),
    ('home_join_title', PAGE, 'Join: heading', 'text', 'Get WRRF news by email'),
    ('home_join_text', PAGE, 'Join: one sentence', 'text',
     'Join our mailing list for event dates and registration news.',
     'Do not name a group or paste a link here: the button and its link come from Mailing lists (Google Groups) in '
     'the Global group.'),
    # The join button is the first row of "Mailing lists (Google Groups)" in the Global group whose "Show on" includes
    # home, and its words are the one join label (layout_footer_join, Global group). The old home_join_button_label
    # moved there (migration 176_maillists). Nothing in the band links to a group while no list is set.
    ('home_join_contact_label', PAGE, 'Contact and Join: contact button text', 'text', 'Contact WRRF',
     'The button shows in both states of the band.'),
    ('home_join_contact_url', PAGE, 'Contact and Join: contact button link', 'url', '/contact'),
]

# Earlier defaults that move to the current text even if a staff save stored them unchanged.
SUPERSEDED = {
    # the days did not match the published CalGames 2026 schedule (owner, 2026-12-30)
    'home_calgames_points': [[
        {'icon': 'wrench', 'title': 'Friday', 'text': 'Load-in and inspection'},
        {'icon': 'flag-checkered', 'title': 'Saturday', 'text': 'Practice and qualification matches'},
        {'icon': 'trophy', 'title': 'Sunday', 'text': 'Playoffs and awards'},
    ]],
    # the Merch page says proceeds pay for the events; Home now says the same
    'home_merch_text': ['Proceeds support our programs.'],
    # one wording for a finished countdown on Home, Calendar, CalGames, and Conference
    'home_next_countdown_done': ['This event has ended.'],
    # final quality pass: the empty tile says where the next date will appear instead of what is missing
    'home_next_none': ['The next date is not announced yet.'],
    # named the previous site's Google Group; the new groups do not exist yet, so the sentence names no group
    'home_join_text': ['Join the WRRF community Google Group for event dates and registration news.'],
    'home_next_last_label': ['Last held'],   # the date can be a Workshop Series day, not the event the tile names
    # the team packet is internal; the Volunteer page calls the session role "Workshop Instructor"
    'home_resources_links': [[
        {'icon': 'book', 'title': 'Team Guides', 'text': 'Running a team', 'url': '/resources'},
        {'icon': 'folder', 'title': 'Document Library', 'text': 'Bylaws and filings', 'url': '/documents'},
        {'icon': 'clipboard', 'title': 'CalGames Rules', 'text': 'Team packet', 'url': '/calgames#rules'},
        {'icon': 'video', 'title': 'Conference Sessions', 'text': '2025 program', 'url': '/conference/2025'},
    ], [
        {'icon': 'book', 'title': 'Team guides', 'text': 'References for building and running a team.', 'url': '/resources'},
        {'icon': 'folder', 'title': 'Document library', 'text': 'Bylaws, policies and public filings.', 'url': '/documents'},
        {'icon': 'clipboard', 'title': 'CalGames rules', 'text': 'Rule changes and the team packet.', 'url': '/calgames#rules'},
        {'icon': 'video', 'title': 'Conference sessions', 'text': 'The 2025 session list.', 'url': '/conference/2025'},
    ]],
    'home_volunteer_roles': [[
        {'icon': 'field', 'label': 'Field Reset'}, {'icon': 'clipboard', 'label': 'Scorekeeping'},
        {'icon': 'mic', 'label': 'Session Hosting'}, {'icon': 'route', 'label': 'Load-In'},
    ]],
    'home_stats': [[
        # the first CalGames year is not known: the tile says what is on record
        {'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'},
        {'number': '2008', 'label': 'CalGames Began', 'note': 'our off-season competition'},
        {'number': str(team_counts()['typical']), 'label': 'Teams at CalGames', 'note': 'in a typical season'},
        {'number': str(SESSIONS_2025_COUNT), 'label': 'Conference Sessions', 'note': 'at the 2025 Conference'},
    ], [
        # VB-11: the last label was in sentence case beside three Title Case labels (the sponsor one-pager prints the
        # labels as typed, without the capitals the Home stat style adds)
        {'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'},
        {'number': '2008', 'label': 'CalGames Began', 'note': 'our off-season competition'},
        {'number': str(team_counts()['typical']), 'label': 'Teams at CalGames', 'note': 'in a typical season'},
        {'number': str(SESSIONS_2025_COUNT), 'label': 'Conference sessions', 'note': 'at the 2025 Conference'},
    ], [
        {'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'},
        {'number': '2008', 'label': 'First CalGames', 'note': 'our off-season competition'},
        {'number': '40', 'label': 'Teams at CalGames', 'note': 'in a typical season'},
        {'number': '29', 'label': 'Conference sessions', 'note': 'at the 2025 Conference'},
    ], [
        # the old 2008 label, set in capitals by the stat style, read as the name of the robotics program
        {'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'},
        {'number': '2008', 'label': 'First CalGames', 'note': 'our off-season competition'},
        {'number': str(team_counts()['typical']), 'label': 'Teams at CalGames', 'note': 'in a typical season'},
        {'number': str(SESSIONS_2025_COUNT), 'label': 'Conference sessions', 'note': 'at the 2025 Conference'},
    ]],
    'home_hero_title': ['Building the Future Together', 'Student robotics,'],
    'home_hero_title_accent': ['all year.'],
    'home_hero_text': [
        'The <em>Western Region Robotics Forum</em> connects students, mentors, and educators to elevate competitive '
        'robotics across California and the West.',
    ],
    'home_volunteer_title': ['Every WRRF event runs on volunteers'],
    'home_volunteer_text': ['Most roles need no robotics experience.'],
    'home_intro_html': [
        '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California nonprofit corporation with IRS 501(c)(3) status.</p>'
        '<p>Our goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K-16 students. We do that by hosting <span class="highlight-purple">off-season robotics competitions</span>, running <span class="highlight-purple">educational conferences and workshops</span>, and connecting teams with the mentors, resources, and corporate partners they need to thrive.</p>'
        '<p>Though we are based in the San Francisco Bay Area, we support activities across the entire state of California.</p>',
    ],
}
