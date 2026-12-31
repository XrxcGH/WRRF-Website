"""CalGames sub-brand pages: every visitor-facing string, link, list and picture on /calgames, the two year
recaps and the archive. Staff group: "CalGames".

Facts come from the owner's decisions of 2026-11-11 (free for every in-person spectator, parking the only possible
cost, a free YouTube live stream; the 2026 documents stay internal, because the event ran on
different rules and details (owner, 2026-12-30); calgames.org will forward here (owner, 2026-12-28);
four-team alliances and streamlined
inspection expected for 2027; Mentor and Human Player Matches to be confirmed), the CalGames 2026 season files
(Team Information Packet, Team Registration Plan: used only where the owner confirmed it as 2026 practice; no exhibition
matches were played in 2026 (owner, 2026-12-30)), the Brand and Document Standards (the off-season event notice), the venue partner fact sheet
(the hosting band, hidden until published) and the previous site (archive years, team volunteer requirement).
Results links are not typed here: they live in the archive rows. Dates and venues of past years live ONCE, in the archive list
`calgames_archive_years`; the year pages, the overview stats and search all read that list.
The next edition's date comes from the events collection (Staff, Events, kind CalGames), never from here.
"""
from __future__ import annotations

import json

from ..data.history import ARCHIVE_KEY, ARCHIVE_SCHEMA, OLD_ARCHIVE_ROWS, archive_rows, team_counts

_TEAMS = team_counts()   # the archive's own figures: the starting copy of every team-count statement is worked out here


def _one_day_unhyphenated(rows: list[dict]) -> list[dict]:
    """The archive rows as they read before the quality pass of 2026-11-29 hyphenated "One-day event." (2009): a
    SUPERSEDED value, so a list a staff member saved without changing anything still follows the corrected rows."""
    return [dict(r, notes=r['notes'].replace('One-day event.', 'One day event.')) for r in rows]

PAGE = 'CalGames'

ICON_HINT = ('Icon names: trophy, bolt, gear, robot, wrench, code, bulb, school, graduation, map, ticket, shirt, clipboard, '
             'book, video, camera, shield, award, target, rocket, handshake, team, question, check-circle, hammer, puzzle, '
             'flag-checkered, route, stage, field, parking, food, accessibility, hand-heart, calendar, clock, users, star.')
IMAGE_HINT = 'Leave empty to show the CalGames brand illustration. Upload a photo (wide, 3 by 2) and describe it below.'
THUMB_HINT = 'Leave empty to show the brand illustration. Upload a square picture and describe it below.'

BLOCKS = [
    # ================================================================== overview: page head and status
    ('meta_calgames_title', PAGE, 'Overview: browser tab title', 'text', 'CalGames'),
    ('meta_calgames_description', PAGE, 'Overview: description for search engines', 'textarea',
     'CalGames is the off-season robotics competition WRRF runs in the San Francisco Bay Area: status, what to '
     'expect, team registration, rules, free spectator access, volunteering, and results back to 2008.'),
    ('calgames_crumb_home', PAGE, 'Breadcrumb: home label', 'text', 'Home'),
    ('calgames_crumb', PAGE, 'Breadcrumb: CalGames label', 'text', 'CalGames'),
    ('calgames_external_note', PAGE, 'Links to other websites: words read by screen readers', 'text', 'external site',
     'Added after the link text for screen readers, in parentheses, on every CalGames link that leaves this website '
     '(The Blue Alliance, FRC Events, calgames.org, YouTube). Those links also end in the external-link icon.'),
    ('calgames_eyebrow', PAGE, 'Overview: label above the heading', 'text', 'Off-season robotics competition'),
    ('calgames_title', PAGE, 'Overview: page heading', 'text', 'CalGames'),
    ('calgames_summary', PAGE, 'Overview: one-line summary under the heading', 'html',
     '<em>FIRST</em>&reg; Robotics Competition matches each fall in the Bay Area, run by WRRF volunteers.',
     'One sentence, 35 words at most. Keep <em>FIRST</em>&reg; with the mark here: it is the first use on the page.'),
    {'key': 'calgames_head_actions', 'page': PAGE, 'label': 'Overview: page head buttons', 'type': 'list',
     'hint': 'The first button is gold, the second is outlined. Two at most.',
     'schema': [{'name': 'label', 'label': 'Button text', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'}],
     'value': [{'label': 'Team Registration', 'url': '#registration'},
               {'label': 'Coming to watch', 'url': '#watch'}]},
    ('calgames_hero_image', PAGE, 'Overview: page head picture', 'image', '', IMAGE_HINT),
    ('calgames_hero_image_alt', PAGE, 'Overview: page head picture description (alt text)', 'text', ''),

    ('calgames_status_eyebrow', PAGE, 'Status card: label', 'text', 'Next CalGames'),
    ('calgames_status_none', PAGE, 'Status card: heading when no CalGames event is on the calendar', 'text',
     'Dates to be announced',
     'The card shows the next CalGames event from Staff, Events (kind CalGames). This text shows when there is none.'),
    ('calgames_status_live', PAGE, 'Countdown: text while the event is on', 'text', 'Happening now'),
    ('calgames_status_done', PAGE, 'Countdown: text after the event', 'text', 'This CalGames has wrapped up.'),
    ('calgames_announcement', PAGE, 'Status card: what just happened', 'html',
     'CalGames 2026 was held October 16 to 18, 2026, at Woodside High School.',
     'One sentence about the last event. It shows (with the link below) only while the next CalGames has no date; '
     'once a date is set in Staff, Events, the card shows the countdown instead.'),
    ('calgames_status_link_label', PAGE, 'Status card: link text (optional)', 'text', '',
     'Leave empty for no link. The recap cards further down already link to the last two events.'),
    ('calgames_status_link_url', PAGE, 'Status card: link', 'url', '/calgames/2026'),
    ('calgames_results_url', PAGE, 'Status card: live teams and results link (during the event)', 'url', '',
     'For example, The Blue Alliance page of the event that is on now. Leave blank between events: the results of '
     'past years come from the archive list.'),
    ('calgames_results_label', PAGE, 'Status card: results button text', 'text', 'Teams and Results'),

    # ================================================================== overview: what it is
    ('calgames_about_eyebrow', PAGE, 'What it is: label (optional)', 'text', ''),
    ('calgames_about_title', PAGE, 'What it is: heading', 'text', 'Real matches, relaxed on purpose'),
    ('calgames_about', PAGE, 'What it is: text', 'html',
     '<p>Real rankings, playoffs, and awards, with more matches and drive practice.</p>',
     'About 25 words. This is the one place the page explains CalGames.'),
    ('calgames_about_image', PAGE, 'What it is: picture', 'image', '', IMAGE_HINT),
    ('calgames_about_image_alt', PAGE, 'What it is: picture description (alt text)', 'text', ''),
    {'key': 'calgames_about_points', 'page': PAGE, 'label': 'What it is: icon points', 'type': 'list',
     'hint': 'One to three short points with an icon. Spectator facts (free admission, the live stream) live once, in '
             'Coming to watch. ' + ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'text', 'label': 'Point (a few words)', 'type': 'text'}],
     'value': [{'icon': 'school', 'text': 'Rookie teams welcome'}]},

    # ================================================================== overview: at a glance
    ('calgames_show_glance', PAGE, 'At a glance: show this band', 'toggle', 'on'),
    ('calgames_glance_eyebrow', PAGE, 'At a glance: label (optional)', 'text', ''),
    ('calgames_glance_title', PAGE, 'At a glance: heading', 'text', 'The Weekend in Numbers'),
    {'key': 'calgames_glance', 'page': PAGE, 'label': 'At a glance: number tiles', 'type': 'list',
     'hint': 'Only numbers WRRF can back up (never a figure from a draft plan). Number: digits only (a + or ~ is '
             'fine). Three or four tiles fit best.',
     'schema': [{'name': 'number', 'label': 'Number', 'type': 'text'},
                {'name': 'label', 'label': 'What it counts (two or three words)', 'type': 'text'},
                {'name': 'note', 'label': 'Small note (optional)', 'type': 'text'}],
     'value': [{'number': '3', 'label': 'Days', 'note': 'Friday to Sunday'},
               {'number': str(_TEAMS['typical']), 'label': 'Teams',
                'note': f"Typical season; {_TEAMS['low']} to {_TEAMS['high']} since {_TEAMS['first']}"},
               {'number': '6', 'label': 'Robots per match', 'note': 'In qualifying: two alliances of three'}]},

    # ================================================================== overview: how it works
    ('calgames_show_how', PAGE, 'How it works: show this band', 'toggle', 'off',
     'Off by default: the CalGames bar under the menu already links Register, Rules and Schedule, and Volunteer.'),
    ('calgames_how_eyebrow', PAGE, 'How it works: label', 'text', 'How it works'),
    ('calgames_how_title', PAGE, 'How it works: heading', 'text', 'Four steps to the field'),
    {'key': 'calgames_steps', 'page': PAGE, 'label': 'How it works: steps', 'type': 'list',
     'hint': 'Four short steps. Each link jumps to the part of the page that has the detail, so the text line can '
             'stay empty. ' + ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Step', 'type': 'text'},
                {'name': 'text', 'label': 'What it means (optional)', 'type': 'textarea'},
                {'name': 'url', 'label': 'Link (optional)', 'type': 'url'},
                {'name': 'link_label', 'label': 'Link text', 'type': 'text'}],
     'value': [{'icon': 'clipboard', 'title': 'Register', 'text': '', 'url': '#registration',
                'link_label': 'Registration'},
               {'icon': 'wrench', 'title': 'Build', 'text': '', 'url': '#rules', 'link_label': 'Rule changes'},
               {'icon': 'trophy', 'title': 'Compete', 'text': '', 'url': '#expect', 'link_label': 'What to expect'},
               {'icon': 'hand-heart', 'title': 'Volunteer', 'text': '', 'url': '#volunteering',
                'link_label': 'Team shifts'}]},

    # ================================================================== overview: what to expect in 2027 (everybody plays)
    ('calgames_show_expect', PAGE, 'What to expect: show this band', 'toggle', 'on'),
    ('calgames_expect_eyebrow', PAGE, 'What to expect: label (optional)', 'text', ''),
    ('calgames_expect_title', PAGE, 'What to expect: heading', 'text', 'What to expect in 2027'),
    ('calgames_expect_lead', PAGE, 'What to expect: one line under the heading', 'textarea',
     'The 2027 CalGames Planning Committee decides on exhibition matches once the schedule takes shape.',
     'Say who decides and what it depends on. Never promise a format the Committee has not confirmed.'),
    ('calgames_expect_chip_expected', PAGE, 'What to expect: chip for a format expected to continue', 'text',
     'Expected'),
    ('calgames_expect_chip_tbc', PAGE, 'What to expect: chip for a format not confirmed yet', 'text', 'To be confirmed'),
    {'key': 'calgames_expect_items', 'page': PAGE, 'label': 'What to expect: formats', 'type': 'list',
     'hint': 'One card per format. Status: "expected" (expected to continue, may change) or "tbc" (to be confirmed). '
             'Change a status the moment the Committee decides. ' + ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Format (a name, in title case)', 'type': 'text'},
                {'name': 'text', 'label': 'What it means (one short line)', 'type': 'text'},
                {'name': 'status', 'label': 'Status: expected or tbc', 'type': 'text'}],
     'value': [{'icon': 'team', 'title': 'Four-Team Alliances', 'status': 'expected',
                'text': 'Three teams play; one is the backup.'},
               {'icon': 'check-circle', 'title': 'Streamlined Inspection', 'status': 'expected',
                'text': 'A safety self-check, then a quick look.'},
               {'icon': 'users', 'title': 'Mentor Matches', 'status': 'tbc',
                'text': 'Adults drive; a student coaches.'},
               {'icon': 'hand-heart', 'title': 'Human Player Matches', 'status': 'tbc',
                'text': 'Robot-free, so every team keeps playing.'}]},

    # ================================================================== overview: registration
    ('calgames_registration_eyebrow', PAGE, 'Registration: label (optional)', 'text', ''),
    ('calgames_registration_title', PAGE, 'Registration: heading', 'text', 'Team Registration'),
    ('calgames_registration_open', PAGE, 'Registration: open now', 'toggle', 'off',
     'Turn on when the registration form is live, and add its link below.'),
    ('calgames_registration_chip_open', PAGE, 'Registration: chip when open', 'text', 'Open now'),
    ('calgames_registration_chip_closed', PAGE, 'Registration: chip before it opens', 'text', 'Opening to be announced',
     'Shows until registration is turned on below. Say what comes next, never a date the Committee has not set.'),
    ('calgames_registration_image', PAGE, 'Registration: small picture beside the heading', 'image', '', THUMB_HINT),
    ('calgames_registration_image_alt', PAGE, 'Registration: small picture description (alt text)', 'text', ''),
    ('calgames_registration_wait', PAGE, 'Registration: status while the next CalGames has no date', 'text',
     'Opens once the dates and venue are set.',
     'Shows while registration is closed and Staff, Events has no dated CalGames. One short sentence.'),
    ('calgames_registration_dated', PAGE, 'Registration: status once the next CalGames has a date', 'text',
     'Dates are set. Watch this page for the form.',
     'Shows while registration is closed and Staff, Events has a dated CalGames. Turn registration on below when '
     'the form is live.'),
    ('calgames_registration', PAGE, 'Registration: text (optional)', 'html', '',
     'One or two short sentences, only if the facts below leave something out. Keep dates out of it: the status line '
     'above carries them. Do not link a mailing list or Google Group here: the line and link for the list are added '
     'by themselves from Mailing lists (Google Groups) in the Global group.'),
    # The old registration text linked the previous site's Google Group inside the sentence. The link now comes from
    # the mailing lists (list block maillists, "Show on" includes calgames); with no list the line is not printed.
    ('calgames_registration_list_text', PAGE, 'Registration: sentence before the mailing list link', 'text',
     'Our mailing list hears first when registration opens.',
     'Shows only while registration is closed and a list in Mailing lists (Google Groups), in the Global group, has '
     'a join link or a group address and "Show on" includes CalGames. The link after it is that list\'s button: set '
     'the link and its text there. Leave blank to show no line.'),
    ('calgames_registration_facts_title', PAGE, 'Registration: facts heading', 'text', 'How slots work'),
    {'key': 'calgames_registration_facts', 'page': PAGE, 'label': 'Registration: facts', 'type': 'list',
     'hint': 'Short facts about how a slot is held. No fee, cap, or deadline until the Committee sets them. Leave the '
             'list empty to hide it.',
     'schema': [{'name': 'term', 'label': 'Term (one or two words)', 'type': 'text'},
                {'name': 'text', 'label': 'Fact (one short sentence)', 'type': 'text'}],
     'value': [{'term': 'Order', 'text': 'Slots follow the order registrations are complete.'},
               {'term': 'Waitlist', 'text': 'Once the field is full; no charge until a slot opens.'},
               {'term': 'Consent', 'text': 'A WRRF form for everyone; a guardian signs for minors.'}]},
    ('calgames_registration_facts_note', PAGE, 'Registration: note under the facts', 'text',
     'As of CalGames 2026; 2027 to be confirmed.',
     'Say whether the facts are confirmed for the next CalGames. Clear it once they are.'),
    ('calgames_registration_url', PAGE, 'Registration: form link', 'url', '',
     'The registration form. The button shows only while registration is open.'),
    ('calgames_registration_button', PAGE, 'Registration: form button text', 'text', 'Register a team'),
    ('calgames_registration_ask', PAGE, 'Registration: question button text', 'text', 'Ask about registration'),
    ('calgames_registration_ask_url', PAGE, 'Registration: question button link', 'url', '/contact?topic=registration',
     'The contact form with the Team registration topic chosen: it works while the role email addresses are only '
     'proposals.'),

    # ================================================================== overview: rules, schedule, packet
    ('calgames_rules_eyebrow', PAGE, 'Rules: label (optional)', 'text', ''),
    ('calgames_rules_title', PAGE, 'Rules: heading', 'text', 'Rules and Schedule'),
    ('calgames_rules_image', PAGE, 'Rules: small picture beside the heading', 'image', '', THUMB_HINT),
    ('calgames_rules_image_alt', PAGE, 'Rules: small picture description (alt text)', 'text', ''),
    ('calgames_rules', PAGE, 'Rules: text', 'html',
     '<p>The latest <em>FIRST</em> Robotics Competition game, with a few rule changes.</p>',
     'One or two sentences. Do not restate draft documents here: link to them.'),
    {'key': 'calgames_packet', 'page': PAGE, 'label': 'Rules: documents', 'type': 'list',
     'hint': 'The documents teams look for. A row with no link shows as a plain line; once the file is in Staff, '
             'Documents, paste its link here to give the row an Open button. ' + ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Document (its name, in title case)', 'type': 'text'},
                {'name': 'url', 'label': 'Direct link (optional)', 'type': 'url'},
                {'name': 'note', 'label': 'Note (optional, for example "PDF, updated May 2")', 'type': 'text'}],
     # 2026: the versions teams used, as published on calgames.org (owner, 2026-12-30); replace them for 2027
     'value': [{'icon': 'book', 'title': 'Rule Changes', 'note': '2026',
                'url': 'https://docs.google.com/document/d/1eiEJKbv4XZfz9gXICezaE24NKSZMgcTmf4UwkMkACRU/edit?usp=sharing'},
               {'icon': 'clock', 'title': 'Event Schedule', 'note': '2026, PDF',
                'url': '/assets/docs/calgames-2026-schedule.pdf'},
               {'icon': 'clipboard', 'title': 'Team Information Packet', 'url': '', 'note': ''},
               {'icon': 'award', 'title': 'Awards Slate', 'url': '', 'note': ''}]},
    ('calgames_packet_open', PAGE, 'Rules: link text for a document with a direct link', 'text', 'Open'),
    ('calgames_docs_missing', PAGE, 'Rules: note while a document has no link', 'html',
     '<p>Documents for the next CalGames will be posted here.</p>',
     'Shows only while a document above has no link and the documents button is hidden. Leave blank for no note.'),
    ('calgames_docs_label', PAGE, 'Rules: documents button text', 'text', 'CalGames documents'),
    ('calgames_docs_url', PAGE, 'Rules: documents button link', 'url', '',
     'Where teams find the rule changes and the schedule. Leave blank to hide the button. Do '
     'not use calgames.org: it forwards to this site, so the button would lead back here.'),

    # ================================================================== overview: coming to watch
    ('calgames_watch_eyebrow', PAGE, 'Coming to watch: label (optional)', 'text', ''),
    ('calgames_watch_title', PAGE, 'Coming to watch: heading', 'text', 'Coming to watch'),
    ('calgames_watch_chip_in_person', PAGE, 'Coming to watch: first chip', 'text', 'Free in person'),
    ('calgames_watch_chip_online', PAGE, 'Coming to watch: second chip', 'text', 'Free online'),
    ('calgames_watch_text', PAGE, 'Coming to watch: facts line', 'textarea',
     'The only cost may be parking near or at the event, depending on the host site.',
     'One or two short sentences. This is the one place the site states spectator costs.'),
    ('calgames_livestream_url', PAGE, 'Coming to watch: live stream link (during the event)', 'url', '',
     'The YouTube live stream. Leave blank between events. Must start with https://.'),
    ('calgames_livestream_label', PAGE, 'Coming to watch: live stream button text (when the link is set)', 'text',
     'Live stream on YouTube'),
    ('calgames_livestream_none', PAGE, 'Coming to watch: live stream line (while the link is blank)', 'text',
     'Free live stream on YouTube during the event'),
    ('calgames_watch_safety', PAGE, 'Coming to watch: safety line', 'text',
     'Eye protection for everyone in the pits and at the field'),

    # ================================================================== overview: volunteering
    ('calgames_volunteer_eyebrow', PAGE, 'Volunteering: label (optional)', 'text', ''),
    ('calgames_volunteer_title', PAGE, 'Volunteering: heading', 'text', 'Volunteer at CalGames'),
    ('calgames_volunteer_text', PAGE, 'Volunteering: text', 'textarea',
     'Team shifts and open roles are on the Volunteer page.',
     'One line that points to the Volunteer page. The shift requirement is stated there, once.'),
    ('calgames_volunteer_cta', PAGE, 'Volunteering: button text', 'text', 'Volunteer roles'),
    ('calgames_volunteer_url', PAGE, 'Volunteering: button link', 'url', '/volunteer'),
    ('calgames_volunteer_image', PAGE, 'Volunteering: picture', 'image', '', IMAGE_HINT),
    ('calgames_volunteer_image_alt', PAGE, 'Volunteering: picture description (alt text)', 'text', ''),

    # ================================================================== overview: conduct and off-season notice
    ('calgames_conduct_title', PAGE, 'Good to know, left: Code of Conduct heading', 'text', 'Code of Conduct'),
    ('calgames_conduct_text', PAGE, 'Good to know, left: Code of Conduct text', 'textarea',
     'Gracious Professionalism and safety first.'),
    ('calgames_conduct_label', PAGE, 'Good to know, left: link text', 'text', 'Read the Code of Conduct'),
    ('calgames_conduct_url', PAGE, 'Good to know, left: link', 'url', '/about#code-of-conduct'),
    ('calgames_notice_title', PAGE, 'Good to know, right: off-season notice heading', 'text', 'An Off-Season Event'),
    ('calgames_notice_text', PAGE, 'Good to know, right: off-season notice text', 'html',
     'WRRF, not <em>FIRST</em>, runs CalGames and files the <em>FIRST</em> Off-Season Event Notice for it.',
     'Never imply that <em>FIRST</em> runs or backs CalGames. Keep <em>FIRST</em> in italics.'),

    # ================================================================== overview: host CalGames (hidden until ready)
    ('calgames_host_show', PAGE, 'Publish the "Host CalGames at your school" band', 'toggle', 'off',
     'Off until WRRF confirms the insurance and youth protection lines below and the hosting process is public. '
     'Signed-in staff see the band as a preview.'),
    ('calgames_host_preview', PAGE, 'Host band: staff preview note (only staff see it)', 'text',
     'Staff preview: visitors cannot see this band until it is published in Website Content, CalGames.'),
    ('calgames_host_title', PAGE, 'Host band: heading', 'text', 'Host CalGames at your school'),
    ('calgames_host_text', PAGE, 'Host band: text', 'textarea',
     'WRRF runs the event and your campus provides the space. We book 9 to 12 months ahead and welcome multi-year '
     'partners.'),
    ('calgames_host_provides_title', PAGE, 'Host band: first list heading', 'text', 'Your campus provides'),
    {'key': 'calgames_host_provides', 'page': PAGE, 'label': 'Host band: what the campus provides', 'type': 'list',
     'hint': 'A few words each. Source: the venue partner fact sheet.',
     'schema': [{'name': 'text', 'label': 'Item', 'type': 'text'}],
     'value': [{'text': 'Two gyms: field and pits'}, {'text': 'Several classrooms'},
               {'text': 'Trailer parking and field power'},
               # The load-in and load-out days are stated once, on the Volunteer page (list volunteer_loadin):
               # Thursday night to Sunday night (owner, 2026-11-13). This line only names the access a host gives.
               {'text': 'Access from Thursday night through Sunday night'}]},
    ('calgames_host_wrrf_title', PAGE, 'Host band: second list heading', 'text', 'WRRF brings'),
    {'key': 'calgames_host_wrrf', 'page': PAGE, 'label': 'Host band: what WRRF brings', 'type': 'list',
     'hint': 'A few words each. Confirm insurance and youth protection are in place before publishing.',
     'schema': [{'name': 'text', 'label': 'Item', 'type': 'text'}],
     'value': [{'text': 'Insurance naming your district'}, {'text': '60 to 80 trained volunteers'},
               {'text': 'An emergency plan and a first aid station'}, {'text': 'Floor protection and full cleanup'}]},
    ('calgames_host_cta', PAGE, 'Host band: button text', 'text', 'Talk to us about hosting'),
    ('calgames_host_url', PAGE, 'Host band: button link', 'url', '/contact?topic=calgames'),

    # ================================================================== overview: history teaser and sponsors
    ('calgames_show_history', PAGE, 'History: show this band', 'toggle', 'on'),
    ('calgames_history_eyebrow', PAGE, 'History: label (optional)', 'text', ''),
    ('calgames_history_title', PAGE, 'History: heading', 'text', 'Every CalGames on Record'),
    ('calgames_history_cta', PAGE, 'History: archive card link text', 'text', 'Browse the archive'),
    ('calgames_recap_link', PAGE, 'History: recap card link text', 'text', 'Recap'),
    ('calgames_sponsors_title', PAGE, 'Sponsors: heading (shows only when CalGames sponsors exist)', 'text',
     'Thank you to our sponsors',
     'Logos come from Staff, Sponsors (section CalGames or general).'),

    # ================================================================== year recaps (shared)
    ('calgames_recap_eyebrow', PAGE, 'Recaps: label above the heading', 'text', 'Event recap'),
    ('calgames_recap_facts_title', PAGE, 'Recaps: facts heading', 'text', 'The Weekend'),
    ('calgames_recap_results_title', PAGE, 'Recaps: results heading', 'text', 'Teams, Matches, and Awards'),
    ('calgames_recap_results_note', PAGE, 'Recaps: results note', 'text',
     'Every match and ranking, on The Blue Alliance.',
     'The links come from the archive list (Archive: every CalGames year): The Blue Alliance and, when it '
     'lists the event, FRC Events.'),
    ('calgames_recap_results_button', PAGE, 'Recaps: results button text', 'text', 'See the results'),
    ('calgames_recap_alliances_title', PAGE, 'Recaps: playoff results heading', 'text', 'Playoff Results'),
    ('calgames_recap_photos_title', PAGE, 'Recaps: photos heading (shows only when photos exist)', 'text', 'From the Field'),
    ('calgames_recap_stat_days', PAGE, 'Recaps: days figure label', 'text', 'Days',
     'The number comes from the dates in the archive list (for example October 16 to 18, 2026 is 3).'),
    ('calgames_recap_stat_edition', PAGE, 'Recaps: events held figure label', 'text', 'Events since 2008',
     'The number counts every archive year up to this one that was not canceled.'),
    ('calgames_recap_stat_edition_note', PAGE, 'Recaps: events held figure note', 'text', 'Including this one'),
    ('calgames_recap_more_title', PAGE, 'Recaps: heading for the links to other years (read by screen readers)', 'text',
     'More CalGames'),
    ('calgames_recap_archive_label', PAGE, 'Recaps: archive link text', 'text', 'The full archive since 2008'),

    # ================================================================== CalGames 2026
    ('meta_calgames_2026_title', PAGE, '2026: browser tab title', 'text', 'CalGames 2026'),
    ('meta_calgames_2026_description', PAGE, '2026: description for search engines', 'textarea',
     'CalGames 2026 recap: dates, venue, game, winning alliance, and team awards.'),
    ('calgames_2026_title', PAGE, '2026: page heading', 'text', 'CalGames 2026'),
    ('calgames_2026_summary', PAGE, '2026: one line under the heading', 'textarea',
     'A second straight year at Woodside High School.',
     'Lead with a fact (teams, matches, the winning alliance). Dates and venue come from the archive list '
     '(Archive: every CalGames year).'),
    ('calgames_2026_hero_image', PAGE, '2026: page head picture', 'image', '', IMAGE_HINT),
    ('calgames_2026_hero_image_alt', PAGE, '2026: page head picture description (alt text)', 'text', ''),
    ('calgames_2026_photo', PAGE, '2026: picture beside the facts', 'image', '', IMAGE_HINT),
    ('calgames_2026_photo_alt', PAGE, '2026: picture beside the facts (alt text)', 'text', ''),
    {'key': 'calgames_2026_stats', 'page': PAGE, 'label': '2026: number tiles', 'type': 'list',
     'hint': 'Add figures WRRF can back up, such as teams or matches played. The days and events-held tiles are '
             'worked out from the archive list. Number: digits only.',
     'schema': [{'name': 'number', 'label': 'Number', 'type': 'text'},
                {'name': 'label', 'label': 'What it counts (two or three words)', 'type': 'text'},
                {'name': 'note', 'label': 'Small note (optional)', 'type': 'text'}],
     'value': []},
    ('calgames_2026_video_url', PAGE, '2026: match video link (optional)', 'url', ''),
    ('calgames_2026_video_label', PAGE, '2026: match video button text', 'text', 'Watch match video'),

    # ================================================================== CalGames 2025
    ('meta_calgames_2025_title', PAGE, '2025: browser tab title', 'text', 'CalGames 2025'),
    ('meta_calgames_2025_description', PAGE, '2025: description for search engines', 'textarea',
     'CalGames 2025 recap: dates, venue, game, winning alliance, and team awards.'),
    ('calgames_2025_title', PAGE, '2025: page heading', 'text', 'CalGames 2025'),
    ('calgames_2025_summary', PAGE, '2025: one line under the heading', 'textarea',
     'CalGames was back on the field after a year away.',
     'Lead with what happened. Dates, venue, game, results, and awards come from the archive list (Archive: every '
     'CalGames year).'),
    ('calgames_2025_hero_image', PAGE, '2025: page head picture', 'image', '', IMAGE_HINT),
    ('calgames_2025_hero_image_alt', PAGE, '2025: page head picture description (alt text)', 'text', ''),
    ('calgames_2025_photo', PAGE, '2025: picture beside the facts', 'image', '', IMAGE_HINT),
    ('calgames_2025_photo_alt', PAGE, '2025: picture beside the facts (alt text)', 'text', ''),
    {'key': 'calgames_2025_stats', 'page': PAGE, 'label': '2025: number tiles', 'type': 'list',
     'hint': 'Add figures WRRF can back up, such as teams or matches played. The days and events-held tiles are '
             'worked out from the archive list. Number: digits only.',
     'schema': [{'name': 'number', 'label': 'Number', 'type': 'text'},
                {'name': 'label', 'label': 'What it counts (two or three words)', 'type': 'text'},
                {'name': 'note', 'label': 'Small note (optional)', 'type': 'text'}],
     'value': []},
    ('calgames_2025_video_url', PAGE, '2025: match video link (optional)', 'url', ''),
    ('calgames_2025_video_label', PAGE, '2025: match video button text', 'text', 'Watch match video'),

    # ================================================================== archive
    ('meta_calgames_archive_title', PAGE, 'Archive: browser tab title', 'text', 'CalGames Archive'),
    ('meta_calgames_archive_description', PAGE, 'Archive: description for search engines', 'textarea',
     'CalGames results back to 2008: dates, venues, games, winning alliances, and team awards, year by year.'),
    ('calgames_archive_crumb', PAGE, 'Archive: breadcrumb label', 'text', 'Archive'),
    ('calgames_archive_eyebrow', PAGE, 'Archive: label above the heading', 'text', 'Our results go back to 2008'),
    ('calgames_archive_title', PAGE, 'Archive: page heading', 'text', 'CalGames Archive'),
    ('calgames_archive_summary', PAGE, 'Archive: one line under the heading', 'textarea',
     'Every year on record: where it was played, the game, who won, and the team awards.'),
    ('calgames_archive_hero_image', PAGE, 'Archive: page head picture', 'image', '', IMAGE_HINT),
    ('calgames_archive_hero_image_alt', PAGE, 'Archive: page head picture description (alt text)', 'text', ''),
    {'key': ARCHIVE_KEY, 'page': PAGE, 'label': 'Archive: every CalGames year', 'type': 'list',
     'hint': 'One row per CalGames, with its alliances, awards, and links. The archive table, the year timeline, the '
             'figures, the 2025 and 2026 recaps, search, and /calgames/YEAR links all read this list, so a new year '
             'is added here. Fields marked staff only never show on the site.',
     'schema': [dict(f) for f in ARCHIVE_SCHEMA],
     'value': archive_rows()},
    # the stat style sets this label in capitals: "First CalGames" then read as the name of the robotics program
    # (RC1-07), so the label uses the words of the Home figure and never starts with that word
    ('calgames_archive_stat_first', PAGE, 'Archive: figures, first year label', 'text', 'Earliest Results',
     'Shown in capitals under the first year on record. Do not start it with the word "First": in capitals it '
     'reads as the name of the robotics program.'),
    ('calgames_archive_stat_held', PAGE, 'Archive: figures, events held label', 'text', 'Events since 2008'),
    # the canceled years are a note under the events held (the same fact, read from the years that were played); the
    # table and the season tiles still say plainly which years were canceled and why
    ('calgames_archive_stat_cancelled', PAGE, 'Archive: figures, note under events held (the canceled years)', 'text',
     'Every year but {years}',
     '{years} becomes the canceled years from the archive list (for example "2020 and 2024"); keep it. The note '
     'shows only when a year was canceled.'),
    ('calgames_archive_list_and', PAGE, 'Archive: figures, the word before the last year in that note', 'text', 'and',
     'Joins the canceled years: "2020 and 2024", or "2020, 2024, and 2030" (the comma is added by itself).'),
    ('calgames_archive_stat_venues', PAGE, 'Archive: figures, host venues label', 'text', 'Host venues'),
    ('calgames_archive_stat_most', PAGE, 'Archive: figures, largest field label', 'text', 'Most teams',
     'The number is the largest team count in the archive list, worked out by itself.'),
    ('calgames_archive_stat_most_note', PAGE, 'Archive: figures, largest field note', 'text', 'In {year}',
     '{year} becomes the year with the most teams; keep it.'),
    ('calgames_archive_leaders_title', PAGE, 'Archive: most wins heading', 'text', 'Most CalGames Wins',
     'The list is worked out from the winning alliances in the archive: the top four teams (and ties) with more '
     'than one win.'),
    ('calgames_archive_leaders_note', PAGE, 'Archive: most wins note', 'text', 'Years on the winning alliance'),
    ('calgames_archive_leaders_unit', PAGE, 'Archive: word after each number of wins', 'text', 'wins'),
    ('calgames_archive_timeline_label', PAGE, 'Archive: year timeline name for screen readers', 'text', 'Jump to a year'),
    ('calgames_archive_h_years', PAGE, 'Archive: heading for the figures, timeline, and table (read by screen readers)',
     'text', 'CalGames Year by Year'),
    ('calgames_archive_h_more', PAGE, 'Archive: heading for the outside links (read by screen readers)', 'text',
     'Results Elsewhere'),
    ('calgames_archive_status_held', PAGE, 'Archive: held label', 'text', 'Held'),
    ('calgames_archive_status_cancelled', PAGE, 'Archive: canceled label', 'text', 'Canceled'),
    ('calgames_archive_status_recap', PAGE, 'Archive: recap page label', 'text', 'Recap page'),
    ('calgames_archive_planned', PAGE, 'Archive: dates of a canceled year', 'text', 'Planned for {dates}',
     '{dates} becomes the planned dates from the archive list; keep it.'),
    ('calgames_archive_filter_label', PAGE, 'Archive: search box label', 'text', 'Search the archive'),
    ('calgames_archive_filter_placeholder', PAGE, 'Archive: search box hint', 'text', 'Year, venue, game, team, or award'),
    ('calgames_archive_filter_venue', PAGE, 'Archive: venue filter label', 'text', 'Venue'),
    ('calgames_archive_filter_venue_all', PAGE, 'Archive: venue filter, every venue', 'text', 'Every venue'),
    ('calgames_archive_filter_decade', PAGE, 'Archive: decade filter name for screen readers', 'text', 'Decade'),
    ('calgames_archive_filter_all', PAGE, 'Archive: "all years" filter', 'text', 'All years'),
    ('calgames_archive_filter_reset', PAGE, 'Archive: link that clears the filters', 'text', 'Show every year'),
    ('calgames_archive_empty', PAGE, 'Archive: text when nothing matches the filter', 'text',
     'Try another search: a year, venue, game, team, or award.'),
    ('calgames_archive_sort_label', PAGE, 'Archive: words before the sort buttons (phones and tablets)', 'text', 'Sort by',
     'On small screens the column heads become a row of sort buttons; these words introduce them.'),
    ('calgames_archive_none', PAGE, 'Archive: text when the archive list is empty', 'text', 'The archive is being rebuilt.'),
    ('calgames_archive_caption', PAGE, 'Archive: table name for screen readers', 'text', 'CalGames by year'),
    ('calgames_archive_col_year', PAGE, 'Archive: "Year" label (archive and recaps)', 'text', 'Year'),
    ('calgames_archive_col_dates', PAGE, 'Archive: "Dates" label (archive and recaps)', 'text', 'Dates'),
    ('calgames_archive_col_location', PAGE, 'Archive: "Location" column', 'text', 'Location'),
    ('calgames_archive_col_venue', PAGE, 'Archive: "Venue" label (recaps)', 'text', 'Venue'),
    ('calgames_archive_col_game', PAGE, 'Archive: "Game" label (archive and recaps)', 'text', 'Game'),
    ('calgames_archive_col_teams', PAGE, 'Archive: "Teams" label (archive and recaps)', 'text', 'Teams'),
    ('calgames_archive_col_winners', PAGE, 'Archive: "Winners" column', 'text', 'Winners'),
    ('calgames_archive_col_finalists', PAGE, 'Archive: "Finalists" column', 'text', 'Finalists'),
    ('calgames_archive_col_details', PAGE, 'Archive: details column name for screen readers', 'text', 'Details'),
    ('calgames_archive_col_notes', PAGE, 'Archive: "Notes" label (archive and recaps)', 'text', 'Notes'),
    ('calgames_archive_more', PAGE, 'Archive: button that opens a year\'s results (a year with awards)', 'text',
     'Alliances and awards'),
    ('calgames_archive_more_plain', PAGE, 'Archive: button that opens a year\'s results (no awards on record)', 'text',
     'Alliances'),
    ('calgames_archive_more_info', PAGE, 'Archive: button that opens a year\'s details (no results on record)', 'text',
     'Details'),
    ('calgames_archive_h_winners', PAGE, 'Archive: winning alliance heading (archive and recaps)', 'text', 'Winning Alliance'),
    ('calgames_archive_h_finalists', PAGE, 'Archive: finalist alliance heading (archive and recaps)', 'text', 'Finalist Alliance'),
    ('calgames_archive_h_semis', PAGE, 'Archive: semifinalists heading', 'text', 'Semifinalists'),
    ('calgames_archive_h_awards', PAGE, 'Archive: team awards heading (archive and recaps)', 'text', 'Team Awards'),
    ('calgames_archive_l_address', PAGE, 'Archive: "Address" label', 'text', 'Address'),
    ('calgames_archive_l_format', PAGE, 'Archive: "Playoff format" label', 'text', 'Playoff Format'),
    ('calgames_archive_link_tba', PAGE, 'Archive: The Blue Alliance link text (archive and recaps)', 'text', 'The Blue Alliance'),
    ('calgames_archive_link_frc', PAGE, 'Archive: FRC Events link text (archive and recaps)', 'text', 'FRC Events'),
    {'key': 'calgames_archive_links', 'page': PAGE, 'label': 'Archive: outside results links', 'type': 'list',
     'hint': 'Where to find match data and discussion for past years. Leave empty to hide.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'label', 'label': 'Link text', 'type': 'text'},
                {'name': 'note', 'label': 'What is there', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'}],
     'value': [{'icon': 'trophy', 'label': 'The Blue Alliance', 'note': 'Match results and rankings',
                'url': 'https://www.thebluealliance.com/'},
               {'icon': 'users', 'label': 'Chief Delphi', 'note': 'CalGames discussion threads',
                'url': 'https://www.chiefdelphi.com/tag/calgames'}]},
]

# Old defaults: a staff-saved value that still equals one of these moves to the new default.
SUPERSEDED = {
    # The link read as a claim that CalGames ran every year; the archive it opens lists the two years it did not.
    'calgames_recap_archive_label': ['Every year since 2008'],
    # One wording for a finished countdown on Home, Calendar, CalGames, and Conference.
    'calgames_status_done': ['This CalGames has ended.'],
    # The host list said "Sunday evening load-out"; load-out is Sunday night and load-in starts Thursday night (owner,
    # 2026-11-13).
    'calgames_host_provides': [[
        {'text': 'Two gyms: field and pits'}, {'text': 'Several classrooms'},
        {'text': 'Trailer parking and field power'},
        {'text': 'Thursday after-school access and Sunday evening load-out'},
    ]],
    'calgames_glance': [[
        {'number': '3', 'label': 'Days', 'note': 'Friday to Sunday'},
        {'number': '40', 'label': 'Teams', 'note': 'In a full field'},
        {'number': '6', 'label': 'Robots per match', 'note': 'Two alliances of three'},
        {'number': '9', 'label': 'Matches per team', 'note': 'In qualifying'},
    ], [
        {'number': '3', 'label': 'Days', 'note': 'Friday to Sunday'},
        {'number': str(_TEAMS['typical']), 'label': 'Teams',
         'note': f"Typical season; {_TEAMS['low']} to {_TEAMS['high']} since {_TEAMS['first']}"},
        {'number': '6', 'label': 'Robots per match', 'note': 'Two alliances of three'},
        {'number': '9', 'label': 'Matches per team', 'note': 'In qualifying'},
    ]],
    'calgames_announcement': [
        'CalGames 2026 was held <strong>October 16 to 18, 2026 at Woodside High School</strong> in Woodside, California. '
        'Thank you to every team, volunteer and sponsor who took part. <strong>CalGames 2027</strong> dates, venue and '
        'team registration will be announced on this page first.',
        'CalGames 2026 was held October 16 to 18, 2026 at Woodside High School. Dates for <strong>CalGames 2027</strong> '
        'come here first.',
        'CalGames 2026 was held October 16 to 18, 2026 at Woodside High School. Dates for <strong>CalGames 2027</strong> '
        'are to be announced.',
        # visual pass 2026-11-12 (FV-CG-16): a comma closes the year in a full date
        'CalGames 2026 was held October 16 to 18, 2026 at Woodside High School.',
    ],
    # visual pass 2026-11-12 (FV-CG-16): American usage ("As of"), and a plainer note under the events-held figure
    'calgames_registration_facts_note': ['As at CalGames 2026; 2027 to be confirmed.'],
    'calgames_recap_stat_edition_note': ['This one counted'],
    'calgames_about': [
        '<p>Real rankings, playoffs, and awards, with more matches and drive practice after the official season.</p>',
        '<p>More matches, more drive practice and more time together after the official season. Real rankings, '
        'playoffs and awards, with practice priority for rookies and field time for new drivers.</p>',
        '<p class="lead">CalGames is an annual <em>FIRST</em>&reg; Robotics Competition off-season event in the San '
        'Francisco Bay Area, presented by the Western Region Robotics Forum.</p>'
        '<p>Off-season events extend the robotics season well past the four-month build-and-compete window. That extra '
        'engagement time solidifies what students learned during the official season, and gives new members a '
        'low-pressure first look at competitive robotics right at the start of the school year.</p>',
        '<p>Real rankings, playoffs and awards, with more matches, drive practice and time together after the '
        'official season.</p>',
    ],
    'calgames_registration': [
        '<p><span class="pill pill-muted">Opens with the 2027 announcement</span></p><p>Team registration for CalGames '
        '2027 opens here once the venue and dates are confirmed. CalGames has historically capped its field, so join the '
        '<a href="https://groups.google.com/g/wrrf-community">WRRF community group</a> to hear about it first.</p>',
        '<p>Opens once the 2027 dates and venue are set. Returning teams get an early window, then it opens to all '
        'until the field is full.</p>',
        '<p>Returning teams get an early window, then it opens to all until the field is full.</p>',
        '<p>Returning teams register first, then it opens to all.</p>',
    ],
    'calgames_rules_title': ['Rules, schedule and team packet', 'Rules and schedule'],
    'calgames_status_link_label': ['CalGames 2026 recap'],
    'calgames_glance_eyebrow': ['At a glance'],
    'calgames_volunteer_eyebrow': ['Volunteering'],
    'calgames_volunteer_title': ['Every team fills a volunteer role'],
    'calgames_history_eyebrow': ['History'],
    'calgames_conduct_text': ['Gracious Professionalism in the pits and on the field. Follow safety direction at once.',
                              'Gracious Professionalism, and safety direction followed at once.'],
    'calgames_volunteer_text': ['Teams that skip their assigned shifts may lose a place at future CalGames.',
                                'Each team staffs shifts, assigned before the event. Teams that skip them may lose a place '
                                'at future CalGames.',
                                'Each team staffs assigned shifts. Teams that skip them may lose a place at future CalGames.'],
    'calgames_about_eyebrow': ['What it is'],
    'calgames_registration_eyebrow': ['For teams'],
    'calgames_notice_text': ['CalGames is run by WRRF, not by <em>FIRST</em>. WRRF files the <em>FIRST</em> Off-Season '
                             'Event Notice for each CalGames.'],
    'calgames_rules_eyebrow': ['Before you load in'],
    'calgames_summary': ['A weekend of <em>FIRST</em>&reg; Robotics Competition matches in the Bay Area, run by WRRF '
                         'volunteers for teams from across California.'],
    'calgames_2026_summary': ['Thank you to every team, volunteer and sponsor who took part.'],
    'meta_calgames_2026_description': ['CalGames 2026 recap: dates, venue, results and photos.',
                                       'CalGames 2026 recap: dates, venue and results.'],
    'meta_calgames_2025_description': ['CalGames 2025 recap: dates, venue and results.'],
    'meta_calgames_archive_description': ['Every CalGames since 2008: dates, venues, cancellations and notes, year by year.',
                                          'Every CalGames since 2008: dates, venues, games, winning alliances, and team '
                                          'awards, year by year.'],
    'calgames_archive_summary': ['Every year on record: when, where and what happened.'],
    # quality pass 2026-11-29: the label of the old "Canceled" figure; the block is now the note under "Events held"
    'calgames_archive_stat_cancelled': ['Cancelled', 'Canceled'],
    # RC1-07: set in capitals, the old label read like the name of the robotics program
    'calgames_archive_stat_first': ['First CalGames', 'CalGames Began'],
    # the first CalGames year is not known: these figures say what is on record
    'calgames_recap_stat_edition': ['Events held to date'],
    'calgames_archive_eyebrow': ['Since 2008'],
    'calgames_archive_stat_held': ['Events held'],
    'calgames_archive_status_cancelled': ['Cancelled'],
    'calgames_archive_filter_label': ['Filter the archive'],
    'calgames_archive_filter_placeholder': ['Year, venue or team'],
    'calgames_archive_empty': ['No year matches that filter.', 'No year matches that search.'],
    'calgames_recap_results_title': ['Teams, matches and awards'],
    'calgames_recap_results_note': ['Every match, ranking and award, on The Blue Alliance.'],
    'calgames_2025_summary': ['CalGames returned after the 2024 event was cancelled.',
                              'CalGames returned after the 2024 event was canceled.'],
    # quality pass 2026-11-29: status wording that leads with what comes next
    'calgames_status_none': ['Not announced yet'],
    'calgames_registration_chip_closed': ['Not open yet'],
    'calgames_expect_lead': ['Exhibition matches depend on scheduling and the 2027 CalGames Planning Committee.'],
    # the starting archive rows before the verified dataset (a list saved unchanged follows the new rows), and the
    # verified rows as first published, before the 2026-11-12 copy fixes (FV-CG-15, FV-CG-16: one spelling for the
    # Judges' Award and the Founder's Award, the hyphen in "Eight-alliance")
    ARCHIVE_KEY: [json.dumps(OLD_ARCHIVE_ROWS, ensure_ascii=False),
                  json.dumps(archive_rows(first_published=True), ensure_ascii=False),
                  # the same two sets of rows before "One-day event." gained its hyphen (quality pass 2026-11-29)
                  json.dumps(_one_day_unhyphenated(archive_rows(first_published=True)), ensure_ascii=False),
                  json.dumps(_one_day_unhyphenated(archive_rows()), ensure_ascii=False)],
    'calgames_rules': [
        '<p>CalGames is played on the most recent <em>FIRST</em> Robotics Competition game, sometimes with modified '
        'rules. The rule modifications, the event schedule and the team information packet are published here and in '
        'the <a href="/documents">document library</a> before each event.</p>',
        '<p>The latest <em>FIRST</em> Robotics Competition game, with a few CalGames rule changes.</p>',
    ],
    # ---- overview: the defaults before the owner's CalGames facts (2026-11-11): spectators, 2027, calgames.org
    'meta_calgames_description': [
        'CalGames is the off-season robotics competition WRRF runs in the San Francisco Bay Area: status, what to '
        'expect, team registration, rules, free spectator access, volunteering, and every year since 2008.',
        'CalGames is the off-season robotics competition WRRF runs in the San Francisco Bay Area: status, '
        'how it works, team registration, rules, volunteering and every year since 2008.'],
    'calgames_head_actions': [[{'label': 'Team registration', 'url': '#registration'},
                               {'label': 'How it works', 'url': '#how'}]],
    'calgames_results_label': ['Teams and results'],
    'calgames_about_points': [[{'icon': 'school', 'text': 'Rookie teams welcome'},
                               {'icon': 'ticket', 'text': 'Free to watch'}]],
    'calgames_steps': [[
        {'icon': 'clipboard', 'title': 'Register', 'text': 'Sign up when it opens.', 'url': '#registration',
         'link_label': 'Registration'},
        {'icon': 'wrench', 'title': 'Build', 'text': 'Match our rule changes.', 'url': '#rules', 'link_label': 'Rules'},
        {'icon': 'trophy', 'title': 'Compete', 'text': 'Qualifying, playoffs and awards.', 'url': '#history',
         'link_label': 'Past events'},
        {'icon': 'hand-heart', 'title': 'Volunteer', 'text': 'Crew a team shift.', 'url': '#volunteering',
         'link_label': 'Team shifts'}]],
    'calgames_registration_title': ['Team registration'],
    'calgames_registration_ask': ['Ask the registrar'],
    'calgames_packet': [[{'icon': 'book', 'title': 'Rule changes', 'url': '', 'note': ''},
                         {'icon': 'clock', 'title': 'Event schedule', 'url': '', 'note': ''},
                         {'icon': 'clipboard', 'title': 'Team information packet', 'url': '', 'note': ''}],
                        # no document had a link until the published 2026 rules and schedule (owner, 2026-12-30)
                        [{'icon': 'book', 'title': 'Rule Changes', 'url': '', 'note': ''},
                         {'icon': 'clock', 'title': 'Event Schedule', 'url': '', 'note': ''},
                         {'icon': 'clipboard', 'title': 'Team Information Packet', 'url': '', 'note': ''},
                         {'icon': 'award', 'title': 'Awards Slate', 'url': '', 'note': ''}]],
    'calgames_livestream_label': ['Watch the livestream'],
    # calgames.org will forward to this site, so a button to it would lead back here (owner, 2026-12-28)
    'calgames_docs_label': ['2026 documents on calgames.org', 'CalGames 2026 documents'],
    # the 2026 documents stay internal (owner, 2026-12-30)
    'calgames_docs_missing': ['<p>The 2026 documents are not posted here yet. <a href="/contact?topic=calgames">Ask us for a copy</a>.</p>'],
    'calgames_docs_url': ['https://calgames.org/'],
}
