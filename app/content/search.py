"""Search results page (/search). The overlay in the header is Global (layout.py); this module owns the full page:
its heading, filter chips, empty, too-short and error states, and the suggestions shown when nothing is found.

Keys start with `search_`, which site search deliberately skips, so these words never appear as results.
Four keys (placeholder, intro, no results, too short) also exist in core.py; this module's definition wins.
"""

PAGE = 'Search and errors'

BLOCKS = [
    ('search_crumb_home', PAGE, 'Breadcrumb: first item', 'text', 'Home'),
    ('search_crumb', PAGE, 'Breadcrumb: this page', 'text', 'Search'),
    ('search_eyebrow', PAGE, 'Search page: small label', 'text', 'Find it fast'),
    ('search_title', PAGE, 'Search page: heading', 'text', 'Search'),
    ('search_placeholder', PAGE, 'Search box placeholder', 'text', 'Search WRRF'),
    ('search_label', PAGE, 'Search box label (read by screen readers)', 'text', 'Search the site'),
    ('search_submit', PAGE, 'Search button text', 'text', 'Search'),
    ('search_intro', PAGE, 'Search page intro (no query yet)', 'text',
     'Search events, pages, people, and documents.'),
    ('search_count_one', PAGE, 'Result count: one result', 'text', 'result for'),
    ('search_count_many', PAGE, 'Result count: several results', 'text', 'results for'),
    ('search_filter_label', PAGE, 'Type chips: group name (read by screen readers)', 'text', 'Show results of type'),
    ('search_filter_all', PAGE, 'Type chip: all', 'text', 'All'),
    ('search_type_page', PAGE, 'Type chip: pages', 'text', 'Pages'),
    ('search_type_event', PAGE, 'Type chip: events', 'text', 'Events'),
    ('search_type_person', PAGE, 'Type chip: people', 'text', 'People'),
    ('search_type_document', PAGE, 'Type chip: documents', 'text', 'Documents'),
    ('search_label_page', PAGE, 'Result label: page', 'text', 'Page'),
    ('search_label_event', PAGE, 'Result label: event', 'text', 'Event'),
    ('search_label_person', PAGE, 'Result label: person', 'text', 'Person'),
    ('search_label_document', PAGE, 'Result label: document', 'text', 'Document'),
    ('search_staff_only', PAGE, 'Label on staff-only results', 'text', 'Staff only'),
    ('search_loading', PAGE, 'Loading message', 'text', 'Looking through the site'),

    # ---- states
    ('search_too_short', PAGE, 'Message for a one-letter search', 'text', 'Type at least two letters.'),
    ('search_empty_title', PAGE, 'No results: heading (the search words follow)', 'text', 'Nothing found for'),
    ('search_no_results', PAGE, 'No results: text', 'text',
     'Try fewer words or a different spelling, or start from one of these.'),
    # shown for the few seconds after a staff save or a restart while the index is rebuilt (app/search.py)
    ('search_updating_title', PAGE, 'Search updating: heading', 'text', 'Search is updating'),
    ('search_updating_text', PAGE, 'Search updating: text', 'text',
     'Give it a few seconds, then try the same words again.'),
    ('search_updating_more', PAGE, 'Search updating: line above the first results', 'text',
     'Search is updating, so there may be more results.'),
    ('search_updating_retry', PAGE, 'Search updating: button and link', 'text', 'Try again'),
    ('search_error_title', PAGE, 'Search failed: heading', 'text', 'Search needs a moment'),
    ('search_error_text', PAGE, 'Search failed: text', 'text',
     'Your words are fine. Try again in a minute, or use one of these pages.'),
    ('search_suggestions_title', PAGE, 'Suggestions: heading', 'text', 'Try searching for'),
    {'key': 'search_suggestions', 'page': PAGE, 'label': 'Suggested searches', 'type': 'list',
     'hint': 'Words that always return results. They show when a search finds nothing or has not started. Skip '
             'venue names and dates: they go stale when the event ends.',
     'schema': [{'name': 'label', 'label': 'Search words', 'type': 'text'}],
     # Chip names are Title Case (search itself ignores case). Evergreen words only: a venue name dates the list
     # the day its event ends ("Woodside" stayed here after CalGames 2026), so the workshop series took its place.
     'value': [{'label': w} for w in ('CalGames', 'Conference', 'Workshops', 'Volunteer', 'Registration', 'Rules')]},
    ('search_links_title', PAGE, 'Quick links: heading', 'text', 'Or go straight to'),
    {'key': 'search_links', 'page': PAGE, 'label': 'Quick links', 'type': 'list',
     'hint': 'Cards shown under the suggestions. Icon names: trophy, presentation, hand-heart, lightning-calendar, book, mail.',
     'schema': [{'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'text'},
                {'name': 'url', 'label': 'Link', 'type': 'url'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'}],
     'value': [
         {'title': 'CalGames', 'text': 'Dates, rules, and registration', 'url': '/calgames', 'icon': 'trophy'},
         {'title': 'WRRF Conference', 'text': 'Sessions and presenters', 'url': '/conference', 'icon': 'presentation'},
         {'title': 'Volunteer', 'text': 'Roles and sign-up', 'url': '/volunteer', 'icon': 'hand-heart'},
         {'title': 'Calendar', 'text': 'Every date in one place', 'url': '/calendar', 'icon': 'lightning-calendar'},
         {'title': 'Resources', 'text': 'Guides and documents', 'url': '/resources', 'icon': 'book'},
         {'title': 'Contact', 'text': 'Write to the right person', 'url': '/contact', 'icon': 'mail'},
     ]},

    # ---- error pages (errors/error.html). The headings and texts of each error are in core.py (error_<code>_title
    # and _text) and the helpful links in cms.py; this is the small label above the heading, before the number.
    ('error_eyebrow', PAGE, 'Error pages: small label above the heading (the error number follows)', 'text', 'Error'),
]

# Old defaults that move to the current one on sites where staff never changed them (an edited list is left alone).
SUPERSEDED = {
    # The heading said what is broken; it now says what to expect (the text under it already says to try again).
    'search_error_title': ['Search is not working right now'],
    # The chips mixed capitalization; chip names are Title Case.
    'search_suggestions': [[{'label': w} for w in ('CalGames', 'Conference', 'volunteer', 'registration', 'Woodside',
                                                   'rules')],
                           # the list that still offered the venue of CalGames 2026 after the event ended
                           [{'label': w} for w in ('CalGames', 'Conference', 'Volunteer', 'Registration', 'Woodside',
                                                   'Rules')]],
}
