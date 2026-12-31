"""Calendar page (/calendar). Events themselves are a staff-managed collection (Staff, Events); every label,
heading and message around them is a block here. Keys start with `calendar_` so site search maps them to /calendar.
Row labels used by event rows elsewhere on the site (layout_event_*) stay with the layout.
"""

PAGE = 'Calendar'

BLOCKS = [
    ('meta_calendar_title', PAGE, 'Browser tab title', 'text', 'Calendar'),
    ('meta_calendar_description', PAGE, 'Search engine and link preview description', 'textarea',
     'Upcoming and past WRRF events, including CalGames and the WRRF Conference, with a calendar feed you can subscribe to.'),

    # ---- page head
    ('calendar_crumb_home', PAGE, 'Breadcrumb: first item', 'text', 'Home'),
    ('calendar_crumb', PAGE, 'Breadcrumb: this page', 'text', 'Calendar'),
    ('calendar_hero_eyebrow', PAGE, 'Page head: small label', 'text', 'Dates'),
    ('calendar_hero_title', PAGE, 'Page head: heading', 'text', 'Calendar'),
    ('calendar_hero_summary', PAGE, 'Page head: one-line summary', 'textarea',
     'Every WRRF date in one place.'),
    ('calendar_hero_image', PAGE, 'Page head: picture', 'image', '',
     'Leave empty to show the WRRF artwork.'),
    ('calendar_hero_image_alt', PAGE, 'Page head: picture description (alt text)', 'text', ''),

    # ---- next event
    ('calendar_next_eyebrow', PAGE, 'Next event: small label', 'text', 'Next up'),
    ('calendar_next_live', PAGE, 'Next event: text while it is happening', 'text', 'Happening now'),
    ('calendar_next_done', PAGE, 'Next event: text when it has ended', 'text', 'This event has wrapped up.'),
    ('calendar_next_starts', PAGE, 'Next event: "starts" prefix', 'text', 'Starts'),
    ('calendar_next_details', PAGE, 'Next event: details button text', 'text', 'Event details'),
    ('calendar_next_add', PAGE, 'Next event: add to calendar button text', 'text', 'Add to calendar'),

    # ---- list and filters
    ('calendar_list_eyebrow', PAGE, 'List: small label (optional)', 'text', ''),
    ('calendar_list_title', PAGE, 'List: heading', 'text', 'Upcoming and Past Events'),
    ('calendar_filter_when_label', PAGE, 'Filter: "when" group name', 'text', 'When'),
    ('calendar_filter_upcoming', PAGE, 'Filter: upcoming', 'text', 'Upcoming'),
    ('calendar_filter_past', PAGE, 'Filter: past', 'text', 'Past'),
    ('calendar_filter_all', PAGE, 'Filter: all', 'text', 'All'),
    ('calendar_filter_kind_label', PAGE, 'Filter: "type" group name', 'text', 'Type'),
    ('calendar_kind_calgames', PAGE, 'Filter: CalGames', 'text', 'CalGames'),
    ('calendar_kind_conference', PAGE, 'Filter: Conference', 'text', 'Conference'),
    ('calendar_kind_other', PAGE, 'Filter: everything else', 'text', 'Other'),
    ('calendar_filter_search_label', PAGE, 'Filter: search box label', 'text', 'Filter by name or place'),
    ('calendar_filter_empty', PAGE, 'Filter: message when nothing matches', 'text', 'Try another filter to see more events.'),
    ('calendar_row_details', PAGE, 'Event row: details link text', 'text', 'Details'),
    ('calendar_row_add', PAGE, 'Event row: add to calendar link text', 'text', 'Add to calendar'),
    ('calendar_row_past', PAGE, 'Event row: past label', 'text', 'Held'),

    # ---- year ribbon
    ('calendar_show_year', PAGE, 'Show the year-at-a-glance ribbon (it only appears when a dated event falls in the next twelve months)', 'toggle', 'on'),
    ('calendar_year_eyebrow', PAGE, 'Year ribbon: small label', 'text', 'At a glance'),
    ('calendar_year_title', PAGE, 'Year ribbon: heading', 'text', 'The Next Twelve Months'),
    ('calendar_year_today', PAGE, 'Year ribbon: label for the current month', 'text', 'This month'),
    ('calendar_year_tba_title', PAGE, 'Year ribbon: heading for events without a date', 'text', 'Dates still to come'),

    # ---- subscribe
    ('calendar_show_subscribe', PAGE, 'Show the subscribe band', 'toggle', 'on'),
    ('calendar_subscribe_title', PAGE, 'Subscribe: heading', 'text', 'Keep these dates in your own calendar'),
    ('calendar_subscribe_text', PAGE, 'Subscribe: text', 'textarea',
     'New dates go on this calendar the same day they are set.',
     'About the calendar feed only. Do not name a mailing list here: the sentence and the join button for the list '
     'are added by themselves while a list exists (see "Subscribe: sentence added while a mailing list exists").'),
    ('calendar_subscribe_button', PAGE, 'Subscribe: subscribe button text', 'text', 'Subscribe'),
    ('calendar_subscribe_copy', PAGE, 'Subscribe: copy button text', 'text', 'Copy feed link'),
    # The group button (and its text) is the first row of "Mailing lists (Google Groups)" in the Global group whose
    # "Show on" includes calendar (app/routes/lists.py). The old calendar_subscribe_group_label and
    # calendar_subscribe_group_url blocks held a second copy of the group link and are gone: with no list, the
    # Calendar shows no group button and no sentence about a group.
    ('calendar_subscribe_group_text', PAGE, 'Subscribe: sentence added while a mailing list exists', 'text',
     'We also email them to our mailing list.',
     'Follows the subscribe text and the empty state text, only while a list in Mailing lists (Google Groups), in '
     'the Global group, has a join link or a group address and "Show on" includes calendar. The join button beside '
     'Subscribe comes from that list too: set its link and button text there, not here. Leave blank to add no '
     'sentence.'),
    ('calendar_feed_name', PAGE, 'Calendar feed: name shown in calendar apps', 'text', 'WRRF Events'),

    # ---- nothing scheduled at all
    ('calendar_empty_title', PAGE, 'Empty state: heading', 'text', 'Be the first to see the next date',
     'Shown while no event is upcoming. Say what a visitor can do (subscribe), not what is missing.'),
    ('calendar_empty_text', PAGE, 'Empty state: text', 'textarea',
     'New dates go on this calendar the same day they are set. Subscribe to see them in your own calendar.',
     'About the calendar feed only. The sentence and the join button for a mailing list are added by themselves '
     'while a list exists.'),
]

# Earlier defaults that staff may have saved unchanged: the migration brings such rows up to the current default.
SUPERSEDED = {
    'calendar_list_eyebrow': ['All dates'],   # repeated the label "Dates" and the heading under it
    # One wording for a finished countdown on Home, Calendar, CalGames, and Conference.
    'calendar_next_done': ['This event has ended.'],
    'calendar_hero_summary': ['Every WRRF date in one place: CalGames, the WRRF Conference and the dates around them.'],
    # Final review pass (November 29, 2026): the two messages lead with what a visitor can do
    'calendar_filter_empty': ['No events match. Try another filter.'],
    'calendar_empty_title': ['No events are scheduled yet'],
    # The two texts below named the previous site's Google Group. The new groups do not exist yet (owner, November
    # 2026), so the text is about the calendar feed alone and the list sentence is added only while a list exists.
    'calendar_subscribe_text': ['New dates go on this calendar and to the WRRF Community Google Group the same day. '
                                'Subscribe once and they appear in your own calendar.',
                                'New dates go on this calendar and to the WRRF Community Google Group the same day.'],
    'calendar_empty_text': ['New dates go on this calendar and to the community group the same day. Subscribe or join '
                            'to hear when they are set.'],
}
