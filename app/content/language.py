"""Language help: the EASY layer for visitors who need help in a language other than English.

English stays the site's language. This module holds the words for a short note, a quiet "need this page in another
language?" link, and an optional list of the languages WRRF can currently help with. Requests use the existing
contact form with the topic "Language help" (app/content/contact.py, key `language`); the link adds the page the
visitor was reading (/contact?topic=language&page=/calgames), validated in app/language_help.py. No site copy is
machine translated, and nothing is stored in a cookie.

The list of languages is EMPTY by default and the whole block stays hidden while it is empty: WRRF must not claim a
language it has not committed to. Add a row only when a named volunteer or partner can really answer in it.
"""

PAGE = 'Contact'

LANGUAGE_SCHEMA = [
    {'name': 'language', 'label': 'Language (English name, for example Spanish)', 'type': 'text'},
    {'name': 'native', 'label': 'Language in its own words (for example Español)', 'type': 'text'},
    {'name': 'code', 'label': 'Language code (for example es; sets the language of the name for screen readers)', 'type': 'text'},
    {'name': 'note', 'label': 'What WRRF can do in this language (for example Email replies)', 'type': 'text'},
]

BLOCKS = [
    ('language_help_show', PAGE, 'Language help: show the note and the "need this page in another language?" links', 'toggle', 'on',
     'Turn off to hide every language help note and link on the site. The Language help topic stays in the contact form.'),

    # ---- the note (Contact page band)
    ('language_note_title', PAGE, 'Language help: heading', 'text', 'Need help in another language?'),
    ('language_note_text', PAGE, 'Language help: note', 'textarea', 'Tell us which language and what you need.'),
    ('language_note_button', PAGE, 'Language help: button text', 'text', 'Ask for language help'),
    ('language_browser_hint', PAGE, 'Language help: browser translation tip (one line)', 'text',
     "You can also use your browser's built-in translation."),

    # ---- the quiet link at the bottom of Contact, Volunteer, CalGames, and Conference pages
    ('language_page_prompt', PAGE, 'Language help: page link, question', 'text', 'Need this page in another language?'),
    ('language_page_link', PAGE, 'Language help: page link, link text', 'text', 'Ask for help'),
    ('language_request_subject', PAGE, 'Language help: subject filled in from the page link', 'text', 'Language help: {page}',
     'The visitor can change it. {page} becomes the address of the page they were reading, for example /volunteer. '
     'Leave {page} out if you do not want the page named.'),

    # ---- languages WRRF can help with (hidden while empty)
    ('language_list_title', PAGE, 'Language help: list heading', 'text', 'Languages we can help with'),
    {'key': 'language_list', 'page': PAGE, 'label': 'Language help: languages WRRF can help with', 'type': 'list',
     'hint': 'Leave this list EMPTY until WRRF has committed to a language: the list and its heading stay hidden while it is '
             'empty, and no language is ever claimed. One row per language. Replies come from volunteers, so name only '
             'what they can really do.',
     'schema': LANGUAGE_SCHEMA,
     'value': []},

    # ---- optional footer link (off by default)
    ('language_footer_link', PAGE, 'Footer: show a Language Help link', 'toggle', 'off',
     'Adds one link to the footer row that opens the contact form with the Language help topic and the current page.'),
    ('language_footer_label', PAGE, 'Footer: Language Help link text', 'text', 'Language Help'),
]
