"""Mailing lists run on Google Groups (Global group in Staff > Website content).

One list block, `maillists`, holds every list: one row per Google Group. The join component
(app/templates/partials/join-lists.html) renders a card or button for each row that has a name and either a join
page link or a group address, on the pages named in its "Show on" field (home, volunteer, footer, calendar,
calgames). A row with neither stays hidden, so a group that does not exist yet never shows.

This list is the ONE place a group link lives. Home (the join band), every footer (the join button), Volunteer (the
card), Calendar (the button beside Subscribe), and CalGames (the line in Team Registration) all read it through
maillists(where) in app/routes/lists.py, and each of them prints no join button at all while no row is usable (Home
then closes on its contact band, which links to the contact form only). Every one of those buttons carries the same
words, the block `layout_footer_join` defined below ("Join the mailing list", owner, November 2026): a row has no
button text of its own, and its name shows only where a list is named as a list (a card title, the staff pages). The shipped
row is an example with NO join link and NO group address (owner, November 2026: the new Google Groups do not exist
yet, so the buttons stay hidden until staff add a real group). The link of the previous site's group is retired:
SUPERSEDED below and app/migrations/190_retire_old_group_link.py take it out of older databases.

Two modes:

* Join links (default, no secrets): the button opens the group's own page on Google Groups (or, when only the
  address is known, a `group+subscribe@domain` email). Google handles confirmation and unsubscribing.
* Automated (toggle `maillists_api_enabled`, off): a form on /lists/join emails a signed, expiring confirmation
  link; when the person clicks it, the site adds them to the group through the Google Admin SDK Directory API
  (app/groups.py). It also needs SMTP and the GOOGLE_GROUPS_* settings; Staff > Mailing Lists shows what is
  missing. While anything is missing the buttons stay in join-link mode.

Keys start with `maillists_` so site search does not index them as the text of a page (the join label keeps its
first key, `layout_footer_join`, so a wording staff already saved for the footer button carries over).
"""

PAGE = 'Global'

LIST_SCHEMA = [
    {'name': 'label', 'label': 'List name (shown as the card title)', 'type': 'text'},
    {'name': 'description', 'label': 'What the list sends (one short sentence)', 'type': 'textarea'},
    {'name': 'group_address', 'label': 'Group email address (blank until the group exists)', 'type': 'text'},
    {'name': 'join_url', 'label': 'Join page link (the group page on Google Groups)', 'type': 'url'},
    {'name': 'audience', 'label': 'Who it is for (a few words)', 'type': 'text'},
    # the words are read without regard to capitals; CalGames is written as the name it is (copy standards)
    {'name': 'show_on', 'label': 'Show on: home, volunteer, footer, calendar, CalGames (blank shows it on the '
                                  'sign-up page only)', 'type': 'text'},
    # no button text per row: every join button reads the one label, layout_footer_join (below)
]

BLOCKS = [
    {'key': 'maillists', 'page': PAGE, 'label': 'Mailing lists (Google Groups)', 'type': 'list',
     'hint': 'One row per Google Group. No join button shows anywhere on the site until a row has a name and a join '
             'page link or a group address. Add the real group here and its buttons appear on Home, the footer, '
             'Volunteer, Calendar, and CalGames; clear both fields and they hide again. The row that ships is an '
             'example with no link. "Show on" takes the words home, volunteer, footer, calendar, and CalGames, '
             'separated by commas. Every button uses the join button text set below. Staff > Mailing Lists shows '
             'what visitors see.',
     'schema': LIST_SCHEMA,
     # An example row only: with no join link and no group address it renders nothing anywhere.
     'value': [{'label': 'WRRF Community Group',
                'description': 'Event dates and registration news from WRRF.',
                'group_address': '',
                'join_url': '',
                'audience': 'Open to everyone',
                'show_on': 'home, volunteer, footer, calendar, CalGames'}]},
    # The ONE label of every join button (owner, November 2026: "Join the mailing list"). The key is the footer
    # button's first name; the block sits here so staff find it under the list it belongs to.
    ('layout_footer_join', PAGE, 'Mailing lists: join button text (every join button on the site)', 'text',
     'Join the mailing list',
     'The one label for every mailing list button: the footer, Home, Volunteer, Calendar, and CalGames all show '
     'these words, so change them here once. A button shows only while a list in Mailing lists (Google Groups) has '
     'a join link or a group address and its "Show on" names that place. Set the link there, not here. A blank '
     'text hides the footer button. The other buttons keep the standard words.'),
    ('maillists_external_note', PAGE, 'Mailing lists: words read by screen readers when the button opens Google Groups',
     'text', 'opens Google Groups',
     'Added after the button text for screen readers, in parentheses, when the link leaves this website.'),
    ('maillists_audience_label', PAGE, 'Mailing lists: label before "who it is for" (read by screen readers)',
     'text', 'Who it is for:'),
    ('maillists_note_google', PAGE, 'Mailing lists: note under the buttons (join-link mode)', 'textarea',
     'Google Groups runs our lists, so Google handles joining and leaving. Every list email has a link to leave.',
     'Keep it true: in this mode the button opens Google Groups, and Google handles confirmation and unsubscribing.'),
    ('maillists_note_api', PAGE, 'Mailing lists: note under the buttons (automated mode)', 'textarea',
     'We email you a link to confirm. Nothing changes until you click it, and every list email has a link to leave.'),
    ('maillists_api_enabled', PAGE, 'Mailing lists: sign up on this site through the Google Groups API (automated mode)',
     'toggle', 'off',
     'Off: the buttons open each group\'s own join page. On: people enter their email on this site, confirm from '
     'their inbox, and the site adds them to the group. It works only when the server has SMTP and the Google '
     'service account settings, and each list row has a group address. Staff > Mailing Lists shows what is missing.'),

    # ---- the sign-up page (/lists/join) and the confirmation page, automated mode only
    ('meta_lists_join_title', PAGE, 'Mailing list sign-up page: browser tab title', 'text', 'Join a Mailing List'),
    ('meta_lists_join_description', PAGE, 'Mailing list sign-up page: search engine description', 'textarea',
     'Get WRRF event dates and registration news by email. Pick a list and confirm from your inbox.'),
    ('meta_lists_confirm_title', PAGE, 'Mailing list confirmation page: browser tab title', 'text',
     'Confirm Your Sign-Up'),
    ('meta_lists_confirm_description', PAGE, 'Mailing list confirmation page: search engine description', 'textarea',
     'Confirm that you want to join a WRRF mailing list.'),
    ('maillists_page_eyebrow', PAGE, 'Sign-up page: small label', 'text', 'Stay in touch'),
    ('maillists_page_title', PAGE, 'Sign-up page: heading', 'text', 'Join a Mailing List'),
    ('maillists_page_summary', PAGE, 'Sign-up page: one-line summary', 'textarea',
     'Pick a list, enter your email, and confirm from your inbox.',
     'Shown while the sign-up form is on the page (the automated mode is fully set up).'),
    ('maillists_page_summary_links', PAGE, 'Sign-up page: one-line summary while the buttons open Google Groups',
     'textarea', 'Pick a list and join it on Google Groups.',
     'Shown instead of the summary above while the page has no form, only the join buttons.'),
    ('maillists_form_title', PAGE, 'Sign-up form: heading', 'text', 'Sign up by email'),
    ('maillists_form_list_label', PAGE, 'Sign-up form: list choice label', 'text', 'List'),
    ('maillists_form_email_label', PAGE, 'Sign-up form: email label', 'text', 'Email'),
    ('maillists_form_submit', PAGE, 'Sign-up form: button text', 'text', 'Send confirmation link'),
    ('maillists_form_error_title', PAGE, 'Sign-up form: heading above errors', 'text', 'Please check the form'),
    ('maillists_form_error_email', PAGE, 'Sign-up form: error for a missing or invalid email', 'text',
     'Enter a valid email address.'),
    ('maillists_form_error_list', PAGE, 'Sign-up form: error when no list is chosen', 'text', 'Choose a list.'),
    ('maillists_sent_title', PAGE, 'After sending: heading', 'text', 'Check your inbox'),
    ('maillists_sent_text', PAGE, 'After sending: text (the same for every address)', 'textarea',
     'If that address can join, a confirmation link is on its way. The link works for three days, and nothing '
     'changes until you click it.',
     'Shown after every request, whatever happened, so the page never reveals whether an address is on a list. '
     'The three days match how long the link works.'),
    ('maillists_confirm_title', PAGE, 'Confirmation page: heading', 'text', 'Confirm Your Sign-Up'),
    ('maillists_confirm_text', PAGE, 'Confirmation page: text above the button', 'textarea',
     'One more step. Press the button to join this list:'),
    ('maillists_confirm_button', PAGE, 'Confirmation page: button text', 'text', 'Confirm and join'),
    ('maillists_done_title', PAGE, 'After confirming: heading', 'text', 'You Are on the List'),
    ('maillists_done_text', PAGE, 'After confirming: text', 'textarea',
     'Welcome. List emails come from Google Groups, and each one has a link to leave.'),
    ('maillists_done_button', PAGE, 'After confirming: button text', 'text', 'See the calendar',
     'The next step offered once someone has joined. Leave blank to show no button.'),
    ('maillists_done_button_url', PAGE, 'After confirming: button link', 'url', '/calendar'),
    ('maillists_expired_title', PAGE, 'Expired or broken link: heading', 'text', 'This Link Has Expired'),
    ('maillists_expired_text', PAGE, 'Expired or broken link: text', 'textarea',
     'Confirmation links work for three days. Ask for a new one on the sign-up page.'),
    ('maillists_failed_title', PAGE, 'Sign-up failed: heading', 'text', 'We Could Not Finish Your Sign-Up'),
    ('maillists_failed_text', PAGE, 'Sign-up failed: text', 'textarea',
     'Something went wrong on our side, and you were not added. Please try again later, or use the contact form.'),
    ('maillists_none_text', PAGE, 'Sign-up page: text when no list is set up', 'text',
     'No list is open for sign-up right now.'),
    ('maillists_none_link', PAGE, 'Sign-up page: contact button when no list is set up', 'text', 'Contact WRRF'),
    ('maillists_back_label', PAGE, 'Sign-up pages: link back to the sign-up page', 'text', 'Back to sign-up'),

    # ---- the confirmation email (plain text)
    ('maillists_mail_subject', PAGE, 'Confirmation email: subject', 'text', 'Confirm your WRRF mailing list sign-up'),
    ('maillists_mail_intro', PAGE, 'Confirmation email: first line (the list name follows)', 'textarea',
     'Please confirm that you want to join this WRRF mailing list:'),
    ('maillists_mail_action', PAGE, 'Confirmation email: line above the link', 'textarea',
     'Open this link and press the button to confirm. The link works for three days.'),
    ('maillists_mail_ignore', PAGE, 'Confirmation email: note for the wrong recipient', 'textarea',
     'If you did not ask for this, ignore this email. Nothing changes unless you confirm, and we will not write again '
     'about it.'),
    ('maillists_mail_signoff', PAGE, 'Confirmation email: sign-off', 'text', 'The WRRF volunteers'),
]

# Old defaults that move to the current one where staff never reworded them (an edited text is left alone).
# Copy standards: one through nine are spelled out in running text, so the 3 days became three days.
SUPERSEDED = {
    # The default row used to carry the join link of the previous site's Google Group. The new groups do not exist
    # yet, so the row ships with no link; a row saved with the old default follows (a reworded row keeps its words,
    # and app/migrations/190_retire_old_group_link.py takes the old link out of it).
    'maillists': [[{'label': 'WRRF Community Group',
                    'description': 'Event dates and registration news from WRRF.',
                    'group_address': '',
                    'join_url': 'https://groups.google.com/g/wrrf-community',
                    'audience': 'Open to everyone',
                    'show_on': 'home, volunteer, footer',
                    'button': 'Join the community group'}],
                  # the example row with a button text of its own, before every join button took the one label
                  [{'label': 'WRRF Community Group',
                    'description': 'Event dates and registration news from WRRF.',
                    'group_address': '',
                    'join_url': '',
                    'audience': 'Open to everyone',
                    'show_on': 'home, volunteer, footer, calendar, CalGames',
                    'button': 'Join the community group'}]],
    'maillists_sent_text': ['If that address can join, a confirmation link is on its way. The link works for 3 days, '
                            'and nothing changes until you click it.'],
    'maillists_expired_text': ['Confirmation links work for 3 days. Ask for a new one on the sign-up page.'],
    'maillists_mail_action': ['Open this link and press the button to confirm. The link works for 3 days.'],
}
