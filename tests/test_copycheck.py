"""Unit tests for app/copycheck.py, the owner's COPY STANDARDS checker (owner-decisions.md, 2026-11-11).

Every rule has examples it must flag and look-alikes it must leave alone. The heuristics are tuned to miss a doubtful
case rather than flag good copy, so the false-positive cases matter as much as the positive ones.
"""
from __future__ import annotations

import pytest

from app.copycheck import (BRITISH_TO_AMERICAN, Issue, check_text, check_value, heading_style, is_title_case,
                           role_for_block, staff_notice, to_sentence_case, to_title_case)


def rules(text, kind='text', label=None, severity=None):
    return [i.rule for i in check_text(text, kind, label) if severity is None or i.severity == severity]


def errors(text, kind='text', label=None):
    return [i for i in check_text(text, kind, label) if i.severity == 'error']


# ================================================================================================ the API
def test_returns_issue_objects_with_rule_message_span_and_suggestion():
    [i] = check_text('Teams, mentors and volunteers.')
    assert isinstance(i, Issue)
    assert i.rule == 'serial_comma' and 'comma before "and"' in i.message
    assert i.snippet == 'Teams, mentors and volunteers'
    assert i.suggestion == 'Teams, mentors, and volunteers'
    assert i.span == (0, len('Teams, mentors and volunteers')) and i.severity == 'error'


def test_clean_copy_and_empty_input_have_no_issues():
    assert check_text('') == [] and check_text(None) == [] and check_text('   ') == []
    assert check_text('Teams, mentors, and volunteers build, test, and compete.') == []
    assert check_text('<p>Students and mentors meet at Maker Nexus in Sunnyvale.</p>', kind='html') == []


# ============================================================================================ serial comma
@pytest.mark.parametrize('text', [
    'Teams, mentors and volunteers are welcome.',
    'Teams build, test and compete.',
    'Bring a laptop, a charger or a notebook.',
    'Search WRRF events, pages, people and documents.',
    'Hardware, Software and Business days',
    'STEM education through off-season robotics competitions, conferences and workshops.',
])
def test_serial_comma_missing_is_flagged(text):
    assert 'serial_comma' in rules(text), text


@pytest.mark.parametrize('text', [
    'Teams and mentors are welcome.',                                   # a pair
    'Teams, mentors, and volunteers are welcome.',                      # already there
    'After the event, teams and mentors go home.',                      # introductory phrase, not a list
    'Yes, teams and mentors are welcome.',
    'In 2025, 40 teams and 300 volunteers came.',
    'Choose a color between red, blue and green.',                      # "between X and Y"
    'Both the hardware, the software and more.',                        # "both ... and"
    'Pick either the hardware, software or nothing.',                   # "either ... or"
    'Use and/or when you must, teams and mentors.',
    'Saturday, November 21 and Sunday, November 22',                    # two dates
    'Maker Nexus, Sunnyvale and Prospect High School, Saratoga',        # two places with their cities
    'Sunnyvale, CA and Saratoga',
    'See sections 5 and 6 of the Prospectus, sections 5 and 6.',
    '$5,000 and up',                                                    # a number with a thousands comma
    'WRRF, not FIRST, runs CalGames and files the paperwork.',          # a contrast, not a list
    'A nonprofit, founded in 2000 and incorporated in 2003.',
    'Name, contact, school, grade, essays or responses, and guardian contact.',   # "or" inside one item
    'CalGames, load-in or load-out',                                    # a "name, detail" label
    'If it rains, we stay and play.',
    'Western Region Robotics Forum, Inc. and its volunteers',
    'Safety and Reporting, Board, and Interns',                         # a name that contains "and"
])
def test_serial_comma_leaves_non_lists_alone(text):
    assert 'serial_comma' not in rules(text, severity='error'), (text, check_text(text))


def test_serial_comma_on_numbers_is_only_a_review():
    issues = [i for i in check_text('Teams 971, 254 and 692 won.') if i.rule == 'serial_comma']
    assert issues and all(i.severity == 'review' for i in issues)


def test_serial_comma_in_html_does_not_join_separate_cells_or_items():
    html = '<ul><li>Teams, mentors</li><li>and volunteers</li></ul><table><tr><td>A, B</td><td>and C</td></tr></table>'
    assert 'serial_comma' not in rules(html, kind='html')
    assert 'serial_comma' in rules('<p>Teams, <strong>mentors</strong> and volunteers.</p>', kind='html')


# ========================================================================================= British spelling
def test_the_word_list_is_large_and_covers_the_usual_patterns():
    assert len(BRITISH_TO_AMERICAN) >= 400
    for gb, us in [('colour', 'color'), ('behaviour', 'behavior'), ('organisation', 'organization'),
                   ('organise', 'organize'), ('centre', 'center'), ('programme', 'program'), ('licence', 'license'),
                   ('catalogue', 'catalog'), ('analyse', 'analyze'), ('favourite', 'favorite'), ('neighbour', 'neighbor'),
                   ('travelling', 'traveling'), ('cancelled', 'canceled'), ('grey', 'gray'), ('whilst', 'while'),
                   ('amongst', 'among'), ('defence', 'defense'), ('enrolment', 'enrollment'), ('practise', 'practice'),
                   ('judgement', 'judgment'), ('labelled', 'labeled'), ('recognised', 'recognized')]:
        assert BRITISH_TO_AMERICAN[gb] == us, gb
    # words that are already American, or both, are not in the list
    for word in ('advertise', 'exercise', 'surprise', 'dialogue', 'program', 'license', 'cancellation', 'forwards'):
        assert word not in BRITISH_TO_AMERICAN, word


@pytest.mark.parametrize('text, fix', [
    ('Pick a colour.', 'color'), ('The Colour roles.', 'Color'), ('We organise CalGames.', 'organize'),
    ('Meet at the centre.', 'center'), ('Travelling teams are welcome.', 'Traveling'),
    ('The event was cancelled.', 'canceled'), ('Wait whilst it loads.', 'while'), ('Choose your favourite.', 'favorite'),
    ('Our programme runs all year.', 'program'), ('Per cent of teams.', 'percent'),
])
def test_british_spellings_are_flagged_with_the_american_word(text, fix):
    found = [i for i in check_text(text) if i.rule == 'british_spelling']
    assert found and found[0].suggestion.lower() == fix.lower(), (text, found)


@pytest.mark.parametrize('text', [
    'The data-colour attribute', 'Use the colour_token in code.', 'Open /colour-guide for more.',
    'Visit www.colour.org today.', 'Write to colour@example.org today.', '<code>colour</code> is a key.',
    'Meet at the Civic Centre Theatre.',        # a capitalized run of words is a proper name
    'Google forwards the address.',             # "forwards" is a verb
])
def test_british_spelling_skips_code_addresses_and_proper_names(text):
    kind = 'html' if '<code>' in text else 'text'
    assert 'british_spelling' not in rules(text, kind), (text, check_text(text, kind))


# ===================================================================================================== dashes
@pytest.mark.parametrize('text', ['Teams — and mentors', 'October 16–18', 'A&mdash;B', 'Ten &ndash; twelve',
                                  'Purchasing - Scaling Auto', 'Pick one -- or two'])
def test_em_en_and_spaced_hyphen_dashes_are_flagged(text):
    assert 'dash' in rules(text), text


def test_a_range_dash_suggests_to():
    [i] = [i for i in check_text('Doors open October 16–18.') if i.rule == 'dash']
    assert ' to ' in i.suggestion and 'range' in i.message


@pytest.mark.parametrize('text', ['A well-known, hands-on event', 'K-16 students', 'Call 408-555-0100',
                                  'The .grid--center class', 'card--plate', 'Use --gold in CSS'])
def test_real_hyphens_and_code_are_not_dashes(text):
    assert 'dash' not in rules(text), (text, check_text(text))


def test_entities_in_html_are_decoded_before_the_dash_check():
    assert 'dash' in rules('<p>Yes&mdash;no</p>', kind='html')
    assert 'dash' not in rules('<p>Yes, no</p>', kind='html')


# ============================================================================================ capitalization
@pytest.mark.parametrize('text, good', [
    ('Board of directors', 'Board of Directors'), ('Code of conduct', 'Code of Conduct'),
    ('Privacy policy', 'Privacy Policy'), ('Document library', 'Document Library'),
    ('Call for presenters', 'Call for Presenters'), ('Safety and reporting', 'Safety and Reporting'),
    ('Team registration', 'Team Registration'), ('Staff Sign-in', 'Staff Sign-In'),
    ('Board Of Directors', 'Board of Directors'), ('Limit Per Team', 'Limit per Team'),
])
def test_titles_menu_labels_and_page_titles_are_title_case(text, good):
    found = [i for i in check_text(text, label='title') if i.rule == 'capitalization']
    assert found and found[0].severity == 'error' and found[0].suggestion == good, (text, found)
    assert check_text(good, label='title') == []


def test_title_case_follows_the_owners_short_word_list():
    assert to_title_case('the volunteers behind WRRF') == 'The Volunteers Behind WRRF'
    assert to_title_case('a guide to the field at a glance') == 'A Guide to the Field at a Glance'
    assert to_title_case('what to bring up') == 'What to Bring Up'           # first and last words always capitalized
    assert to_title_case('more from WRRF') == 'More From WRRF'               # four letters: capitalized (AP style)
    assert to_title_case('photos with permission') == 'Photos With Permission'
    assert to_title_case('limit per team') == 'Limit per Team'               # three letters or fewer: lower case
    assert to_title_case('register via the form') == 'Register via the Form'
    assert to_title_case('per team') == 'Per Team'                           # first word: capitalized
    assert to_title_case('sign-in and check-in') == 'Sign-In and Check-In'
    assert is_title_case('Workshop Series 2026') and is_title_case('CalGames 2026') and is_title_case('2025 Sessions')
    assert not is_title_case('Mission and story')


@pytest.mark.parametrize('text', ['Three ways to join in', 'What should I bring?', 'Four things to know',
                                  'Keeps the field running', 'Message sent', 'Sign-up received', 'Please confirm',
                                  'Nothing found for', 'Join us at CalGames'])
def test_sentence_like_headings_are_recognized(text):
    assert heading_style(text) == 'sentence', text


@pytest.mark.parametrize('text', ['Board of Directors', 'Call for Presenters', 'Sponsor Levels', 'Team Registration',
                                  'Our Policies', 'WRRF in Numbers', 'From the Field', 'Code of Conduct', 'Mission'])
def test_name_like_headings_are_recognized(text):
    assert heading_style(text) == 'name', text


def test_heading_calls_are_reviews_not_errors():
    [i] = check_text('Board of directors', label='heading')
    assert i.rule == 'capitalization' and i.severity == 'review' and i.suggestion == 'Board of Directors'
    [i] = check_text('Three Ways To Join In', label='heading')
    assert i.severity == 'review' and i.suggestion == 'Three ways to join in'
    assert check_text('Three ways to join in', label='heading') == []
    assert check_text('Board of Directors', label='heading') == []


def test_buttons_are_sentence_case_and_short_names_are_left_alone():
    assert check_text('Send message', label='button') == [] and check_text('Sign in', label='button') == []
    [i] = check_text('Send Your Message Now', label='button')
    assert i.severity == 'review' and i.suggestion == 'Send your message now'
    assert check_text('Privacy Policy', label='button') == []           # a button that names a page


def test_sentence_case_keeps_proper_nouns_and_acronyms():
    assert to_sentence_case('Join The WRRF Mailing List For CalGames') == 'Join the WRRF mailing list for CalGames'
    assert to_sentence_case('Volunteer At Maker Nexus In Sunnyvale') == 'Volunteer at Maker Nexus in Sunnyvale'


@pytest.mark.parametrize('text, want', [
    ('Calgames is back.', 'CalGames'), ('See you at calgames.', 'CalGames'), ('Cal Games 2026', 'CalGames'),
    ('Wrrf runs it.', 'WRRF'), ('Watch on Youtube.', 'YouTube'), ('Join our google groups.', 'Google Groups'),
    ('Download the pdf now.', 'PDF'), ('An frc team.', 'FRC'), ('Meet at Maker nexus.', 'Maker Nexus'),
    ('Under ab 506 rules.', 'AB 506'), ('A Stem education program.', 'STEM '), ('Results on The Blue alliance.', 'The Blue Alliance'),
    ('Every monday night.', 'Monday'), ('First Robotics Competition teams', 'FIRST'),
])
def test_proper_nouns_and_acronyms_are_exact(text, want):
    found = [i for i in check_text(text) if i.rule == 'capitalization']
    assert found and found[0].suggestion == want, (text, found)


@pytest.mark.parametrize('text', [
    'Visit calgames.org for the packet.', 'Write to calgames@wrrf.org today.', 'Open wrrf.org/calgames now.',
    'The "calgames" tag', 'A plant stem grows.', 'The red alliance and the blue alliance play.', 'May we help?',
    'The {count} placeholder', 'The #calgames tag',
])
def test_proper_noun_checks_skip_addresses_code_and_ordinary_words(text):
    assert 'capitalization' not in rules(text), (text, check_text(text))


def test_first_must_be_italic_in_html():
    assert 'first_italic' in rules('<p>FIRST Robotics Competition</p>', kind='html')
    assert 'first_italic' not in rules('<p><em>FIRST</em> Robotics Competition</p>', kind='html')
    assert 'first_italic' not in rules('FIRST Robotics Competition')       # plain text cannot carry italics


def test_long_text_typed_in_capitals_is_a_review():
    [i] = check_text('JOIN THE MAILING LIST TODAY', label='heading')
    assert i.rule == 'capitalization' and i.severity == 'review'


# ================================================================================================ sentences
def test_sentences_start_with_a_capital():
    assert 'sentence_start' in rules('Doors open at 9 a.m. the field opens later. teams arrive.')
    assert 'sentence_start' in rules('the event starts at noon and runs late.')
    for ok in ('Doors open at 9 a.m. and close at 5 p.m. daily.', 'Use e.g. a laptop.', 'Ask "need help?" here.',
               'Placeholders look like https://... or /page here', 'admin-head: title, guidance, and actions.',
               'to move'):
        assert 'sentence_start' not in rules(ok), (ok, check_text(ok))


def test_multi_sentence_text_ends_with_terminal_punctuation():
    assert 'terminal_punctuation' in rules('Teams register in May. They build all summer long and compete')
    for ok in ('Teams register in May. They compete in October.', 'Need this in another language? Ask for help',
               'Per team, per season. Source: FIRST cost and registration', 'One fragment without a period'):
        assert 'terminal_punctuation' not in rules(ok), ok


# ========================================================================================= times and dates
@pytest.mark.parametrize('text, fix', [('Doors open at 9am.', '9 a.m.'), ('Doors open at 9 AM.', '9 a.m.'),
                                       ('Lunch at 12:30pm.', '12:30 p.m.'), ('Start 9:00 AM.', '9 a.m.'),
                                       ('Start at 9:00 a.m. sharp.', '9 a.m.'), ('Ends 4 p.m', '4 p.m.')])
def test_times_are_written_9_am(text, fix):
    found = [i for i in check_text(text) if i.rule == 'time']
    assert found and found[0].suggestion == fix, (text, found)


@pytest.mark.parametrize('text', ['Doors open at 9 a.m.', 'From 10 a.m. to 4 p.m.', 'At 9:30 a.m. sharp.',
                                  'Room 9 am going', 'The noon break'])
def test_good_times_pass(text):
    assert 'time' not in rules(text), (text, check_text(text))


@pytest.mark.parametrize('text, fix', [('On Nov. 21 we meet.', 'November 21'), ('On Nov 21 we meet.', 'November 21'),
                                       ('Sept 7 at noon.', 'September 7'), ('November 21st is the day.', 'November 21')])
def test_dates_are_written_in_full(text, fix):
    found = [i for i in check_text(text) if i.rule == 'date']
    assert found and found[0].suggestion == fix, (text, found)


def test_day_month_order_and_hyphen_ranges_are_reviews():
    assert [i.severity for i in check_text('On 21 November 2026 we meet.') if i.rule == 'date'] == ['review']
    assert [i.severity for i in check_text('Ages 14-18 can help.') if i.rule == 'range'] == ['review']
    assert 'range' not in rules('Call 408-555-0100 or see 2026-11-21.')
    assert check_text('November 21, 2026, from 10 a.m. to noon.') == []


def test_date_tiles_in_html_are_graphics_not_dates():
    tile = '<time class="event-date"><span class="month">Nov</span> <span class="day">21</span></time>'
    assert 'date' not in rules(tile, kind='html')


def test_small_numbers_in_running_text_are_a_review():
    found = [i for i in check_text('We need 3 volunteers.') if i.rule == 'number']
    assert found and found[0].severity == 'review' and found[0].suggestion == 'three volunteers'
    for ok in ('Team 254 won.', 'Doors open at 9 a.m.', 'Session 2 starts.', 'It takes 3 hours.', 'Up to 10 students.',
               'Ages 9 and up.'):
        assert 'number' not in rules(ok), (ok, check_text(ok))


# ======================================================================================= spacing and marks
def test_double_spaces_and_space_before_punctuation():
    assert 'spacing' in rules('Teams  and mentors.')
    assert 'punctuation_space' in rules('Teams and mentors .') and 'punctuation_space' in rules('Hello , world')
    assert 'spacing' not in rules('<p>Teams  and mentors.</p>', kind='html')     # a browser collapses it
    assert 'punctuation_space' not in rules('Wait...')


def test_apostrophes_and_quotes_follow_the_straight_site_convention():
    assert 'apostrophe' in rules('WRRF’s goal') and 'quotes' in rules('choose “Show posts”')
    assert 'apostrophe' in rules('<p>WRRF&rsquo;s goal</p>', kind='html')
    assert check_text("WRRF's goal and the \"Show posts\" button.") == []
    [i] = [i for i in check_text('WRRF’s goal') if i.rule == 'apostrophe']
    assert "WRRF's" in i.suggestion


def test_repeated_words():
    assert 'repeated_word' in rules('Bring the the laptop.') and 'repeated_word' in rules('It is is fine.')
    for ok in ('He said that that was fine.', 'Team 254 254', 'Walla Walla is far.', 'Bring the laptop.'):
        assert 'repeated_word' not in rules(ok), ok


# ======================================================================================== HTML extraction
def test_html_tags_entities_and_code_are_handled():
    html = ('<h2>Board of directors</h2><p>Teams &amp; mentors, <a href="https://www.colour.org">the colour site</a>'
            ' and more.</p><pre>colour colour</pre><script>var colour = 1;</script>')
    found = check_text(html, kind='html')
    assert {(i.rule, i.severity) for i in found} >= {('capitalization', 'review'), ('british_spelling', 'error')}
    assert sum(1 for i in found if i.rule == 'british_spelling') == 1          # only the visible "colour" link text
    assert all(i.rule != 'repeated_word' for i in found)                        # <pre> is ignored


def test_html_h1_is_a_title_and_buttons_are_buttons():
    assert [(i.rule, i.severity) for i in check_text('<h1>Document library</h1>', kind='html')] == [('capitalization', 'error')]
    assert check_text('<button>Send message</button>', kind='html') == []
    assert check_text('<a class="btn btn--purple" href="/x">Send Your Message Now</a>', kind='html')[0].severity == 'review'


def test_alt_text_and_aria_labels_are_checked():
    assert 'british_spelling' in rules('<img src="/x.png" alt="A colour photo">', kind='html')
    assert 'british_spelling' in rules('<button aria-label="Pick a colour">x</button>', kind='html')


def test_template_expressions_are_masked():
    assert check_text('{{ blocks.calgames_title }}, {{ a }} and {% if x %}{{ y }}{% endif %}', kind='html') == []
    assert rules('{% if x %}colour{% endif %}', kind='html') == ['british_spelling']   # literal text is copy


# ========================================================================================== block helpers
def test_roles_for_content_blocks():
    assert role_for_block('layout_nav', 'Primary navigation', 'label') == 'title'
    assert role_for_block('meta_about_title', 'Browser tab title') == 'title'
    assert role_for_block('layout_footer_privacy', 'Footer: privacy link text') == 'title'
    assert role_for_block('about_people_title', 'People: heading') == 'heading'
    assert role_for_block('contact_submit_button', 'Send button') == 'button'
    assert role_for_block('about_intro', 'Intro text') == 'body'
    assert role_for_block('home_resources_links', 'Quick links', 'title') == 'heading'
    assert role_for_block('home_resources_links', 'Quick links', 'text') == 'body'


def test_check_value_reports_list_rows_by_number_and_field_label():
    schema = [{'name': 'label', 'label': 'Menu text', 'type': 'text'}, {'name': 'url', 'label': 'Link', 'type': 'url'}]
    rows = [{'label': 'Mission', 'url': '/about'}, {'label': 'Board of directors', 'url': '/board'}]
    [(where, issue)] = check_value(rows, 'list', 'layout_nav', 'Primary navigation', schema)
    assert where == 'row 2, Menu text' and issue.suggestion == 'Board of Directors'
    assert check_value('Teams, mentors and volunteers.', 'text', 'x', 'Intro')[0][1].rule == 'serial_comma'
    assert check_value('https://example.org/colour', 'url', 'x_url', 'Link') == []


def test_staff_notice_names_the_block_the_snippet_and_the_rewrite():
    [(where, issue)] = check_value('Teams, mentors and volunteers.', 'text', 'x', 'Intro')
    note = staff_notice(where, issue, 'Intro')
    assert note == ('Style check: add a comma before "and" in this list. In "Intro": "Teams, mentors and volunteers". '
                    'Suggested: "Teams, mentors, and volunteers".')
    [(where, issue)] = check_value('Board of directors', 'text', 'about_board_title', 'Board: heading')
    assert staff_notice(where, issue, 'Board: heading').startswith('Style check (worth a look): ')


def test_the_checkers_own_messages_follow_the_standards():
    samples = ['Teams, mentors and volunteers.', 'Pick a colour.', 'A — B', 'Board of directors', 'Calgames',
               'Doors open at 9am.', 'On Nov 21.', 'Teams  go.', 'Bring the the laptop.', 'WRRF’s goal']
    msgs = {i.message for s in samples for label in (None, 'title') for i in check_text(s, label=label)}
    assert msgs
    bad = [(m, check_text(m)) for m in msgs if [i for i in check_text(m) if i.severity == 'error']]
    assert not bad, bad
