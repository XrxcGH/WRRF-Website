"""Resources page and the public document library: every visitor-facing string, link and image.

Group in the staff area: Resources. Keys start with `resources_` (the Resources page) or `documents_`
(the Document Library) so site search maps them to /resources and /documents.

Verified research items D1 to D5 (web-research-final.json, checked November 11, 2026):
* D1  specific <em>FIRST</em> and California links replace the generic card; the broken team-management link is gone.
* D2  <em>FIRST</em> programs at a glance (grades and ages, linked to <em>FIRST</em>).
* D3  start or join a team, with the 2026 to 2027 registration costs exactly as <em>FIRST</em> lists them. Every cost carries an
      "as of" date (shown) and a staff-only source, like every other dated figure on the site (asof_label).
* D4  team grants: a PROPOSAL for the Board, clearly labeled, behind the publish toggle `grants_show` (off). No dollar
      amounts: the Board sets the pool and the per-team limit by resolution before a round opens.
* D5  "We link to <em>FIRST</em> documents and never host them": one public line, one staff hint on the upload form.
The Document Library page itself exists for visitors only while a public document exists (app/features.py).
"""
from ..data.conference_data import SESSIONS_2025_COUNT

PAGE = 'Resources'

BLOCKS = [
    # ------------------------------------------------------------------ Resources page: head
    ('resources_crumb_home', PAGE, 'Breadcrumb: Home', 'text', 'Home'),
    ('resources_eyebrow', PAGE, 'Page head: small label', 'text', ''),
    ('resources_title', PAGE, 'Page head: heading', 'text', 'Resources'),
    ('resources_summary', PAGE, 'Page head: one-line summary', 'html',
     'Guides and links for <em>FIRST</em>&reg; Robotics Competition teams and mentors.',
     'Keep it to one sentence. Write <em>FIRST</em> in italics.'),
    ('resources_head_button', PAGE, 'Page head: button text', 'text', 'Find a guide'),
    ('resources_head_button_url', PAGE, 'Page head: button link', 'url', '#guides',
     'A section of this page (#guides) or any address.'),
    ('resources_hero_image', PAGE, 'Page head: picture', 'image', '',
     'Leave empty to show the brand illustration.'),
    ('resources_hero_image_alt', PAGE, 'Page head: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ latest downloads strip
    ('resources_featured_toggle', PAGE, 'Show the latest downloads strip', 'toggle', 'on',
     'Shows the newest public files from the document library. It hides itself when the library is empty.'),
    ('resources_featured_eyebrow', PAGE, 'Latest downloads: small label', 'text', ''),
    ('resources_featured_title', PAGE, 'Latest downloads: heading', 'text', 'New in the Library'),
    ('resources_featured_text', PAGE, 'Latest downloads: one line', 'text', ''),
    ('resources_featured_all', PAGE, 'Latest downloads: link to the whole library', 'text', 'All documents'),
    ('resources_featured_download', PAGE, 'Latest downloads: the word in the download button tooltip', 'text',
     'Download', 'Each row ends in a small download icon. Screen readers hear this word with the title of the file.'),

    # ------------------------------------------------------------------ guides and links
    ('resources_links_eyebrow', PAGE, 'Guides and links: small label', 'text', ''),
    ('resources_links_title', PAGE, 'Guides and links: heading', 'text', 'Find what your team needs'),
    ('resources_links_text', PAGE, 'Guides and links: one line', 'text', ''),
    ('resources_filter_label', PAGE, 'Filter box: label', 'text', 'Filter resources'),
    ('resources_filter_placeholder', PAGE, 'Filter box: placeholder', 'text', 'Try CAD, grants, or forum'),
    ('resources_filter_all', PAGE, 'Topic buttons: the "show everything" button', 'text', 'All'),
    ('resources_filter_topics_label', PAGE, 'Topic buttons: name for screen readers', 'text', 'Topic'),
    ('resources_count_text', PAGE, 'Result count', 'text', 'Showing {shown} of {total}',
     'Keep {shown} and {total}; they are replaced by numbers.'),
    # The count above the cards already reads "Showing 0 of 13", so the message is the next step (quality pass).
    ('resources_filter_empty', PAGE, 'Message when nothing matches', 'text',
     'Try fewer words, or pick All to see every guide.'),
    {'key': 'resources_groups', 'page': PAGE, 'label': 'Topics (the buttons and card labels)', 'type': 'list',
     'hint': 'One row per topic. The key links the cards below to a topic. Icon names that exist: wrench, team, '
             'flag-checkered, award, users, book, bulb, code, gear, school, target, route, layers, handshake.',
     'schema': [{'name': 'key', 'label': 'Key (lowercase letters, no spaces)', 'type': 'text'},
                {'name': 'label', 'label': 'Topic name', 'type': 'html'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'}],
     'value': [
         {'key': 'build', 'label': 'Build', 'icon': 'wrench'},
         {'key': 'mentors', 'label': 'Mentors', 'icon': 'team'},
         {'key': 'events', 'label': 'Events', 'icon': 'flag-checkered'},
         {'key': 'official', 'label': '<em>FIRST</em> Official', 'icon': 'award'},
         {'key': 'community', 'label': 'Community', 'icon': 'users'},
     ]},
    {'key': 'resources_links', 'page': PAGE, 'label': 'Resource cards', 'type': 'list',
     'hint': 'One card per link. Keep the text to one short sentence. Use the topic key from the list above. '
             'Leave the list empty to hide the section. Link to <em>FIRST</em> pages; never upload <em>FIRST</em> documents.',
     'schema': [{'name': 'group', 'label': 'Topic key', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'html'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'html'},
                {'name': 'url', 'label': 'Link', 'type': 'url'},
                {'name': 'cta', 'label': 'Link text', 'type': 'text'},
                {'name': 'checked_on', 'label': 'Checked on (optional date a person last opened the link, for example '
                 'March 2026)', 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source or note (staff only)', 'type': 'text', 'staff_only': True,
                 'hint': 'Staff only: never shown on the website.'}],
     'value': [
         {'group': 'build', 'title': 'WPILib Documentation',
          'text': 'Robot code, simulation, and control docs.',
          'url': 'https://docs.wpilib.org/', 'cta': 'Open docs'},
         {'group': 'build', 'title': 'Onshape for Education',
          'text': 'Free browser-based CAD for student teams.',
          'url': 'https://www.onshape.com/en/education/', 'cta': 'See program'},
         {'group': 'mentors', 'title': '<em>FIRST</em> Youth Protection Program',
          'text': 'Training and California requirements.',
          'url': 'https://www.firstinspires.org/programs/youth-protection-program', 'cta': 'Read program',
          'source': 'Checked November 11, 2026: the page lists the California requirements (Live Scan and mandated '
                    'reporter training). Research item D1.'},
         {'group': 'mentors', 'title': 'Coaches and Mentors',
          'text': 'Checklist, fundraising toolkit, and mentor training.',
          'url': 'https://www.firstinspires.org/community/teams/coaches-and-mentors', 'cta': 'Open page',
          'source': 'Checked November 11, 2026. Replaces the old team management guides link, which returned 404.'},
         {'group': 'events', 'title': 'Conference 2025 Sessions',
          'text': f'Topics from {SESSIONS_2025_COUNT} talks and workshops.',
          'url': '/conference/2025', 'cta': 'See sessions'},
         {'group': 'events', 'title': 'The Blue Alliance',
          'text': 'Results, schedules, and team histories.',
          'url': 'https://www.thebluealliance.com/', 'cta': 'Open site'},
         {'group': 'events', 'title': '<span class="nowrap">Off-Season</span> Events List',
          'text': 'Off-season events, as <em>FIRST</em> lists them.',
          'url': 'https://frc-events.firstinspires.org/2026/events/OffSeason', 'cta': 'See list',
          'source': 'Season-bound: change the year in the address each summer. As of November 11, 2026 the 2027 page '
                    'exists but lists no events yet. Link checked November 11, 2026. Research item D1. Optional second card, held back '
                    'to keep the page short: Hosting an Off-Season Event, '
                    'https://www.firstinspires.org/resources/library/frc/off-season-events (written for the 2026 '
                    'off-season; its dates have passed).'},
         {'group': 'official', 'title': '<em>FIRST</em> Resource Library',
          'text': 'Manuals for FRC teams, including pneumatics.',
          'url': 'https://www.firstinspires.org/resource-library', 'cta': 'Open library'},
         {'group': 'official', 'title': 'Safety Manual',
          'text': 'Shop and event safety.',
          'url': 'https://www.firstinspires.org/hubfs/web/program/all/safety-manual.pdf', 'cta': 'Open PDF',
          'source': 'A PDF on the program\'s own servers (Rev. September 2026). We link to it and never host it.'},
         {'group': 'official', 'title': '<em>FIRST</em> Team Grants',
          'text': 'Sponsor grants by program and season.',
          'url': 'https://www.firstinspires.org/programs/team-grant-opportunities', 'cta': 'See grants'},
         {'group': 'official', 'title': 'Scholarships',
          'text': 'Most are due December to April of senior year.',
          'url': 'https://www.firstinspires.org/scholarships', 'cta': 'See scholarships'},
         {'group': 'community', 'title': '<em>FIRST</em> California Robotics',
          'text': 'Events, support, and help starting a team.',
          'url': 'https://cafirst.org', 'cta': 'Visit site'},
         {'group': 'community', 'title': 'Chief Delphi',
          'text': 'The FRC forum for off-season news.',
          'url': 'https://www.chiefdelphi.com/', 'cta': 'Open forum'},
     ]},
    ('resources_trademark_toggle', PAGE, 'Show the trademark line under the cards', 'toggle', 'off',
     'The footer of every page already carries the required notice (Brand and Document Standards, section 9.8), so '
     'this repeat is off by default.'),
    ('resources_trademark', PAGE, 'Trademark line', 'html',
     '<em>FIRST</em>&reg; and <em>FIRST</em>&reg; Robotics Competition are trademarks of For Inspiration and '
     'Recognition of Science and Technology (<em>FIRST</em>&reg;).',
     'Do not reword the first sentence.'),

    # ------------------------------------------------------------------ D5: link to <em>FIRST</em> documents, never host them
    # The same rule, said as what the visitor gets (quality pass, 2026-11-29): a link to the source, never a copy.
    ('documents_first_note', PAGE, 'Documents we link to, never host: the public line', 'html',
     'We link to <em>FIRST</em> documents at the source, so you get the current version.',
     'Shown under the resource cards and on the Document Library page. <em>FIRST</em> asks that its content stay on its own '
     'servers (the <em>FIRST</em> season materials page), so WRRF links to it and never hosts a copy.'),
    ('documents_staff_upload_hint', PAGE, 'Documents we link to, never host: the hint staff see on the upload form', 'html',
     'Do not upload <em>FIRST</em>&reg; manuals, forms, or logos. Link to them instead. Write <em>FIRST</em> in italics, with the '
     'registered mark on first use on a page.',
     'Staff only: shown above the upload form in Staff, Documents. Never shown on the website.'),

    # ------------------------------------------------------------------ D2: <em>FIRST</em> programs at a glance
    ('resources_programs_toggle', PAGE, 'Show the programs at a glance', 'toggle', 'on',
     'Three short cards that say who each <em>FIRST</em> program is for. Check them when <em>FIRST</em> names its next K to 8 program.'),
    ('resources_programs_title', PAGE, 'Programs: heading', 'html', '<em>FIRST</em> Programs at a Glance'),
    {'key': 'resources_programs', 'page': PAGE, 'label': 'Programs: cards', 'type': 'list',
     'hint': 'One card per program. Grades and ages come from the <em>FIRST</em> programs page; the one link below the cards '
             'leads there. Icon names: puzzle, gear, robot, bulb, trophy, school.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'name', 'label': 'Program name', 'type': 'html'},
                {'name': 'grades', 'label': 'Grades', 'type': 'text'},
                {'name': 'ages', 'label': 'Ages', 'type': 'text'},
                {'name': 'note', 'label': 'One short note (optional)', 'type': 'html'},
                {'name': 'source', 'label': 'Source (staff only: where this comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}],
     'value': [
         # The note names the fact as a label (quality pass, 2026-11-29). What follows the program is not announced, so
         # the card says nothing about it.
         {'icon': 'puzzle', 'name': '<em>FIRST</em> LEGO League', 'grades': 'Grades K to 8', 'ages': 'Ages 5 to 16',
          'note': 'Final season: 2026 to 2027.',
          'source': 'Programs page on the official site; the final season is stated on its cost and registration '
                    'page and in its post of March 19, 2026. Checked November 11, 2026. Re-check when the next K to 8 '
                    'program is named.'},
         {'icon': 'gear', 'name': '<em>FIRST</em> Tech Challenge', 'grades': 'Grades 7 to 12', 'ages': 'Ages 12 to 18',
          'note': '', 'source': 'Programs page on the official site. Checked November 11, 2026.'},
         {'icon': 'robot', 'name': '<em>FIRST</em> Robotics Competition', 'grades': 'Grades 9 to 12',
          'ages': 'Ages 14 to 18', 'note': 'CalGames is an off-season event for this program.',
          'source': 'Programs page on the official site; CalGames line from the WRRF CalGames library documents. Checked '
                    'November 11, 2026.'},
     ]},
    ('resources_programs_link', PAGE, 'Programs: link text', 'html', 'See all <em>FIRST</em> programs'),
    ('resources_programs_url', PAGE, 'Programs: link address', 'url', 'https://www.firstinspires.org/programs'),

    # ------------------------------------------------------------------ D3: start or join a team, with costs
    ('resources_start_toggle', PAGE, 'Show start or join a team', 'toggle', 'on',
     'Steps for starting a team, how to find one to join, and the registration costs.'),
    ('resources_start_title', PAGE, 'Start or join a team: heading', 'text', 'Start or join a team'),
    ('resources_start_text', PAGE, 'Start or join a team: one line under the heading', 'html',
     'Each <em>FIRST</em> Robotics Competition team needs two adult lead coaches.'),
    {'key': 'resources_start_steps', 'page': PAGE, 'label': 'Start a team: steps', 'type': 'list',
     'hint': 'Three short steps, in order. They follow the <em>FIRST</em> Robotics Competition get started page.',
     'schema': [{'name': 'title', 'label': 'Step', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'html'}],
     'value': [
         {'title': 'Sign in', 'text': 'Use or create a <em>FIRST</em> account.'},
         {'title': 'Create a team', 'text': 'Under My Teams, choose Create a New Team.'},
         {'title': 'Register', 'text': 'Use the <em>FIRST</em> Storefront.'},
     ]},
    ('resources_start_button', PAGE, 'Start a team: button text', 'html', 'Read the <em>FIRST</em> guide'),
    ('resources_start_url', PAGE, 'Start a team: button link', 'url',
     'https://www.firstinspires.org/programs/frc/get-started'),
    ('resources_join_title', PAGE, 'Join a team: heading', 'text', 'Want to join a team?'),
    # What a student can do comes first; the fact that explains it follows (quality pass, 2026-11-29).
    ('resources_join_text', PAGE, 'Join a team: one or two sentences', 'html',
     'Search by location, then contact a team directly. <em>FIRST</em> does not match students to teams.'),
    ('resources_join_button', PAGE, 'Join a team: button text', 'text', 'Find teams'),
    ('resources_join_url', PAGE, 'Join a team: button link', 'url', 'https://www.firstinspires.org/team-event-search'),
    ('resources_costs_title', PAGE, 'Registration costs: heading (optional)', 'text', 'Team Registration Fees',
     'Says what the dollar figures on the tiles are. Leave blank to hide the heading.'),
    {'key': 'resources_costs', 'page': PAGE, 'label': 'Registration costs: tiles', 'type': 'list',
     'hint': 'One tile per program, per team, per season. Update every summer and change the "as of" date each time.',
     'schema': [{'name': 'number', 'label': 'Cost (for example $350)', 'type': 'text'},
                {'name': 'label', 'label': 'Program', 'type': 'html'},
                {'name': 'note', 'label': 'Short note (optional)', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (date text, shown under the tile)', 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source (staff only: where this figure comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}],
     'value': [
         {'number': '$6,500', 'label': '<em>FIRST</em> Robotics Competition', 'note': '', 'as_of': 'November 11, 2026',
          'source': 'Official cost and registration page, 2026 to 2027 price list. The fee includes one Regional Event or '
                    'two District Events.'},
         {'number': '$350', 'label': '<em>FIRST</em> Tech Challenge', 'note': '', 'as_of': 'November 11, 2026',
          'source': 'Official cost and registration page, 2026 to 2027 price list. Event participation is not included.'},
         {'number': '$285', 'label': '<em>FIRST</em> LEGO League Challenge', 'note': '', 'as_of': 'November 11, 2026',
          'source': 'Official cost and registration page, 2026 to 2027 price list. Up to 10 students. Event participation '
                    'is not included.'},
         {'number': '$150', 'label': '<em>FIRST</em> LEGO League Explore', 'note': '', 'as_of': 'November 11, 2026',
          'source': 'Official cost and registration page, 2026 to 2027 price list. Up to 6 students. Event participation '
                    'is not included.'},
     ]},
    ('resources_costs_note', PAGE, 'Registration costs: note under the tiles', 'text',
     'Per team, per season, 2026 to 2027. Parts, travel, and extra events cost more.'),
    ('resources_costs_source_label', PAGE, 'Registration costs: source link text', 'html',
     'Source: <em>FIRST</em> cost and registration'),
    ('resources_costs_source_url', PAGE, 'Registration costs: source link', 'url',
     'https://www.firstinspires.org/programs/cost-and-registration'),

    # ------------------------------------------------------------------ D4: team grants (a proposal; hidden until the Board approves)
    ('grants_show', PAGE, 'Publish the team grants proposal', 'toggle', 'off',
     'Off until the Board approves the program and funding is adequate. Signed-in staff see a preview on the Resources '
     'page. The Board sets the pool and the per-team limit by resolution before a round opens, so this page shows no '
     'dollar amounts.'),
    ('resources_grants_chip', PAGE, 'Team grants: label on the proposal chip', 'text',
     'Proposed, pending Board approval'),
    ('resources_grants_title', PAGE, 'Team grants: heading', 'text', 'Team Grants'),
    ('resources_grants_text', PAGE, 'Team grants: what is proposed', 'textarea',
     'WRRF proposes small grants for student robotics teams in the Western region, if funding is adequate. The Board '
     'sets the pool and the per-team limit before each round opens.',
     'Two sentences at most. Keep the words "proposes" and "if funding is adequate" until the Board approves.'),
    ('resources_grants_who_title', PAGE, 'Team grants: heading for who can apply', 'text', 'Who can apply'),
    {'key': 'resources_grants_who', 'page': PAGE, 'label': 'Team grants: who can apply', 'type': 'list',
     'hint': 'From the Team Grant Guidelines, section 2.',
     'schema': [{'name': 'text', 'label': 'Line', 'type': 'text'}],
     'value': [
         {'text': 'FRC, FTC, VEX, and similar student teams'},
         {'text': 'School, community, and independent teams'},
         {'text': 'New and rebuilding teams, which we encourage'},
     ]},
    ('resources_grants_priority', PAGE, 'Team grants: who gets priority', 'text',
     'Priority goes to teams with little sponsorship and teams serving underrepresented students.'),
    ('resources_grants_funds_title', PAGE, 'Team grants: heading for what is funded', 'text', 'What a grant can fund'),
    {'key': 'resources_grants_funds', 'page': PAGE, 'label': 'Team grants: what a grant can fund', 'type': 'list',
     'hint': 'From the Team Grant Guidelines, section 3.',
     'schema': [{'name': 'text', 'label': 'Line', 'type': 'text'}],
     'value': [
         {'text': 'Registration and event fees'},
         {'text': 'Parts, materials, and tools'},
         {'text': 'Safety equipment'},
         {'text': 'Software or electronics needed to compete'},
     ]},
    ('resources_grants_not', PAGE, 'Team grants: what is not funded', 'text',
     'Not funded: stipends, lodging, travel outside the region, food, and team apparel.'),
    ('resources_grants_facts_title', PAGE, 'Team grants: heading for the pool, limit, and dates', 'text',
     'What the Board decides', 'The third card. Leave blank to show the card without a heading.'),
    {'key': 'resources_grants_facts', 'page': PAGE, 'label': 'Team grants: pool, limit, and dates (placeholders)',
     'type': 'list',
     'hint': 'Placeholders until the Board sets them by resolution. Replace the value, never invent an amount.',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'},
                {'name': 'value', 'label': 'Value', 'type': 'text'}],
     'value': [
         {'term': 'Pool', 'value': 'To be set by the Board'},
         {'term': 'Limit per Team', 'value': 'To be set by the Board'},
         {'term': 'Round Dates', 'value': 'To be announced'},
     ]},
    ('resources_grants_button', PAGE, 'Team grants: button text', 'text', 'Ask about grants'),
    ('contact_grants_email', 'Global', 'Team grants email: proposed address (not live yet)', 'text', 'grants@wrrf.org',
     'A proposal. Until WRRF addresses are live, the button leads to the Contact form.'),
    ('resources_preview_note', PAGE, 'Hidden sections: note staff see above a hidden section (never shown to visitors)',
     'text', 'Preview for staff: visitors do not see this section until it is published in Website Content.'),

    # ------------------------------------------------------------------ closing band
    ('resources_help_toggle', PAGE, 'Show the closing "need something else" band', 'toggle', 'on'),
    ('resources_help_title', PAGE, 'Closing band: heading', 'text', 'Need something else?'),
    ('resources_help_text', PAGE, 'Closing band: one line', 'text', ''),
    ('resources_help_button', PAGE, 'Closing band: button text', 'text', 'Tell us'),
    ('resources_help_button_url', PAGE, 'Closing band: button link', 'url', '/contact'),

    # ------------------------------------------------------------------ Document Library page
    ('documents_crumb_resources', PAGE, 'Document Library breadcrumb: Resources', 'text', 'Resources'),
    ('documents_eyebrow', PAGE, 'Document Library head: small label', 'text', '',
     'Optional. Leave blank: the breadcrumb right above the heading already reads Home, Resources, Document Library.'),
    ('documents_title', PAGE, 'Document Library head: heading', 'text', 'Document Library'),
    ('documents_summary', PAGE, 'Document Library head: one-line summary', 'text',
     'Policies, forms, and event files that WRRF publishes for everyone.'),
    ('documents_staff_note', PAGE, 'Document Library head: note shown to signed-in staff', 'text',
     'You are signed in, so staff-only files appear too and are marked.'),
    ('documents_hero_image', PAGE, 'Document Library head: picture', 'image', '',
     'Shown beside the heading. Leave empty to show the brand illustration.'),
    ('documents_hero_image_alt', PAGE, 'Document Library head: picture description (alt text)', 'text', ''),
    ('documents_stat_files', PAGE, 'Head figures: label for the file count', 'text', 'Files'),
    ('documents_stat_folders', PAGE, 'Head figures: label for the folder count', 'text', 'Folders'),
    ('documents_stat_file', PAGE, 'Head figures: label for one file', 'text', 'File'),
    ('documents_stat_folder', PAGE, 'Head figures: label for one folder', 'text', 'Folder'),
    ('documents_stat_updated', PAGE, 'Head figures: label for the latest date', 'text', 'Latest file'),
    ('documents_filter_label', PAGE, 'Filter box: label', 'text', 'Filter documents'),
    ('documents_filter_placeholder', PAGE, 'Filter box: placeholder', 'text', 'Search by title or topic'),
    ('documents_folders_label', PAGE, 'Folder buttons: name for screen readers', 'text', 'Folder'),
    ('documents_all_folders', PAGE, 'Folder buttons: the "show everything" button', 'text', 'All folders'),
    ('documents_types_label', PAGE, 'File type buttons: name for screen readers', 'text', 'File type'),
    ('documents_all_types', PAGE, 'File type buttons: the "show everything" button', 'text', 'All types'),
    ('documents_count_text', PAGE, 'Result count', 'text', 'Showing {shown} of {total}',
     'Keep {shown} and {total}; they are replaced by numbers.'),
    ('documents_filter_empty', PAGE, 'Message when nothing matches', 'text',
     'Try fewer words, or pick All folders to see every document.'),
    ('documents_other_folder', PAGE, 'Name of the folder for files with no folder', 'text', 'Other documents'),
    ('documents_kind_pdf', PAGE, 'File type button: PDF files', 'text', 'PDF'),
    ('documents_kind_doc', PAGE, 'File type button: text documents', 'text', 'Documents'),
    ('documents_kind_sheet', PAGE, 'File type button: spreadsheets', 'text', 'Spreadsheets'),
    ('documents_kind_slides', PAGE, 'File type button: slides', 'text', 'Slides'),
    ('documents_kind_image', PAGE, 'File type button: images', 'text', 'Images'),
    ('documents_kind_other', PAGE, 'File type button: other files', 'text', 'Other'),
    ('documents_download', PAGE, 'Download button: the word in its tooltip', 'text', 'Download',
     'Each row ends in a small download icon. This word is its tooltip, and screen readers hear it with the title '
     'of the file.'),
    ('documents_status_draft_short', PAGE, 'Document status: short chip on a draft under the drafts heading', 'text',
     'Draft',
     'Used only under the heading that already reads Drafts for Board Adoption, so the same words are not repeated '
     'on every row. Every draft keeps a chip. Leave blank to show the full chip there too.'),
    ('documents_staff_chip', PAGE, 'Label on a staff-only file', 'text', 'Staff only'),
    ('documents_updated_prefix', PAGE, 'Date label: word before the date', 'text', 'Updated'),
    ('documents_preview_note', PAGE, 'Document Library: note staff see while no file is public (never shown to visitors)',
     'text', 'Preview for staff: visitors cannot open this page, and no menu or link points to it, until one document is public.'),
    ('documents_empty_title', PAGE, 'Empty library (staff preview): heading', 'text', 'No public documents yet'),
    ('documents_empty_text', PAGE, 'Empty library (staff preview): one line', 'text',
     'Visitors see this page once one file is public. Until then it is hidden everywhere.'),
    {'key': 'documents_empty_steps', 'page': PAGE, 'label': 'Empty library (staff preview): steps', 'type': 'list',
     'hint': 'Three short steps that tell staff how to publish the first document.',
     'schema': [{'name': 'title', 'label': 'Step', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'html'}],
     'value': [
         {'title': 'Upload a file', 'text': 'Use Staff, Documents. Link to <em>FIRST</em> files instead of uploading them.'},
         {'title': 'Make it public', 'text': 'Set Who can see it to Public.'},
         {'title': 'Done', 'text': 'The page, its menu link, and its search result appear.'},
     ]},
    ('documents_empty_button', PAGE, 'Empty library (staff preview): button text', 'text', 'Upload a document'),
    ('documents_empty_button_url', PAGE, 'Empty library (staff preview): button link', 'url', '/staff/documents#upload'),
    ('documents_manage_label', PAGE, 'Staff shortcut: button text', 'text', 'Manage documents'),
    ('documents_missing_toggle', PAGE, 'Show the "cannot find a file" strip', 'toggle', 'on'),
    ('documents_missing_title', PAGE, 'Cannot find a file: heading', 'text', 'Looking for another file?'),
    ('documents_missing_text', PAGE, 'Cannot find a file: one line', 'text',
     'Ask us. We can point you to the right place.'),
    ('documents_missing_button', PAGE, 'Cannot find a file: button text', 'text', 'Contact WRRF'),
    ('documents_missing_button_url', PAGE, 'Cannot find a file: button link', 'url', '/contact'),

    # ------------------------------------------------------------------ plain page (errors fall back to it)
    ('simple_home_button', 'Search and errors', 'Plain page: home button text', 'text', 'Go to the home page'),
    ('simple_search_button', 'Search and errors', 'Plain page: search button text', 'text', 'Search the site'),
]

def _programs_with_note(note: str) -> list[dict]:
    """The default program cards with another note on the first card (the retired wording, for SUPERSEDED)."""
    rows = [dict(r) for b in BLOCKS if isinstance(b, dict) and b.get('key') == 'resources_programs' for r in b['value']]
    rows[0]['note'] = note
    return rows


SUPERSEDED = {
    # Final quality pass (2026-11-29): the same facts, said as what a visitor can do or gets.
    'resources_programs': [_programs_with_note('The 2026 to 2027 season is its last.')],
    'resources_join_text': ['<em>FIRST</em> does not match students to teams. Search by location, then contact one.'],
    'documents_first_note': ['We link to <em>FIRST</em> documents and never host them.'],
    'resources_filter_empty': ['Nothing matches. Try fewer words or pick All.'],
    'documents_filter_empty': ['No documents match. Try fewer words or pick All folders.'],
    'documents_missing_title': ['Cannot find a file?'],
    # The small label over the Document Library heading read "Resources", the same word the breadcrumb one line above
    # it already shows (owner decision 3, November 2026: simplify to reduce redundancy). Blank by default now, like
    # the label on the Resources page itself.
    'documents_eyebrow': ['Resources'],
    'resources_summary': ['Guides, rules, and links for <em>FIRST</em>&reg; Robotics Competition teams and the mentors who back them.'],
    'resources_help_title': ['Missing something your team needs?'],
    'resources_costs_note': ['Per team, per season, 2026 to 2027. Events beyond those included, parts, and travel cost more.'],
    # The cost tiles had no heading (visual pass, November 2026): nothing said what the dollar figures were until the
    # small note under the last tile. A row saved while the heading was still blank follows the new default.
    'resources_costs_title': [''],
    # The staff upload note told staff to add the registered mark on first use and carried none itself (staff visual
    # pass, finding SB-25): the first mention in the note now has the mark.
    'documents_staff_upload_hint': ['Do not upload <em>FIRST</em> manuals, forms, or logos. Link to them instead. Write '
                                    '<em>FIRST</em> in italics, with the registered mark on first use on a page.'],
}
