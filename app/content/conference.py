"""Editable content for the WRRF Conference section: the overview (/conference), which this year presents the
WRRF Workshop Series 2026, the 2025 session archive (/conference/2025) and past conferences (/conference/archive).

Keys start with conference_ (overview and shared labels), conference_2025_ (2025 page) and conference_archive_
(archive page) so site search sends visitors to the right URL. The starting data for the day cards, sessions, years
and topic filters lives in app/data/conference_data.py (owner decisions of 2026-11-11 and the archive dataset).
Fields labelled "staff only" are never shown on the website and never indexed by search.
"""
from ..data import conference_data as cd

PAGE = 'Conference'


def _text(name, label, hint=''):
    f = {'name': name, 'label': label, 'type': 'text'}
    if hint:
        f['hint'] = hint
    return f


def _url(name, label):
    return {'name': name, 'label': label, 'type': 'url'}


_FIRST_HINT = 'Write FIRST as <em>FIRST</em>.'
_FORM_HINT = ('One Google Form serves presenters and volunteers this year, so both form links hold the same address. '
              'Give one a new address to split them.')

BLOCKS = [
    # ------------------------------------------------------------------ search and browser tab
    ('meta_conference_title', PAGE, 'Overview: browser tab title', 'text', 'WRRF Workshop Series 2026'),
    ('meta_conference_description', PAGE, 'Overview: search and link preview description', 'textarea',
     'The WRRF Conference runs as three workshop days this year: hardware and software at Maker Nexus in Sunnyvale, '
     'business at Prospect High School in Saratoga.'),
    ('meta_conference_over_description', PAGE,
     'Overview after the last day: search and link preview description', 'textarea',
     'The WRRF Workshop Series 2026 ran as three workshop days: hardware and software at Maker Nexus in Sunnyvale, '
     'business at Prospect High School in Saratoga.',
     'Used instead of the description above once the last workshop day has passed (California time).'),
    ('meta_conference_2025_title', PAGE, '2025 sessions: browser tab title', 'text', 'WRRF Conference 2025 Sessions'),
    ('meta_conference_2025_description', PAGE, '2025 sessions: search and link preview description', 'textarea',
     'Schedule, sessions, and planning committee of the 2025 WRRF Conference at Notre Dame High School, San Jose.'),
    ('meta_conference_archive_title', PAGE, 'Past conferences: browser tab title', 'text', 'Past Conferences'),
    ('meta_conference_archive_description', PAGE, 'Past conferences: search and link preview description', 'textarea',
     'Every WRRF Conference by year, and the WRRF Robotics Workshops it grew out of.'),

    # ------------------------------------------------------------------ shared small labels
    ('conference_crumb_home', PAGE, 'Breadcrumb: first link (all Conference pages)', 'text', 'Home'),
    ('conference_crumb_conference', PAGE, 'Breadcrumb: Conference link (all Conference pages)', 'text', 'Conference'),

    # ------------------------------------------------------------------ overview: page head
    ('conference_head_eyebrow', PAGE, 'Overview: small label above the heading', 'text', "This year's Conference"),
    ('conference_head_title', PAGE, 'Overview: heading', 'text', 'WRRF Workshop Series 2026'),
    ('conference_head_summary', PAGE, 'Overview: one-line summary under the heading', 'textarea',
     'The Conference runs as three workshop days this year: hardware, software, and business.',
     'One or two short sentences.'),
    ('conference_head_cta_label', PAGE, 'Overview: first button text', 'text', 'See the three days'),
    ('conference_head_cta_url', PAGE, 'Overview: first button link', 'url', '#days'),
    ('conference_head_cta2_label', PAGE, 'Overview: second button text', 'text', 'Volunteer or present'),
    ('conference_head_cta2_url', PAGE, 'Overview: second button link', 'url', '#present'),
    ('conference_head_cta2_closed_label', PAGE, 'Overview: second button text once proposals are closed', 'text',
     'Volunteer',
     'Replaces the second button once every proposal deadline in the workshop days list has passed. The 2025 '
     'sessions page uses it too.'),
    ('conference_head_cta2_closed_url', PAGE, 'Overview: second button link once proposals are closed', 'url',
     '#volunteer'),
    ('conference_hero_image', PAGE, 'Overview: heading picture', 'image', '',
     'Leave empty to show the brand artwork. Wide pictures work best.'),
    ('conference_hero_image_alt', PAGE, 'Overview: heading picture description (alt text)', 'text', ''),
    ('conference_over_eyebrow', PAGE, 'Overview after the last day: small label above the heading', 'text', 'Recap'),
    ('conference_over_summary', PAGE, 'Overview after the last day: one-line summary under the heading', 'textarea',
     'Three workshop days were held in place of one Conference: hardware, software, and business.',
     'Shown instead of the summary above once the last workshop day has passed (California time).'),
    ('conference_over_cta_label', PAGE, 'Overview after the last day: button text', 'text', 'Past Conferences',
     'Replaces the two buttons above once the last workshop day has passed; the sign-ups are switched off too.'),
    ('conference_over_cta_url', PAGE, 'Overview after the last day: button link', 'url', '/conference/archive'),

    # ------------------------------------------------------------------ overview: countdown card in the page head
    ('conference_status_chip', PAGE, 'Countdown card: chip', 'text', 'Save the date'),
    ('conference_status_title', PAGE, 'Countdown card: heading', 'text', 'Next Workshop Day',
     'The day, its date and a live countdown come from the workshop days list.'),
    ('conference_status_title_live', PAGE, 'Countdown card: heading while a day is on', 'text', 'Today',
     'Replaces the heading above while the day is on; the chip is hidden then.'),
    ('conference_status_title_done', PAGE, 'Countdown card: heading after the day', 'text', 'Latest Workshop Day',
     'Shown if the page is still open when the day ends.'),
    ('conference_status_live', PAGE, 'Countdown card: text while a day is on', 'text', 'Happening now'),
    ('conference_status_done', PAGE, 'Countdown card: text after the day', 'text', 'This day has wrapped up.'),
    ('conference_status_none', PAGE, 'Countdown card: text when no day is ahead', 'text',
     'The 2026 workshop days are over. Thank you to every presenter, volunteer, and attendee.'),
    ('conference_over_chip', PAGE, 'Countdown card after the last day: chip', 'text', 'Held'),
    ('conference_over_card_title', PAGE, 'Countdown card after the last day: heading', 'text', 'Thank you'),

    # ------------------------------------------------------------------ overview: the three days
    ('conference_days_eyebrow', PAGE, 'Workshop days: small label', 'text', 'Three days, three themes'),
    ('conference_days_title', PAGE, 'Workshop days: heading', 'text', 'Pick your day'),
    ('conference_days_lead', PAGE, 'Workshop days: one line under the heading', 'text',
     'End times are to be announced.'),
    ('conference_mid_days_title', PAGE, 'Workshop days once a day has been held and another is ahead: heading', 'text',
     '{next} is next',
     'Shown in place of the heading above from the day after the first workshop day until the last one. Keep {next}: '
     'the page fills in the next day, for example Business Day.'),
    ('conference_mid_days_title_live', PAGE,
     'Workshop days once a day has been held and another is ahead: heading while that day is on', 'text',
     '{next} is today',
     'Replaces the heading above from the start of the next day until it ends. Keep {next}.'),
    ('conference_mid_days_lead', PAGE, 'Workshop days once a day has been held and another is ahead: one line', 'text',
     'Thank you to everyone who took part in the earlier days.',
     'Shown in place of the line above while some days are held and another is ahead. Leave empty to show nothing.'),
    ('conference_over_days_eyebrow', PAGE, 'Workshop days after the last day: small label', 'text', 'Day by day'),
    ('conference_over_days_title', PAGE, 'Workshop days after the last day: heading', 'text', 'The Three Days'),
    ('conference_over_days_lead', PAGE, 'Workshop days after the last day: one line under the heading', 'text',
     'All three days have been held.'),
    {'key': 'conference_series_days', 'page': PAGE, 'label': 'Workshop days: the days', 'type': 'list',
     'hint': ('One row per day, in date order. Open or closed is worked out from the deadline date and time in '
              'California time, so never type it. The calendar and the home page read Staff, Events: change a date or '
              'venue there too.'),
     'schema': cd.SERIES_DAY_SCHEMA, 'value': cd.SERIES_DAYS},
    ('conference_days_name_pattern', PAGE, 'Workshop days: card heading', 'text', '{name} Day',
     'Keep {name}: the page fills in the day theme.'),
    ('conference_days_starts_label', PAGE, 'Workshop days: word before the start time', 'text', 'Starts'),
    ('conference_days_started_label', PAGE, 'Workshop days: word before the start time once the day is over', 'text',
     'Started'),
    ('conference_days_range_word', PAGE, 'Workshop days: word between start and end time', 'text', 'to'),
    ('conference_days_open_label', PAGE, 'Workshop days: deadline chip while proposals are open', 'text', 'Open'),
    ('conference_days_open_text', PAGE, 'Workshop days: deadline text while proposals are open', 'text',
     'Proposals until {until}', 'Keep {until}: the page fills in the deadline, for example November 17 at noon.'),
    ('conference_days_closed_label', PAGE, 'Workshop days: deadline chip after the deadline', 'text', 'Proposals in',
     'Say it as good news: the proposals are in.'),
    ('conference_days_closed_text', PAGE, 'Workshop days: deadline text after the deadline', 'text',
     'Received by {until}',
     'Keep {until}: the page fills in the deadline that passed. The chip already says the proposals are in, so do '
     'not repeat it here.'),
    ('conference_days_past_label', PAGE, 'Workshop days: chip once the day is over', 'text', 'Held',
     'The Calendar says Held for a past event too. The past conferences page uses this chip on the series card.'),
    ('conference_days_next_label', PAGE, 'Workshop days: chip on the next day', 'text', 'Up next',
     'Marks the first day that is still ahead, here and on the past conferences page. While that day is on, the '
     'chip reads like the countdown card ("Countdown card: text while a day is on").'),
    ('conference_days_topics_label', PAGE, 'Workshop days: name of the topic list (read by screen readers)', 'text',
     'Topics'),
    ('conference_days_propose_label', PAGE, 'Workshop days: button while proposals are open', 'text',
     'Propose a workshop'),

    # ------------------------------------------------------------------ overview: attend, present, volunteer
    ('conference_take_eyebrow', PAGE, 'Take part: small label', 'text', 'Take part'),
    ('conference_take_title', PAGE, 'Take part: heading', 'text', 'Attend, present, or volunteer'),
    ('conference_attend_title', PAGE, 'Attend: heading', 'text', 'Attend'),
    ('conference_attend_text', PAGE, 'Attend: text', 'text', 'For robotics students, mentors, and teachers.'),
    ('conference_attend_cost', PAGE, 'Attend: admission', 'text',
     'Admission is planned to be free; details to be confirmed.'),
    ('conference_attend_signup_url', PAGE, 'Attend: sign-up link', 'url', '',
     'Leave empty while there is no attendee sign-up: the card then shows the Save the date button below '
     'instead.'),
    ('conference_attend_signup_label', PAGE, 'Attend: sign-up button text', 'text', 'Sign up to attend'),
    # Owner, November 2026: there is still no attendee sign-up link, so the card never promises one ("opens soon").
    # While there is none the card offers what a visitor can do today: save the date on the Calendar. The optional
    # line under it starts empty; staff can type one plain sentence.
    ('conference_attend_date_label', PAGE, 'Attend: button text while there is no sign-up link', 'text',
     'Save the date',
     'Shown while the sign-up link above is empty. It is not a sign-up: it opens the Calendar, where each day has '
     'an Add to calendar link. Leave empty to show no button.'),
    ('conference_attend_date_url', PAGE, 'Attend: button link while there is no sign-up link', 'url', '/calendar'),
    ('conference_attend_soon', PAGE, 'Attend: line while there is no sign-up link', 'text',
     '',
     'Optional. One short, plain sentence. Do not promise a sign-up that is not posted (no "opens soon"). Leave '
     'empty to show nothing.'),
    ('conference_present_title', PAGE, 'Present: heading', 'text', 'Present'),
    ('conference_present_text', PAGE, 'Present: text', 'text',
     'Lead a hands-on workshop or a talk: choose Workshop Instructor on the form.'),
    ('conference_present_closed_text', PAGE, 'Present: text once proposals are closed', 'text',
     'The call for workshop proposals is complete. Thank you to everyone who offered a session.',
     'Shown in place of the text and button above once every proposal deadline in the workshop days list has '
     'passed.'),
    ('conference_present_closed_link_label', PAGE, 'Present: link text once proposals are closed', 'text',
     'See the 2025 sessions',
     'A place to see what teams present, shown under the text above. Leave empty to show no link.'),
    ('conference_present_closed_link_url', PAGE, 'Present: link once proposals are closed', 'url', '/conference/2025'),
    ('conference_present_form_url', PAGE, 'Present: form link (presenters)', 'url', cd.FORM_URL, _FORM_HINT),
    ('conference_present_form_label', PAGE, 'Present: button text', 'text', 'Sign up to present'),
    ('conference_volunteer_title', PAGE, 'Volunteer: heading', 'text', 'Volunteer'),
    ('conference_volunteer_text', PAGE, 'Volunteer: text', 'text',
     'Join the Setup Crew or the Welcome Staff.'),
    ('conference_volunteer_form_url', PAGE, 'Volunteer: form link (volunteers)', 'url', cd.FORM_URL, _FORM_HINT),
    ('conference_volunteer_form_label', PAGE, 'Volunteer: button text', 'text', 'Sign up to volunteer'),
    ('conference_form_note', PAGE, 'Take part: note under the cards', 'text',
     'Both buttons open the Workshop Series 2026 Volunteer Registration form.',
     'Shown while both the Present and the Volunteer button are on the page.'),
    ('conference_external_note', PAGE, 'Sign-up buttons: words read by screen readers when the form is on another site',
     'text', 'opens Google Forms',
     'Added after the button text for screen readers, in parentheses, when the link leaves this website.'),

    # ------------------------------------------------------------------ overview: about
    ('conference_about_eyebrow', PAGE, 'About: small label', 'text', 'About the Conference'),
    ('conference_about_title', PAGE, 'About: heading', 'text', 'Where teams teach each other'),
    ('conference_intro', PAGE, 'About: text', 'html',
     '<p>The WRRF Conference grew out of WRRF\'s Workshops. Community members teach every session: students, '
     'mentors, and partners share what works in engineering, strategy, teams, and outreach.</p>',
     'Keep it under about 60 words.'),
    ('conference_about_link_label', PAGE, 'About: link text', 'text', 'See past conferences'),
    ('conference_about_link_url', PAGE, 'About: link', 'url', '/conference/archive'),
    ('conference_about_image', PAGE, 'About: picture', 'image', '', 'Leave empty to show the brand artwork.'),
    ('conference_about_image_alt', PAGE, 'About: picture description (alt text)', 'text', ''),
    {'key': 'conference_stats', 'page': PAGE, 'label': 'Numbers strip', 'type': 'list',
     'hint': 'Only figures WRRF can back up. Leave the list empty to hide the strip. The number {sessions} fills in the count of 2025 sessions from the 2025 session list (the lunch Q&A is not counted), so it is typed only once.',
     'schema': [_text('number', 'Number (digits only if it should count up)'), _text('suffix', 'After the number, such as +'),
                _text('label', 'Label'), _text('note', 'Small note')],
     'value': [
         {'number': '200', 'suffix': '+', 'label': 'Students and mentors', 'note': ''},
         {'number': '30', 'suffix': '+', 'label': 'Schools and groups', 'note': ''},
         {'number': '{sessions}', 'suffix': '', 'label': 'Sessions in 2025', 'note': 'Plus a lunch Q&A'},
         {'number': '6', 'suffix': '', 'label': 'Blocks in one day', 'note': ''},
     ]},

    # ------------------------------------------------------------------ overview: host or sponsor
    ('conference_host_eyebrow', PAGE, 'Host and sponsor: small label', 'text', 'Future conferences'),
    ('conference_host_title', PAGE, 'Host and sponsor: heading', 'text', 'Host or sponsor a Conference'),
    ('conference_host_text', PAGE, 'Host and sponsor: text', 'html',
     '<p>Hosting is free and brings a few hundred people to your campus. Sponsors and exhibitors are welcome.</p>'),
    ('conference_host_action_label', PAGE, 'Host and sponsor: hosting button text', 'text', 'Talk to us about hosting'),
    ('conference_host_url', PAGE, 'Host and sponsor: hosting button link', 'url', '/contact'),
    ('conference_partner_link_label', PAGE, 'Host and sponsor: sponsor button text', 'text', 'Sponsor WRRF'),
    ('conference_partner_link_url', PAGE, 'Host and sponsor: sponsor button link', 'url', '/contact/sponsor'),

    # ------------------------------------------------------------------ session lists (2025 page and past years)
    {'key': 'conference_topics', 'page': PAGE, 'label': 'Session lists: topic filters (every year)', 'type': 'list',
     'hint': ('One set of topics for every session of every year. Each session names exactly one of these in its '
              'Topic field. Renaming a topic here means renaming it in the sessions too.'),
     'schema': cd.TOPIC_SCHEMA, 'value': cd.TOPICS},
    ('conference_sessions_search_label', PAGE, 'Session lists: search field name', 'text', 'Search sessions'),
    ('conference_sessions_search_placeholder', PAGE, 'Session lists: search field example', 'text',
     'Search by title, team, or topic'),
    ('conference_sessions_topic_label', PAGE, 'Session lists: name of the topic filter', 'text', 'Topic'),
    ('conference_sessions_all_label', PAGE, 'Session lists: button that clears the topic filter', 'text', 'All'),
    ('conference_sessions_count_text', PAGE, 'Session lists: result count', 'text', '{shown} of {total} shown',
     'Keep {shown} and {total}: the page fills them in.'),
    ('conference_sessions_empty_text', PAGE, 'Session lists: when nothing matches', 'text',
     'Clear a filter or try another word to see more sessions.'),
    ('conference_sessions_reset_label', PAGE, 'Session lists: button that clears every filter', 'text', 'Clear filters'),

    # ------------------------------------------------------------------ 2025: page head
    ('conference_2025_crumb', PAGE, '2025 sessions: breadcrumb name', 'text', '2025 Sessions'),
    ('conference_2025_eyebrow', PAGE, '2025 sessions: small label', 'text', 'Past Conference'),
    ('conference_2025_title', PAGE, '2025 sessions: heading', 'text', '2025 Sessions'),
    ('conference_2025_summary', PAGE, '2025 sessions: summary', 'textarea',
     'The schedule, every session, and the teams that planned the day.'),
    {'key': 'conference_2025_facts', 'page': PAGE, 'label': '2025 sessions: key facts', 'type': 'list',
     'schema': [_text('term', 'Label'), _text('detail', 'Detail')],
     'value': [
         {'term': 'Date', 'detail': 'Sunday, September 7, 2025'},
         {'term': 'Venue', 'detail': 'Notre Dame High School, San Jose'},
         {'term': 'Check-In', 'detail': 'Manley Hall, 596 South Second Street'},
         {'term': 'Admission', 'detail': '$5 per person, volunteers free'},
     ]},

    # ------------------------------------------------------------------ 2025: schedule and day
    ('conference_2025_day_eyebrow', PAGE, '2025 sessions: schedule small label', 'text', 'The schedule'),
    ('conference_2025_day_title', PAGE, '2025 sessions: schedule heading', 'text', 'How the day ran'),
    {'key': 'conference_2025_schedule', 'page': PAGE, 'label': '2025 sessions: schedule rows', 'type': 'list',
     'hint': 'The Step names Session 1 to Session 6 and Lunch also give the session blocks below their time, so keep those names the same.',
     'schema': [_text('time', 'Time'), _text('title', 'Step'), _text('meta', 'Detail')],
     'value': [
         {'time': '8:20 to 8:50 a.m.', 'title': 'Check-In', 'meta': 'Registration and social'},
         {'time': '8:50 to 9 a.m.', 'title': 'Opening', 'meta': 'Opening information'},
         {'time': '9:10 to 10:40 a.m.', 'title': 'Session 1', 'meta': ''},
         {'time': '10:50 to 11:50 a.m.', 'title': 'Session 2', 'meta': ''},
         {'time': '11:50 a.m. to 12:30 p.m.', 'title': 'Lunch', 'meta': 'Districts and AB 506 Q&A'},
         {'time': '12:30 to 1:30 p.m.', 'title': 'Session 3', 'meta': ''},
         {'time': '1:40 to 2:40 p.m.', 'title': 'Session 4', 'meta': ''},
         {'time': '2:50 to 3:50 p.m.', 'title': 'Session 5', 'meta': ''},
         {'time': '4 to 5 p.m.', 'title': 'Session 6', 'meta': ''},
         {'time': '5 to 5:15 p.m.', 'title': 'Closing', 'meta': ''},
     ]},
    {'key': 'conference_2025_stats', 'page': PAGE, 'label': '2025 sessions: numbers', 'type': 'list',
     'hint': 'Leave the list empty to hide the numbers. {sessions} is the count of sessions in the session list below (the lunch Q&A is not counted), so it is typed only once.',
     'schema': [_text('number', 'Number'), _text('label', 'Label')],
     'value': [{'number': '{sessions}', 'label': 'Sessions, plus a lunch Q&A'}, {'number': '6', 'label': 'Session blocks'},
               {'number': '14', 'label': 'On the planning committee'}]},
    ('conference_2025_image', PAGE, '2025 sessions: picture beside the schedule', 'image', '',
     'Leave empty to show the brand artwork.'),
    ('conference_2025_image_alt', PAGE, '2025 sessions: picture description (alt text)', 'text', ''),
    ('conference_2025_partner_title', PAGE, '2025 sessions: community partner heading', 'text', 'Community Partner'),
    ('conference_2025_partner_text', PAGE, '2025 sessions: community partner text', 'html',
     '<p>Zero Waste Silicon Valley placed an e-waste recycling bin on site so attendees could recycle old technology.</p>'),
    ('conference_2025_partner_label', PAGE, '2025 sessions: community partner link text', 'text', 'About Zero Waste Silicon Valley'),
    ('conference_2025_partner_url', PAGE, '2025 sessions: community partner link', 'url', 'https://zerowastesv.org/about'),

    # ------------------------------------------------------------------ 2025: session archive
    ('conference_2025_sessions_eyebrow', PAGE, '2025 sessions: archive small label', 'text', 'Session archive'),
    ('conference_2025_sessions_title', PAGE, '2025 sessions: archive heading', 'text', 'Every Session'),
    ('conference_2025_sessions_lead', PAGE, '2025 sessions: archive intro', 'textarea',
     '{sessions} sessions ran in six blocks, plus a lunch Q&A. Each was live and in person, so this list is the record.',
     'Two short sentences at most. Keep {sessions}: the page fills in the count, and the list count above the sessions '
     'uses the same one.'),
    {'key': 'conference_2025_sessions', 'page': PAGE, 'label': '2025 sessions: the sessions', 'type': 'list',
     'hint': ('One row per session, in schedule order. Block must match a Step name in the schedule (Session 1, Lunch '
              'and so on): the sessions are grouped under it with its time. A row in the Lunch block is the lunch Q&A '
              'and is not counted as a talk or workshop. Never put a person\'s name in a shown field. ' + _FIRST_HINT),
     'schema': cd.SESSION_2025_SCHEMA, 'value': cd.SESSIONS_2025},

    # ------------------------------------------------------------------ 2025: gallery and planning committee
    ('conference_2025_gallery_title', PAGE, '2025 sessions: photo band heading', 'text', 'From the Day',
     'The band appears when photos are added under Photos with the section Conference.'),
    ('conference_2025_committee_eyebrow', PAGE, '2025 sessions: committee small label', 'text', 'Thank you'),
    ('conference_2025_committee_title', PAGE, '2025 sessions: committee heading', 'text', 'The 2025 Planning Committee'),
    {'key': 'conference_2025_committee', 'page': PAGE, 'label': '2025 sessions: planning committee', 'type': 'list',
     'hint': ('Group is the heading the member sits under (Co-Chairs, Advisor, Members). The page shows each member\'s '
              'team or role only; names stay in the staff-only field.'),
     'schema': cd.COMMITTEE_SCHEMA, 'value': cd.COMMITTEE_2025},
    ('conference_2025_thanks', PAGE, '2025 sessions: thank-you line', 'text', '',
     'Optional. Name teams or organizations, not people.'),
    ('conference_2025_next_title', PAGE, '2025 sessions: closing band heading', 'text',
     'This year: the WRRF Workshop Series 2026',
     'Shown until the last workshop day has passed. It names the series without asking people to join days that are over.'),
    ('conference_2025_next_over_title', PAGE, '2025 sessions: closing band heading after the last workshop day', 'text',
     'See every past Conference',
     'Shown with the Past Conferences button (Overview after the last day) once the last workshop day has passed.'),
    {'key': 'conference_2025_next_links', 'page': PAGE, 'label': '2025 sessions: closing band buttons', 'type': 'list',
     'hint': 'Up to three buttons.',
     'schema': [_text('label', 'Button text'), _url('url', 'Link')],
     'value': [{'label': 'See the three days', 'url': '/conference#days'},
               {'label': 'Volunteer or present', 'url': '/conference#present'}]},

    # ------------------------------------------------------------------ archive
    ('conference_archive_crumb', PAGE, 'Past conferences: breadcrumb name', 'text', 'Past Conferences'),
    ('conference_archive_eyebrow', PAGE, 'Past conferences: small label', 'text', 'Archive'),
    ('conference_archive_title', PAGE, 'Past conferences: heading', 'text', 'Past Conferences'),
    ('conference_archive_summary', PAGE, 'Past conferences: summary', 'textarea',
     'The Conference year by year, and the Workshops it grew out of.'),
    ('conference_archive_hero_image', PAGE, 'Past conferences: heading picture', 'image', '',
     'Leave empty to show the brand artwork.'),
    ('conference_archive_hero_image_alt', PAGE, 'Past conferences: heading picture description (alt text)', 'text', ''),
    {'key': 'conference_archive_years', 'page': PAGE, 'label': 'Past conferences: the years', 'type': 'list',
     'hint': ('One row per year. Series is conference or workshops. Turn Show off to keep a year for staff only (2005 '
              'and 2007 until WRRF confirms them). Empty fields are simply left out on the page. In notes, {sessions} '
              'is the count of 2025 sessions.'),
     'schema': cd.ARCHIVE_SCHEMA, 'value': cd.ARCHIVE_YEARS},
    {'key': 'conference_archive_sessions', 'page': PAGE, 'label': 'Past conferences: sessions of every other year',
     'type': 'list',
     'hint': ('One row per session; Year links it to its year. Sessions with a Block are grouped by block with filters '
              '(Conference years); the rest are listed under their Workshops year. Never put a person\'s name in a '
              'shown field.'),
     'schema': cd.ARCHIVE_SESSION_SCHEMA, 'value': cd.ARCHIVE_SESSIONS},
    ('conference_archive_timeline_eyebrow', PAGE, 'Past conferences: small label over the Conference years', 'text',
     'Newest first'),
    ('conference_archive_timeline_title', PAGE, 'Past conferences: heading of the Conference years', 'text', 'Conference Years'),
    ('conference_archive_series_show', PAGE, 'Past conferences: show the Workshop Series 2026 card', 'toggle', 'on'),
    ('conference_archive_series_eyebrow', PAGE, 'Past conferences: Workshop Series card, small label', 'text', 'This year'),
    ('conference_archive_series_over_eyebrow', PAGE,
     'Past conferences: Workshop Series card, small label after the last day', 'text', 'Held in {year}',
     'Keep {year}: the page fills in the year of the last workshop day.'),
    ('conference_archive_series_title', PAGE, 'Past conferences: Workshop Series card, heading', 'text',
     'WRRF Workshop Series 2026', 'The days and venues come from the workshop days list on the overview.'),
    ('conference_archive_series_link', PAGE, 'Past conferences: Workshop Series card, link text', 'text',
     'Workshop Series details'),
    ('conference_archive_held_label', PAGE, 'Past conferences: label on a year that was held', 'text', 'Held'),
    ('conference_archive_cancelled_label', PAGE, 'Past conferences: label on a year that was canceled', 'text', 'Canceled'),
    ('conference_archive_hosted_label', PAGE, 'Past conferences: words before the host', 'text', 'Hosted by'),
    ('conference_archive_organized_label', PAGE, 'Past conferences: words before the organizer', 'text', 'Organized by'),
    ('conference_archive_theme_label', PAGE, 'Past conferences: words before a theme', 'text', 'Theme:'),
    ('conference_archive_count_one', PAGE, 'Past conferences: count of one session', 'text', '1 session'),
    ('conference_archive_count_many', PAGE, 'Past conferences: count of several sessions', 'text', '{count} sessions',
     'Keep {count}: the page fills it in.'),
    ('conference_archive_sessions_link', PAGE, 'Past conferences: link text to a year page', 'text', 'See the sessions'),
    ('conference_archive_list_eyebrow', PAGE, 'Past conferences: session list small label', 'text', 'Session archive'),
    ('conference_archive_list_title', PAGE, 'Past conferences: session list heading', 'text', 'Sessions in {year}',
     'Keep {year}: the page fills in the year.'),
    ('conference_archive_list_lead', PAGE, 'Past conferences: session list intro', 'text',
     'Every session by time block, with titles as published.'),
    ('conference_archive_workshops_eyebrow', PAGE, 'Past conferences: Workshops small label', 'text', 'Before the Conference'),
    ('conference_archive_workshops_title', PAGE, 'Past conferences: Workshops heading', 'text', 'The WRRF Robotics Workshops'),
    ('conference_archive_workshops_lead', PAGE, 'Past conferences: Workshops intro', 'text',
     'Open a year to see its sessions on record.'),
    ('conference_archive_on_record', PAGE, 'Past conferences: heading over a Workshops year\'s sessions', 'text',
     'Sessions on Record'),
    ('conference_archive_gap_note_show', PAGE, 'Past conferences: show the note about unconfirmed years', 'toggle', 'off'),
    ('conference_archive_gap_note', PAGE, 'Past conferences: note about unconfirmed years', 'text',
     'Records for some years are unconfirmed.'),
]

# Defaults this release replaced: a stored value still equal to one of them is treated as untouched and moves to
# the new default (lists are handled by app/migrations/121_workshop_series.py).
SUPERSEDED = {
    # Fable visual pass: the 2025 page is named like its menu row (2025 Sessions) in the tab, the heading, and the
    # breadcrumb; the 2024 year row gained its weekday.
    'meta_conference_2025_title': ['WRRF Conference 2025'],
    'conference_2025_crumb': ['2025'],
    'conference_2025_title': ['Conference 2025'],
    'conference_archive_years': [cd.OLD_ARCHIVE_YEARS_NO_WEEKDAY],
    'meta_conference_title': ['WRRF Conference'],
    'meta_conference_description': [
        'A one-day gathering where robotics students, mentors and teachers teach each other. Attend, present, volunteer or host the WRRF Conference.'],
    'meta_conference_2025_description': [
        'Schedule, session archive and planning committee for the 2025 WRRF Conference at Notre Dame High School, San Jose.'],
    'meta_conference_archive_description': ['Every WRRF Conference by year, and the Workshops it grew out of.'],
    'conference_head_eyebrow': ['Learn from each other'],
    'conference_head_title': ['WRRF Conference'],
    'conference_head_summary': [
        'Robotics students, mentors and teachers teach each other. No paid speakers, no vendor pitches.',
        'Three workshop days in place of one Conference: one each for hardware, software, and business.',
        'Three workshop days replace the single Conference this year.'],
    'meta_conference_archive_title': ['Past conferences'],
    'conference_archive_crumb': ['Past conferences'],
    'conference_archive_title': ['Past conferences'],
    'conference_days_lead': ['Each day has its own theme. End times are to be announced.'],
    'conference_volunteer_text': ['Join the Setup Crew or the Welcome Staff. The same form covers every role.'],
    'conference_form_note': ['Both sign-up buttons open the WRRF Workshop Series 2026 Volunteer Registration form.'],
    'conference_head_cta_label': ['See the 2025 sessions'],
    'conference_head_cta_url': ['/conference/2025'],
    'conference_status_chip': ['To be announced'],
    'conference_status_title': ['Next Conference'],
    'conference_status_done': ['This Conference has ended.', 'This day has ended.'],
    # The band asked people to "join" a series whose first two days were already held.
    'conference_2025_next_title': ['Join the WRRF Workshop Series 2026'],
    'conference_intro': [
        '<p>The WRRF Conference grew out of WRRF\'s Workshops. Students, mentors, and partners lead sessions on '
        'engineering, strategy, teams, and outreach. No paid speakers, no vendor pitches.</p>',
        '<p>The Conference grew out of WRRF&rsquo;s Workshops, held since the early 2000s. Students and mentors choose parallel sessions on engineering, strategy, teams and outreach.</p>'],
    'conference_about_title': ['Where teams get better together'],
    'conference_about_link_label': ['See how it grew'],
    'conference_present_title': ['Present a session'],
    'conference_host_eyebrow': ['Host a Conference'],
    'conference_host_title': ['Host it at your school'],
    'conference_host_text': ['<p>Hosting is free and brings a few hundred people to your campus.</p>'],
    'conference_2025_summary': ['The schedule, every session and the people who planned the day.'],
    'conference_2025_next_title': ['Join the next one'],
    'conference_archive_timeline_title': ['Year by year'],
    'conference_archive_workshops_title': ['What the Workshops covered'],
    'conference_days_closed_text': ['Proposals closed {until}', 'Proposals were due {until}'],
    # Final review pass (November 29, 2026): the same facts, said as what happened or what a visitor can do next
    'conference_days_closed_label': ['Closed'],
    'conference_days_past_label': ['Past'],
    'conference_over_chip': ['Past'],
    'conference_sessions_empty_text': ['No session matches. Clear a filter or try another word.'],
    'conference_present_closed_text': [
        'Workshop proposals are closed for this series. Thank you to everyone who offered a session.'],
    # the topic filters gained a color each
    'conference_topics': [cd.OLD_TOPICS_NO_COLOR],
    # the card promised an attendee sign-up that was never posted (owner, November 2026: still no sign-up link)
    'conference_attend_soon': ['Attendee sign-up opens soon', 'No attendee sign-up is posted.'],
    'conference_status_none': ['The 2026 workshop days are over.'],
    'conference_present_text': [
        'Lead a hands-on workshop or a talk: choose Workshop Instructor on the form. Each day lists its proposal deadline.'],
    'conference_2025_sessions': ['sha256:760134fa6013f5a654e158d9aedd4f3ff51dee6b9be0bda52559cffb680b44d2'],
    'conference_2025_committee': ['sha256:d0c39503ae95c609166210c2981ecf02d6c8fa96bf42a40f288e8605d7cc98c1'],
    'conference_2025_sessions_lead': [
        'Six blocks ran through the day, plus a lunch Q&A. Sessions were not recorded or livestreamed.',
        '{sessions} sessions ran in six blocks, plus a lunch Q&A. Nothing was recorded or livestreamed.'],
    'conference_2025_facts': [[
        {'term': 'Date', 'detail': 'Sunday, September 7, 2025'},
        {'term': 'Venue', 'detail': 'Notre Dame High School, San Jose'},
        {'term': 'Start', 'detail': 'Learning Commons, Manley Hall, 596 South Second Street'},
        {'term': 'Admission', 'detail': '$5 per person, volunteers free'}]],
    'conference_2025_stats': [[
        {'number': '{sessions}', 'label': 'Talks and workshops'}, {'number': '6', 'label': 'Session blocks'},
        {'number': '14', 'label': 'On the planning committee'}]],
    'conference_stats': [[
        {'number': '200', 'suffix': '+', 'label': 'Students and mentors', 'note': ''},
        {'number': '30', 'suffix': '+', 'label': 'Schools and groups', 'note': ''},
        {'number': '{sessions}', 'suffix': '', 'label': 'Talks and workshops in 2025', 'note': ''},
        {'number': '6', 'suffix': '', 'label': 'Blocks in one day', 'note': ''}]],
}
