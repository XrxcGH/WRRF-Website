"""Core and legacy content blocks, ported from the Node app's src/content/core.js (same keys).

Each row: (key, page group, label, type, default value[, hint]).
"""

BLOCKS = [
    ('home_hero_title', 'Home', 'Hero heading', 'text', 'Building the Future Together'),
    ('home_hero_text', 'Home', 'Hero subtitle', 'html',
     'The <em>Western Region Robotics Forum</em> connects students, mentors, and educators to elevate competitive robotics across California and the West.'),
    ('home_intro_html', 'Home', 'Who We Are intro', 'html',
     '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California nonprofit corporation with IRS 501(c)(3) status.</p>'
     '<p>Our goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K-16 students. We do that by hosting <span class="highlight-purple">off-season robotics competitions</span>, running <span class="highlight-purple">educational conferences and workshops</span>, and connecting teams with the mentors, resources, and corporate partners they need to thrive.</p>'
     '<p>Though we are based in the San Francisco Bay Area, we support activities across the entire state of California.</p>'),

    ('calgames_announcement', 'CalGames', 'Event status callout', 'html',
     'CalGames 2026 was held <strong>October 16 to 18, 2026 at Woodside High School</strong> in Woodside, California. Thank you to every team, volunteer and sponsor who took part. <strong>CalGames 2027</strong> dates, venue and team registration will be announced on this page first.'),
    ('calgames_about', 'CalGames', 'About CalGames', 'html',
     '<p class="lead">CalGames is an annual <em>FIRST</em>&reg; Robotics Competition off-season event in the San Francisco Bay Area, presented by the Western Region Robotics Forum.</p>'
     '<p>Off-season events extend the robotics season well past the four-month build-and-compete window. That extra engagement time solidifies what students learned during the official season, and gives new members a low-pressure first look at competitive robotics right at the start of the school year.</p>'),
    # Fallback only (app/content/calgames.py redefines it). No group link here: a mailing list link comes from the
    # list block maillists alone (app/content/lists.py), so nothing links a group until staff add one.
    ('calgames_registration', 'CalGames', 'Team registration status', 'html',
     '<p><span class="pill pill-muted">Opens with the 2027 announcement</span></p><p>Team registration for CalGames 2027 opens here once the venue and dates are confirmed.</p>'),
    ('calgames_rules', 'CalGames', 'Rules and schedule', 'html',
     '<p>CalGames is played on the most recent <em>FIRST</em> Robotics Competition game, sometimes with modified rules. The rule modifications, the event schedule and the team information packet are published here and in the <a href="/documents">document library</a> before each event.</p>'),
    ('calgames_livestream_url', 'CalGames', 'Livestream link', 'url', '',
     'Leave blank between events. Must start with https://.'),
    ('calgames_results_url', 'CalGames', 'Teams and results link for the current event', 'url', '',
     'For example a The Blue Alliance event page. Leave blank when there is none.'),

    ('conference_intro', 'Conference', 'Conference intro', 'html',
     '<p class="lead">With inspiring presentations, hands-on workshops, social activities, and more, the WRRF Conference brings together middle and high school students and adult mentors from schools and community organizations across the region.</p>'),
    ('conference_announcement', 'Conference', 'Event status callout', 'html',
     'Dates and a venue for the next WRRF Conference will be announced on this page. The Conference runs once or twice a year depending on resources, usually on a weekend, with registration opening several weeks in advance.'),

    ('about_mission', 'About', 'Mission statement', 'html',
     '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California nonprofit corporation with IRS 501(c)(3) status. WRRF\'s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K-16 students in the United States.</p>'),

    ('contact_email', 'Global', 'Primary contact email: proposed address (not live yet)', 'text', 'info@wrrf.org',
     'Shown on the site, including the footer of every page. Contact form messages go to CONTACT_TO on the '
     'server, or here when that is not set. Change it here when the Board settles the address.'),
    ('contact_calgames_email', 'Global', 'CalGames questions email: proposed address (not live yet)', 'text', 'calgames@wrrf.org'),
    ('contact_registration_email', 'Global', 'CalGames team registration email: proposed address (not live yet)', 'text', 'registration@wrrf.org'),
    ('contact_volunteer_email', 'Global', 'Volunteer coordination email: proposed address (not live yet)', 'text', 'volunteers@wrrf.org'),
    ('contact_conference_email', 'Global', 'Conference committee email: proposed address (not live yet)', 'text', 'workshops@wrrf.org'),
    ('contact_address', 'Global', 'Mailing address', 'textarea',
     'Western Region Robotics Forum, Inc.\n2530 Berryessa Road, #134\nSan Jose, CA 95132'),
    ('tax_id', 'Global', 'Tax ID (EIN)', 'text', '57-1167186'),
    ('store_url', 'Store', 'Merch store link', 'url', 'https://www.cafepress.com/shop/wrrf'),
    ('footer_tagline', 'Global', 'Footer tagline: Proposed tagline, not yet approved by the Board', 'text',
     'Empowering Robotics Communities',
     'Shown beside the logo in the footer. Leave blank to hide it until the Board approves a tagline.'),

    # Social media: leave a link blank until WRRF owns and runs that account.
    ('social_facebook_url', 'Social media', 'Facebook Page link', 'url',
     'https://www.facebook.com/WesternRegionRoboticsForum/', 'https://www.facebook.com/... Leave blank to hide.'),
    ('social_instagram_url', 'Social media', 'Instagram profile link', 'url', '', 'https://www.instagram.com/... Leave blank to hide.'),
    ('social_youtube_url', 'Social media', 'YouTube channel link', 'url', '', 'https://www.youtube.com/... Leave blank to hide.'),
    ('social_youtube_feed_id', 'Social media', 'YouTube channel or playlist ID for the recent videos feed', 'text', '',
     'A channel ID starts with UC; a playlist ID with PL.'),
    ('social_linkedin_url', 'Social media', 'LinkedIn page link', 'url', '', 'https://www.linkedin.com/... Leave blank to hide.'),
    ('social_instagram_feed_url', 'Social media', 'Instagram feed widget link', 'url', '',
     'The https link a feed service gives you for an embeddable widget. It is shown in a frame.'),
    ('social_linkedin_feed_url', 'Social media', 'LinkedIn feed widget link', 'url', '',
     'The https link a feed service gives you for an embeddable widget. It is shown in a frame.'),
    ('social_feed_loading', 'Social media', 'Feed loading', 'text', 'click',
     '"click" (visitors choose to load each feed, which the Privacy Policy describes) or "auto".'),

    # ------------------------------------------------------------------ page titles and descriptions
    # Fallbacks for every page. A page module (app/content/<page>.py) may redefine any of these keys.
    ('meta_default_description', 'Global', 'Default page description (search engines and link previews)', 'textarea',
     'Western Region Robotics Forum, a California 501(c)(3) nonprofit supporting STEM education through off-season '
     'robotics competitions, conferences, and workshops.'),
    ('meta_home_title', 'Home', 'Page title', 'text', 'Western Region Robotics Forum'),
    ('meta_home_description', 'Home', 'Page description', 'textarea',
     'Western Region Robotics Forum: STEM education through off-season robotics competitions, conferences, and workshops.'),
    ('meta_calgames_title', 'CalGames', 'Page title', 'text', 'CalGames'),
    ('meta_calgames_description', 'CalGames', 'Page description', 'textarea',
     'CalGames is the off-season robotics competition WRRF presents in the San Francisco Bay Area: event information, '
     'team registration, rules, volunteering and results.'),
    ('meta_calgames_2026_title', 'CalGames', 'CalGames 2026 page title', 'text', 'CalGames 2026'),
    ('meta_calgames_2026_description', 'CalGames', 'CalGames 2026 page description', 'textarea',
     'CalGames 2026 was held October 16 to 18, 2026 at Woodside High School in Woodside, California.'),
    ('meta_calgames_2025_title', 'CalGames', 'CalGames 2025 page title', 'text', 'CalGames 2025'),
    ('meta_calgames_2025_description', 'CalGames', 'CalGames 2025 page description', 'textarea',
     'Recap of CalGames 2025 at Woodside High School.'),
    ('meta_calgames_archive_title', 'CalGames', 'Archive page title', 'text', 'CalGames Archive'),
    ('meta_calgames_archive_description', 'CalGames', 'Archive page description', 'textarea',
     'Every CalGames off-season competition hosted by WRRF since 2008.'),
    ('meta_conference_title', 'Conference', 'Page title', 'text', 'WRRF Conference'),
    ('meta_conference_description', 'Conference', 'Page description', 'textarea',
     'A learning and networking event for middle and high school robotics students and mentors across Northern California.'),
    ('meta_conference_2025_title', 'Conference', '2025 sessions page title', 'text', 'WRRF Conference 2025'),
    ('meta_conference_2025_description', 'Conference', '2025 sessions page description', 'textarea',
     'Session archive for the 2025 WRRF Conference at Notre Dame High School, San Jose.'),
    ('meta_conference_archive_title', 'Conference', 'Past conferences page title', 'text', 'Past Conferences'),
    ('meta_conference_archive_description', 'Conference', 'Past conferences page description', 'textarea',
     'An archive of past WRRF Conferences and Workshops.'),
    ('meta_about_title', 'About', 'Page title', 'text', 'About WRRF'),
    ('meta_about_description', 'About', 'Page description', 'textarea',
     'Western Region Robotics Forum (WRRF) is a California 501(c)(3) nonprofit that works to improve STEM education for K-16 students.'),
    ('meta_board_title', 'About', 'Board page title', 'text', 'Board of Directors'),
    ('meta_board_description', 'About', 'Board page description', 'textarea',
     'Meet the volunteer Board of Directors of the Western Region Robotics Forum.'),
    ('meta_interns_title', 'About', 'Interns page title', 'text', 'Interns'),
    ('meta_interns_description', 'About', 'Interns page description', 'textarea',
     'WRRF interns get a real project, a mentor, an event role, and a reference. See how to become one.'),
    ('meta_resources_title', 'Resources', 'Page title', 'text', 'Team Resources'),
    ('meta_resources_description', 'Resources', 'Page description', 'textarea',
     'References, guides, and links for robotics teams.'),
    ('meta_documents_title', 'Resources', 'Document library page title', 'text', 'Document Library'),
    ('meta_documents_description', 'Resources', 'Document library page description', 'textarea',
     'Public documents and resources from the Western Region Robotics Forum.'),
    ('meta_volunteer_title', 'Volunteer', 'Page title', 'text', 'Volunteer'),
    ('meta_volunteer_description', 'Volunteer', 'Page description', 'textarea',
     'Volunteer with WRRF at CalGames, the Conference and year-round.'),
    ('meta_calendar_title', 'Calendar', 'Page title', 'text', 'Calendar'),
    ('meta_calendar_description', 'Calendar', 'Page description', 'textarea',
     'Upcoming and recent WRRF events, including CalGames and the WRRF Conference.'),
    ('meta_merch_title', 'Store', 'Page title', 'text', 'Merch'),
    ('meta_merch_description', 'Store', 'Page description', 'textarea',
     'WRRF and CalGames merchandise. Proceeds support our programs.'),
    ('meta_contact_title', 'Contact', 'Page title', 'text', 'Contact'),
    ('meta_contact_description', 'Contact', 'Page description', 'textarea', 'Get in touch with the Western Region Robotics Forum.'),
    ('meta_privacy_title', 'Privacy', 'Page title', 'text', 'Privacy Policy'),
    ('meta_privacy_description', 'Privacy', 'Page description', 'textarea',
     'What personal information WRRF collects, why, and how to see, change or remove it.'),
    ('meta_search_title', 'Search and errors', 'Search page title', 'text', 'Search'),
    ('meta_search_description', 'Search and errors', 'Search page description', 'textarea', 'Search the WRRF website.'),

    # ------------------------------------------------------------------ forms
    {'key': 'contact_form_topics', 'page': 'Contact', 'label': 'Contact form topics', 'type': 'list',
     'hint': 'The choices in the Topic menu of the contact form.',
     'schema': [{'name': 'label', 'label': 'Topic', 'type': 'text'}],
     'value': [{'label': t} for t in ('CalGames', 'Conference', 'Volunteering', 'Sponsorship', 'Grants', 'Merchandise',
                                      'Website', 'Something else')]},
    {'key': 'volunteer_form_topics', 'page': 'Volunteer', 'label': 'Volunteer sign-up choices', 'type': 'list',
     'hint': 'The choices in the "I would like to help with" menu of the volunteer sign-up form.',
     'schema': [{'name': 'label', 'label': 'Choice', 'type': 'text'}],
     'value': [{'label': t} for t in ('CalGames, event day', 'CalGames, load-in or load-out', 'Conference, event day',
                                      'Conference, planning committee', 'Presenting a Conference session',
                                      'Year-round, wherever needed')]},
    ('contact_success_message', 'Contact', 'Message shown after a form is sent', 'text',
     'Thank you, your message has been sent. We will be in touch soon.'),

    # ------------------------------------------------------------------ search and error pages
    ('search_placeholder', 'Search and errors', 'Search box placeholder', 'text', 'Search WRRF'),
    ('search_intro', 'Search and errors', 'Search page intro (no query yet)', 'text',
     'Search WRRF events, pages, people, and documents.'),
    ('search_no_results', 'Search and errors', 'No results message', 'text',
     'No results. Try fewer words, or a different spelling.'),
    ('search_too_short', 'Search and errors', 'Message for a one-letter search', 'text', 'Type at least two letters.'),
    ('error_400_title', 'Search and errors', 'Bad request: heading', 'text', 'Something was wrong with that request'),
    ('error_400_text', 'Search and errors', 'Bad request: text', 'text', 'The page could not understand what was sent. Go back and try again.'),
    ('error_form_title', 'Search and errors', 'Form not accepted: heading', 'text', 'This form was not sent'),
    ('error_403_title', 'Search and errors', 'Not allowed: heading', 'text', 'This page is for staff with access'),
    ('error_403_text', 'Search and errors', 'Not allowed: text', 'text',
     'Sign in with a staff account that has access, or head back to the home page.',
     'Shown to a visitor who is not signed in and to signed-in staff whose role does not include the page.'),
    ('error_404_title', 'Search and errors', 'Page not found: heading', 'text', 'Page Not Found'),
    ('error_404_text', 'Search and errors', 'Page not found: text', 'text',
     'We could not find that page. It may have moved. Try the search, or start from the home page.'),
    ('error_405_title', 'Search and errors', 'Wrong method: heading', 'text', 'That link works another way'),
    ('error_405_text', 'Search and errors', 'Wrong method: text', 'text', 'Go back and use the button or form on the page.'),
    ('error_413_title', 'Search and errors', 'Too large: heading', 'text', 'That file is too large'),
    ('error_413_text', 'Search and errors', 'Too large: text', 'text',
     'The upload is bigger than the site accepts. Make the file smaller and try again.'),
    ('error_429_title', 'Search and errors', 'Too many requests: heading', 'text', 'Too Many Requests'),
    ('error_429_text', 'Search and errors', 'Too many requests: text', 'text',
     'Too many requests in a short time. Please wait a few minutes and try again.'),
    ('error_500_title', 'Search and errors', 'Server error: heading', 'text', 'Something went wrong'),
    ('error_500_text', 'Search and errors', 'Server error: text', 'text',
     'An unexpected error occurred on our side. Please try again in a moment.'),
]

# Old defaults are matched exactly, including the en dash entity the brand rules now forbid in copy.
_OLD_DASH = '&' + 'ndash;'

# Earlier default values that move to the current default even if a staff save stored them unchanged.
SUPERSEDED = {
    'calgames_announcement': [
        'CalGames 2026 was held <strong>October 16 to 18, 2026 at Woodside High School</strong> in Woodside, California. Thank you to every team, volunteer and sponsor who took part. Dates for CalGames 2027 will be announced here and on <a href="https://calgames.org">calgames.org</a>.',
        'The Western Region Robotics Forum and the CalGames 2026 Planning Committee have announced CalGames 2026, presented by Woodside High School. Team and volunteer registration links will be published once the venue contract is finalized. Subscribe to the <a href="https://groups.google.com/group/wrrf-community?hl=en">WRRF mailing list</a> or watch <a href="https://calgames.org">calgames.org</a> for updates.',
    ],
    'calgames_about': [
        '<p class="lead">CalGames is an annual <em>FIRST</em> Robotics Competition off-season event in the San Francisco Bay Area, presented by the Western Region Robotics Forum.</p>'
        '<p>Off-season events extend the robotics season well past the four-month build-and-compete window. That extra engagement time solidifies what students learned during the official season, and gives new members a low-pressure first look at competitive robotics right at the start of the school year.</p>',
        '<p class="lead">CalGames is an annual <em>FIRST</em> Robotics Competition off-season event in the San Francisco Bay Area, presented by the Western Region Robotics Forum since 2008.</p>'
        '<p>Off-season events extend the robotics season well past the four-month build-and-compete window. That extra engagement time solidifies what students learned during the official season, and gives new members a low-pressure first look at competitive robotics right at the start of the school year.</p>',
    ],
    'calgames_registration': [
        '<p><span class="pill pill-muted">Opens with the 2027 announcement</span></p><p>Team registration for CalGames 2027 opens here once the venue and dates are confirmed. CalGames has historically capped its field, so join the WRRF community group to hear about it first.</p>',
    ],
    'conference_intro': [
        '<p class="lead">With inspiring presentations, hands-on workshops, social activities, and more, the WRRF Conference brings together over 200 middle and high school students and adult mentors from over 30 different schools and community organizations each year.</p>',
    ],
    'conference_announcement': [
        'Thank you to everyone who joined us for the 2025 Conference on September 7 at Notre Dame High School in San Jose. Dates and a venue for the next Conference will be announced on this page. The Conference runs once or twice a year depending on resources, usually on a weekend, with registration opening several weeks in advance.',
    ],
    'home_intro_html': [
        '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California nonprofit corporation with IRS 501(c)(3) status.</p><p>Our goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K' + _OLD_DASH + '16 students. We do that by hosting <span class="highlight-purple">off-season robotics competitions</span>, running <span class="highlight-purple">educational conferences and workshops</span>, and connecting teams with the mentors, resources, and corporate partners they need to thrive.</p><p>Though we are based in the San Francisco Bay Area, we support activities across the entire state of California.</p>',
    ],
    'about_mission': [
        '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California Nonprofit Corporation with IRS 501(c)(3) status. WRRF&rsquo;s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K' + _OLD_DASH + '16 students in the United States.</p>',
        '<p class="lead">Western Region Robotics Forum, Inc. (WRRF) was formed in 2003 as a California Nonprofit Corporation with IRS 501(c)(3) status. WRRF&rsquo;s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K-16 students in the United States.</p>',
    ],
    'contact_address': [
        'Western Region Robotics Forum, Inc.<br>2530 Berryessa Road, #134<br>San Jose, CA 95132',
    ],
    'store_url': ['http://www.cafepress.com/wrrf'],
    # Owner decision: role addresses are single words at wrrf.org, so the two-word general address moves on.
    'contact_email': ['wrrf.info@wrrf.org'],
    # Final quality pass: the Interns description is true with or without a roster; the error pages lead with the next
    # step; the 404 text no longer dates itself ("when the site was rebuilt").
    'meta_interns_description': ['Meet the interns who help WRRF run its events and programs.'],
    'error_403_title': ['You cannot open this page'],
    'error_403_text': ['This page or action is not available to you.'],
    'error_404_text': ['We could not find that page. It may have moved when the site was rebuilt. Try the search, or start from the home page.'],
    'error_405_title': ['That action is not available here'],
    'error_405_text': ['This address does not accept that kind of request.'],
}
