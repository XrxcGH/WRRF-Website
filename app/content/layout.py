"""Editable strings and link lists for the site frame: skip link, staff bar, header, primary navigation,
search overlay, sub-brand bars, footer and the robotics trademark notice.

Staff edit these under Website content, group "Global". Every key starts with `layout_`.
The header and the phone menu are generated from the primary navigation list, so the order is set in one place.
The footer is compact: it repeats nothing from that list (see the footer blocks below).
Templates: app/templates/layout.html and app/templates/partials/{header,nav,search-overlay,subbrand,footer}.html.
"""

PAGE = 'Global'

_LINK = [
    {'name': 'label', 'label': 'Link text', 'type': 'text'},
    {'name': 'url', 'label': 'Link', 'type': 'url'},
]

_NAV = [
    {'name': 'label', 'label': 'Menu text', 'type': 'text'},
    {'name': 'url', 'label': 'Link', 'type': 'url'},
    {'name': 'sub', 'label': 'Show inside the menu of the top-level item above', 'type': 'toggle'},
    {'name': 'section', 'label': 'Section it highlights for (top-level items only)', 'type': 'text'},
    {'name': 'note', 'label': 'Small note under the link (optional)', 'type': 'text'},
    {'name': 'divider', 'label': 'Start a new group in the menu (thin line above this link)', 'type': 'toggle'},
]


def _top(label, url, section=''):
    return {'label': label, 'url': url, 'sub': 'off', 'section': section, 'note': '', 'divider': 'off'}


def _sub(label, url, note='', divider=False):
    return {'label': label, 'url': url, 'sub': 'on', 'section': '', 'note': note,
            'divider': 'on' if divider else 'off'}


BLOCKS = [
    # ------------------------------------------------------------------ accessibility and staff bar
    ('layout_skip_link', PAGE, 'Skip link text', 'text', 'Skip to main content',
     'The first thing a keyboard or screen reader user meets on every page.'),
    ('layout_staffbar_label', PAGE, 'Staff bar: signed-in text', 'text', 'Signed in as'),
    ('layout_staffbar_dashboard', PAGE, 'Staff bar: dashboard link', 'text', 'Staff Dashboard'),
    ('layout_staffbar_account', PAGE, 'Staff bar: account link', 'text', 'My Account'),
    ('layout_staffbar_logout', PAGE, 'Staff bar: sign-out button', 'text', 'Sign out'),
    ('layout_staffbar_edit', PAGE, 'Staff bar: edit link on public pages', 'text', 'Edit This Page',
     'Shown to signed-in staff on every public page. It opens the Website Content group that holds the page.'),
    ('layout_staffbar_people', PAGE, 'Staff bar: people link on the Board and Interns pages', 'text', 'Edit People'),

    # ------------------------------------------------------------------ header
    ('layout_logo_alt', PAGE, 'Header logo: text alternative', 'text', 'Western Region Robotics Forum',
     'Read aloud in place of the logo.'),
    ('layout_home_label', PAGE, 'Header logo: link name', 'text', 'Western Region Robotics Forum home',
     'Spoken name of the logo link. Keep the words on the logo in it so voice users can say them.'),
    ('layout_nav_label', PAGE, 'Primary navigation: name for screen readers', 'text', 'Primary'),
    ('layout_menu_open', PAGE, 'Menu button text (closed)', 'text', 'Open menu'),
    ('layout_menu_close', PAGE, 'Menu button text (open)', 'text', 'Close menu'),
    ('layout_search_button', PAGE, 'Header search button', 'text', 'Search'),
    ('layout_staff_login', PAGE, 'Staff sign-in button on the "not allowed" page', 'text', 'Staff Sign-In',
     'Names the sign-in page, like the footer link.'),
    ('layout_staff_area', PAGE, 'Staff area button on the "not allowed" page', 'text', 'Staff area'),
    ('layout_current_section', PAGE, 'Hidden text added to the current menu', 'text', 'current section'),

    {'key': 'layout_nav', 'page': PAGE, 'label': 'Primary navigation', 'type': 'list', 'schema': _NAV,
     'hint': 'Rows run left to right in the header and top to bottom in the phone menu, so this one list keeps '
             'both in step. The footer does not repeat the menu. Switch "Show inside the menu" on to place '
             'a link in the drop-down of the nearest top-level item above it. Keep to nine short top-level items so '
             'the menu fits on a laptop. Sections: "home", "about", "calgames", "conference", "resources", "volunteer", '
             '"calendar", "store", "contact".',
     'value': [
         _top('Home', '/', 'home'),
         _top('About', '/about', 'about'),
         _sub('Mission', '/about'),
         _sub('Board of Directors', '/board'),
         _sub('Interns', '/interns'),
         _sub('Safety and Reporting', '/safety'),
         _top('CalGames', '/calgames', 'calgames'),
         _sub('Overview', '/calgames'),
         _sub('CalGames 2026', '/calgames/2026'),
         _sub('CalGames 2025', '/calgames/2025'),
         _sub('Archive', '/calgames/archive'),
         _sub('Rules and Schedule', '/calgames#rules', divider=True),
         _sub('Team Registration', '/calgames#registration'),
         _top('Conference', '/conference', 'conference'),
         _sub('Workshop Series 2026', '/conference'),
         _sub('Call for Presenters', '/conference#present'),
         _sub('2025 Sessions', '/conference/2025', divider=True),
         _sub('Past Conferences', '/conference/archive'),
         _top('Resources', '/resources', 'resources'),
         _sub('Team Resources', '/resources'),
         _sub('Document Library', '/documents'),
         _top('Volunteer', '/volunteer', 'volunteer'),
         _top('Calendar', '/calendar', 'calendar'),
         _top('Merch', '/merch', 'store'),
         _top('Contact', '/contact', 'contact'),
         _sub('Contact Form', '/contact'),
         _sub('Sponsor WRRF', '/contact/sponsor'),
         _sub('Media and Press', '/contact#press'),
     ]},

    # ------------------------------------------------------------------ search overlay
    ('layout_search_title', PAGE, 'Search overlay: heading', 'text', 'Search WRRF'),
    ('layout_search_label', PAGE, 'Search overlay: field name', 'text', 'Search the WRRF website'),
    ('layout_search_placeholder', PAGE, 'Search overlay: example text in the field', 'text',
     'Try CalGames, volunteer, or rules',
     'Name only words that find something today. "Bylaws" belongs here once the Records page is published.'),
    ('layout_search_placeholder_short', PAGE, 'Search overlay: short example text for narrow phones', 'text',
     'Try CalGames or rules',
     'Shown in place of the example above on screens too narrow to hold it. Keep it to about 20 characters.'),
    ('layout_search_submit', PAGE, 'Search overlay: button', 'text', 'Search'),
    ('layout_search_close', PAGE, 'Search overlay: close button', 'text', 'Close search'),
    ('layout_search_hint', PAGE, 'Search overlay: opening hint', 'text',
     'Type two or more letters. Pages, events, people, and documents appear as you type.'),
    ('layout_search_loading', PAGE, 'Search overlay: while looking', 'text', 'Searching'),
    ('layout_search_empty', PAGE, 'Search overlay: nothing found', 'text',
     'Nothing matches yet. Try a shorter word, or press Enter to search every page.'),
    ('layout_search_count', PAGE, 'Search overlay: spoken when suggestions appear', 'text',
     'Suggestions found: {count}. Use the up and down arrow keys to choose one.', 'Keep {count}: it becomes the number.'),
    ('layout_search_updating', PAGE, 'Search overlay: while search is updating after a change', 'text',
     'Search is updating. More may appear in a few seconds.'),
    ('layout_search_error', PAGE, 'Search overlay: when suggestions cannot load', 'text',
     'Press Enter to search every page. Suggestions did not load this time.'),
    ('layout_search_all', PAGE, 'Search overlay: link to the full results', 'text', 'See all results for'),
    ('layout_search_keys_move', PAGE, 'Search overlay: key hint, move', 'text', 'to move'),
    ('layout_search_keys_open', PAGE, 'Search overlay: key hint, open', 'text', 'to open'),
    ('layout_search_keys_close', PAGE, 'Search overlay: key hint, close', 'text', 'to close'),
    ('layout_search_group_page', PAGE, 'Search overlay: group name for pages', 'text', 'Pages'),
    ('layout_search_group_event', PAGE, 'Search overlay: group name for events', 'text', 'Events'),
    ('layout_search_group_person', PAGE, 'Search overlay: group name for people', 'text', 'People'),
    ('layout_search_group_document', PAGE, 'Search overlay: group name for documents', 'text', 'Documents'),
    ('layout_search_group_other', PAGE, 'Search overlay: group name for anything else', 'text', 'More'),

    # ------------------------------------------------------------------ sub-brand bars
    ('layout_subbrand_calgames_alt', PAGE, 'CalGames bar: text alternative for the plate', 'text', 'CalGames'),
    ('layout_subbrand_calgames_label', PAGE, 'CalGames bar: navigation name for screen readers', 'text',
     'CalGames section'),
    {'key': 'layout_nav_calgames', 'page': PAGE, 'label': 'CalGames bar: section links', 'type': 'list',
     'schema': _LINK,
     'hint': 'Shown beside the CalGames plate on every CalGames page. Six short links at most. A link such as '
             '/calgames#registration jumps to that part of the page.',
     'value': [
         {'label': 'Overview', 'url': '/calgames'},
         {'label': 'Register', 'url': '/calgames#registration'},
         {'label': 'Rules and Schedule', 'url': '/calgames#rules'},
         {'label': 'Volunteer', 'url': '/calgames#volunteering'},
         {'label': 'Recaps', 'url': '/calgames/2026'},
         {'label': 'Archive', 'url': '/calgames/archive'},
     ]},
    ('layout_subbrand_conference_alt', PAGE, 'Conference bar: text alternative for the plate', 'text',
     'WRRF Conference'),
    ('layout_subbrand_conference_label', PAGE, 'Conference bar: navigation name for screen readers', 'text',
     'WRRF Conference section'),
    {'key': 'layout_nav_conference', 'page': PAGE, 'label': 'Conference bar: section links', 'type': 'list',
     'schema': _LINK + [{'name': 'hide_after', 'label': 'Hide after the last workshop day', 'type': 'toggle'}],
     'hint': 'Shown beside the Conference plate on every Conference page. Six short links at most. A row with '
             '"Hide after the last workshop day" on disappears once the last day of the Workshop Series has passed '
             '(California time), when the sign-up cards it points to are gone too.',
     'value': [
         {'label': 'Overview', 'url': '/conference', 'hide_after': 'off'},
         {'label': 'Workshop Days', 'url': '/conference#days', 'hide_after': 'off'},
         {'label': 'Attend', 'url': '/conference#attend', 'hide_after': 'on'},
         {'label': 'Present', 'url': '/conference#present', 'hide_after': 'on'},
         {'label': 'Volunteer', 'url': '/conference#volunteer', 'hide_after': 'on'},
         {'label': 'Past Conferences', 'url': '/conference/archive', 'hide_after': 'off'},
     ]},

    # ------------------------------------------------------------------ footer
    # The footer is one slim band (owner direction): the small logo and tagline, a short row of only the links
    # the menu does not carry, the social icons with the join button, and one legal line. It has no navigation
    # columns: every page is already in the header menu. The tagline, contact email and Tax ID are Global blocks.
    ('layout_footer_nav_label', PAGE, 'Footer: name of the link row for screen readers', 'text', 'Footer'),
    ('layout_footer_email_show', PAGE, 'Footer: show the contact email', 'toggle', 'on',
     'On shows the Primary contact email with a copy button. Off shows a link to the contact form instead, for '
     'example until the address is live.'),
    ('layout_footer_contact', PAGE, 'Footer: contact form link text', 'text', 'Contact Us',
     'Used when "Footer: show the contact email" is off.'),
    ('layout_footer_privacy', PAGE, 'Footer: privacy policy link text', 'text', 'Privacy Policy',
     'The link itself always goes to the privacy policy and cannot be removed.'),
    ('layout_footer_accessibility', PAGE, 'Footer: accessibility link text', 'text', 'Accessibility',
     'Links to the accessibility page. The link appears once that page exists.'),
    ('layout_footer_staff', PAGE, 'Footer: staff sign-in link text', 'text', 'Staff Sign-In'),
    ('layout_footer_social_heading', PAGE, 'Footer: name of the social and community links for screen readers',
     'text', 'Follow and join WRRF'),
    {'key': 'layout_footer_community', 'page': PAGE, 'label': 'Footer: community links', 'type': 'list',
     'schema': [
         {'name': 'label', 'label': 'Link text', 'type': 'text'},
         {'name': 'url', 'label': 'Link', 'type': 'url'},
         {'name': 'icon', 'label': 'Icon: group or forum', 'type': 'text'},
     ],
     'hint': 'Each row is an icon beside the social media accounts, which are set in the Social media group; its '
             'link text is read aloud in place of the icon. The join button is not set here: it comes from '
             'Mailing lists (Google Groups) in this group, and a row here that repeats its link is left out.',
     # The community group is not a row here: its one stored link is the first row of `maillists`
     # (app/content/lists.py), which the footer button, Home, and Volunteer all read.
     'value': [
         {'label': 'CalGames on Chief Delphi', 'url': 'https://www.chiefdelphi.com/tag/calgames', 'icon': 'forum'},
     ]},
    # The footer join button opens the first list in Mailing lists (Google Groups) whose "Show on" includes footer.
    # Its words are the one join label of the whole site, the block layout_footer_join, which is defined beside that
    # list in app/content/lists.py (staff: Global group, Mailing lists).
    ('layout_footer_nonprofit', PAGE, 'Footer: nonprofit line (the Tax ID follows it)', 'text',
     '501(c)(3) nonprofit. Tax ID'),
    ('layout_footer_trademark', PAGE, 'Footer: robotics program trademark notice', 'html',
     '<em>FIRST</em>&reg; and <em>FIRST</em>&reg; Robotics Competition are trademarks of For Inspiration and '
     'Recognition of Science and Technology (<em>FIRST</em>&reg;).',
     'Required wording from the Brand and Document Standards, section 9.8. Do not reword it.'),
    ('layout_footer_endorsement', PAGE, 'Footer: endorsement note', 'html',
     'WRRF programs are not sponsored or endorsed by <em>FIRST</em>.'),
    ('layout_footer_copyright', PAGE, 'Footer: copyright line (the year is added in front)', 'text',
     'Western Region Robotics Forum, Inc. All rights reserved.'),
    ('layout_back_to_top', PAGE, 'Back to top button name', 'text', 'Back to top'),

    # ------------------------------------------------------------------ shared pieces used on many pages
    ('layout_breadcrumb_label', PAGE, 'Breadcrumb: name for screen readers', 'text', 'Breadcrumb'),
    ('layout_pagination_label', PAGE, 'Page numbers: name for screen readers', 'text', 'Pages'),
    ('layout_pagination_prev', PAGE, 'Page numbers: previous', 'text', 'Previous page'),
    ('layout_pagination_next', PAGE, 'Page numbers: next', 'text', 'Next page'),
    ('layout_pagination_page', PAGE, 'Page numbers: the word before each number', 'text', 'Page'),

    ('layout_event_save_date', 'Calendar', 'Event rows: label for a dated upcoming event', 'text', 'Save the date'),
    ('layout_event_tba', 'Calendar', 'Event rows: label when no date is set', 'text', 'Date to be announced'),
    ('layout_event_tba_short', 'Calendar', 'Event rows: date tile text when no date is set', 'text', 'TBA'),
    ('layout_event_live', 'Calendar', 'Event rows: label during the event', 'text', 'Happening now'),
    ('layout_event_cancelled', 'Calendar', 'Event rows: label for a canceled event', 'text', 'Canceled'),
    ('layout_event_details', 'Calendar', 'Event rows: button text', 'text', 'Details'),
    ('layout_event_range_word', 'Calendar', 'Event rows: word between the first and last day', 'text', 'to',
     'Dates are written "16 to 18", never with a dash.'),

    ('layout_social_eyebrow', 'Social media', 'Follow WRRF: small label', 'text', 'Social media'),
    ('layout_social_heading', 'Social media', 'Follow WRRF: heading', 'text', 'Follow WRRF'),
    ('layout_social_intro', 'Social media', 'Follow WRRF: introduction', 'text',
     'News, photos, and video from CalGames, the WRRF Conference, and our programs, all on WRRF accounts.'),
    ('layout_social_follow', 'Social media', 'Follow WRRF: button text', 'text', 'Follow'),
    ('layout_social_follow_on', 'Social media', 'Follow WRRF: link text before the platform name', 'text',
     'Follow WRRF on'),
    ('layout_social_show', 'Social media', 'Follow WRRF: button that loads a feed', 'text', 'Show recent posts'),
    ('layout_social_show_from', 'Social media', 'Follow WRRF: spoken name of that button, before the platform name',
     'text', 'Show recent WRRF posts from'),
    ('layout_social_facade', 'Social media', 'Follow WRRF: text before the platform name, above the button', 'text',
     'Recent posts from WRRF on'),
    ('layout_social_frame_title', 'Social media', 'Follow WRRF: name of the feed frame, before the platform name',
     'text', 'Recent WRRF posts on'),
    ('layout_social_note', 'Social media', 'Follow WRRF: note under the button', 'html',
     'Showing posts loads content from that platform, which may set its own cookies. See the '
     '<a href="/privacy">privacy policy</a>.'),
    ('layout_social_loading', 'Social media', 'Follow WRRF: while a feed loads', 'text', 'Loading posts'),
    ('layout_social_blocked', 'Social media', 'Follow WRRF: when a feed does not load', 'text',
     'The posts did not load. Your browser may be blocking them.'),

    # ------------------------------------------------------------------ interface messages used by the script
    ('layout_ui_close', PAGE, 'Interface: close button name', 'text', 'Close'),
    ('layout_ui_confirm_title', PAGE, 'Interface: confirmation heading', 'text', 'Please confirm'),
    ('layout_ui_confirm_ok', PAGE, 'Interface: confirmation button', 'text', 'Continue'),
    ('layout_ui_confirm_cancel', PAGE, 'Interface: cancel button', 'text', 'Cancel'),
    ('layout_ui_form_error_title', PAGE, 'Interface: heading above a list of form errors', 'text',
     'Please check these fields'),
    ('layout_ui_field_required', PAGE, 'Interface: message under a required field left empty', 'text',
     'Fill in this field.',
     'Shown by the page itself before a form is sent, in place of the wording each browser would use. A form may '
     'carry its own message for a field.'),
    ('layout_ui_field_choice', PAGE, 'Interface: message under a required choice left empty', 'text',
     'Choose an option.'),
    ('layout_ui_field_email', PAGE, 'Interface: message under an email address that is not complete', 'text',
     'Enter a full email address, such as name@example.org.'),
    ('layout_ui_field_url', PAGE, 'Interface: message under a web address that is not complete', 'text',
     'Enter a full web address that starts with https://.'),
    ('layout_ui_chars_left', PAGE, 'Interface: character counter', 'text', '{n} characters left',
     'Keep {n}: it becomes the number.'),
    ('layout_ui_password_show', PAGE, 'Interface: show password button', 'text', 'Show password'),
    ('layout_ui_password_hide', PAGE, 'Interface: hide password button', 'text', 'Hide password'),
    ('layout_ui_match_ok', PAGE, 'Interface: passwords match', 'text', 'The passwords match.'),
    ('layout_ui_match_no', PAGE, 'Interface: passwords do not match', 'text', 'The passwords do not match yet.'),
    ('layout_ui_unsaved', PAGE, 'Interface: unsaved changes note', 'text', 'You have unsaved changes'),
    ('layout_ui_file_too_big', PAGE, 'Interface: chosen file is too large', 'text', 'This file is larger than the limit'),
    ('layout_ui_file_remove', PAGE, 'Interface: remove chosen file', 'text', 'Remove'),
    ('layout_ui_filter_count', PAGE, 'Interface: filter count', 'text', '{shown} of {total} shown',
     'Keep {shown} and {total}.'),
    ('layout_ui_sorted', PAGE, 'Interface: table sorted announcement', 'text', 'Sorted by {column}, {direction}',
     'Keep {column} and {direction}.'),
    ('layout_ui_ascending', PAGE, 'Interface: sort direction, low to high', 'text', 'ascending'),
    ('layout_ui_descending', PAGE, 'Interface: sort direction, high to low', 'text', 'descending'),
    ('layout_ui_countdown_units', PAGE, 'Interface: countdown units', 'text', 'days,hours,minutes,seconds',
     'Four words separated by commas.'),
    ('layout_ui_countdown_units_one', PAGE, 'Interface: countdown units when the number is 1', 'text',
     'day,hour,minute,second',
     'Four words separated by commas, in the same order. Used when a countdown shows exactly 1, as in "1 day".'),
    ('layout_ui_previous', PAGE, 'Interface: previous photo', 'text', 'Previous photo'),
    ('layout_ui_next', PAGE, 'Interface: next photo', 'text', 'Next photo'),
    ('layout_ui_photo_viewer', PAGE, 'Interface: photo viewer name', 'text', 'Photo viewer'),
    ('layout_ui_copied', PAGE, 'Interface: copied message', 'text', 'Copied {text}', 'Keep {text}.'),
    ('layout_ui_list_count', PAGE, 'Interface: staff list editor row count', 'text', '{n} rows'),
    ('layout_ui_row_removed', PAGE, 'Interface: staff list editor, row removed', 'text', 'Row removed.'),
    ('layout_ui_undo', PAGE, 'Interface: undo', 'text', 'Undo'),
    ('layout_ui_date_empty', PAGE, 'Interface: staff event form, no date yet', 'text', 'Date to be announced'),
]

# Earlier defaults that move to the current default even if a staff save stored them unchanged.
# Footer link labels are title case (owner copy standards: navigation and footer link labels name the destination).
SUPERSEDED = {
    # The footer join button now reads the mailing lists (list block maillists), so the community links no longer
    # carry their own copy of the group link. A row saved with the old default moves to the new one at boot.
    'layout_footer_community': [[
        {'label': 'WRRF community group', 'url': 'https://groups.google.com/g/wrrf-community', 'icon': 'group'},
        {'label': 'CalGames on Chief Delphi', 'url': 'https://www.chiefdelphi.com/tag/calgames', 'icon': 'forum'},
    ]],
    'layout_footer_contact': ['Contact us'],
    'layout_footer_privacy': ['Privacy policy'],
    'layout_footer_staff': ['Staff sign-in'],
    # The button on the "not allowed" page names the same page as the footer link, so it carries the same words.
    'layout_staff_login': ['Staff sign-in'],
    # Final quality pass: the line leads with what the visitor can do.
    'layout_search_error': ['Suggestions are not available right now. Press Enter to search.'],
    # The example named a word that finds nothing while the Records page is hidden.
    'layout_search_placeholder': ['Try CalGames, volunteer, or bylaws'],
    'layout_search_placeholder_short': ['Try CalGames or bylaws'],
}
