"""Old defaults retired by the copy standards pass (owner COPY STANDARDS, 2026-11-11; checker: app/copycheck.py).

This module defines no blocks. Its SUPERSEDED table lists the exact defaults that the pass replaced (serial commas,
straight apostrophes, American spelling, Title Case for names and menu labels, and so on). A database row that never
changed moves to the new default at boot anyway; this table also moves a row whose stored value is still exactly one
of these old defaults although a staff save marked it edited. Rows staff actually reworded keep their words.
List values are stored as JSON text, exactly as the content table holds them.
"""

SUPERSEDED = {
    'home_volunteer_roles': [
        '[{"icon": "field", "label": "Field reset"}, {"icon": "clipboard", "label": "Scorekeeping"}, {"icon": "mic", "label": "Session hosting"}, {"icon": "route", "label": "Load-in"}]',
    ],
    'about_conduct_rules': [
        '[{"title": "Gracious Professionalism", "text": "Treat everyone with courtesy and respect."}, {"title": "Respect between students and adults", "text": "It runs both ways."}, {"title": "Team volunteer commitments", "text": "See the Volunteer page.", "url": "/volunteer"}]',
    ],
    'about_do_cards': [
        '[{"icon": "trophy", "title": "Off-season competitions", "text": "CalGames keeps teams building after the season.", "url": "/calgames", "link_label": "See CalGames"}, {"icon": "presentation", "title": "Conferences and workshops", "text": "Workshops on technical and team skills.", "url": "/conference", "link_label": "See the Conference"}, {"icon": "handshake", "title": "Community connections", "text": "We help schools pick programs and teams find grants.", "url": "/resources", "link_label": "See resources"}]',
    ],
    'about_legal_facts': [
        '[{"term": "Legal name", "text": "Western Region Robotics Forum, Inc."}, {"term": "Organized as", "text": "California nonprofit public benefit corporation"}, {"term": "Incorporated", "text": "June 2, 2003"}, {"term": "Federal status", "text": "IRS 501(c)(3) public charity"}, {"term": "EIN", "text": "{ein}"}]',
    ],
    'about_mission': [
        'WRRF\u2019s goal is to contribute in a meaningful way to the improvement of science, technology, engineering, and mathematics (STEM) education for K-16 students in the United States.',
    ],
    'about_people_title': [
        'The volunteers behind WRRF',
    ],
    'about_reach_facts': [
        '[{"term": "Home base", "text": "San Francisco Bay Area"}]',
    ],
    'about_stats_title': [
        'WRRF in numbers',
    ],
    'about_subnav': [
        '[{"label": "Mission and story", "url": "/about"}, {"label": "Board", "url": "/board"}, {"label": "Interns", "url": "/interns"}, {"label": "Policies and filings", "url": "/about#policies"}]',
    ],
    'board_list_title': [
        'Directors and officers',
    ],
    'calendar_feed_name': [
        'WRRF events',
    ],
    'calendar_list_title': [
        'Upcoming and past events',
    ],
    'calendar_year_title': [
        'The next twelve months',
    ],
    'calgames_archive_h_awards': [
        'Team awards',
    ],
    'calgames_archive_h_finalists': [
        'Finalist alliance',
    ],
    'calgames_archive_h_more': [
        'Results elsewhere',
    ],
    'calgames_archive_h_winners': [
        'Winning alliance',
    ],
    'calgames_archive_h_years': [
        'CalGames year by year',
    ],
    'calgames_archive_l_format': [
        'Playoff format',
    ],
    'calgames_archive_leaders_title': [
        'Most CalGames wins',
    ],
    'calgames_archive_title': [
        'CalGames archive',
    ],
    'calgames_glance_title': [
        'The weekend in numbers',
    ],
    'calgames_history_title': [
        'Every CalGames on record',
    ],
    'calgames_notice_title': [
        'An off-season event',
    ],
    'calgames_recap_alliances_title': [
        'Playoff results',
    ],
    'calgames_recap_facts_title': [
        'The weekend',
    ],
    'calgames_recap_photos_title': [
        'From the field',
    ],
    'calgames_recap_results_title': [
        'Teams, matches, and awards',
    ],
    'collateral_codes': [
        '[{"label": "Volunteer sign-up", "path": "/volunteer#signup"}, {"label": "CalGames", "path": "/calgames"}, {"label": "Workshop Series", "path": "/conference"}, {"label": "Event calendar", "path": "/calendar"}, {"label": "Sponsor WRRF", "path": "/contact/sponsor"}, {"label": "Contact", "path": "/contact"}]',
    ],
    'conference_2025_committee_title': [
        'The 2025 planning committee',
    ],
    'conference_2025_facts': [
        '[{"term": "Date", "detail": "Sunday, September 7, 2025"}, {"term": "Venue", "detail": "Notre Dame High School, San Jose"}, {"term": "Check-in", "detail": "Manley Hall, 596 South Second Street"}, {"term": "Admission", "detail": "$5 per person, volunteers free"}]',
    ],
    'conference_2025_gallery_title': [
        'From the day',
    ],
    'conference_2025_partner_title': [
        'Community partner',
    ],
    'conference_2025_schedule': [
        '[{"time": "8:20 to 8:50 a.m.", "title": "Check-in", "meta": "Registration and social"}, {"time": "8:50 to 9 a.m.", "title": "Opening", "meta": "Opening information"}, {"time": "9:10 to 10:40 a.m.", "title": "Session 1", "meta": ""}, {"time": "10:50 to 11:50 a.m.", "title": "Session 2", "meta": ""}, {"time": "11:50 a.m. to 12:30 p.m.", "title": "Lunch", "meta": "Districts and AB 506 Q&A"}, {"time": "12:30 to 1:30 p.m.", "title": "Session 3", "meta": ""}, {"time": "1:40 to 2:40 p.m.", "title": "Session 4", "meta": ""}, {"time": "2:50 to 3:50 p.m.", "title": "Session 5", "meta": ""}, {"time": "4 to 5 p.m.", "title": "Session 6", "meta": ""}, {"time": "5 to 5:15 p.m.", "title": "Closing", "meta": ""}]',
    ],
    'conference_2025_sessions_title': [
        'Every session',
    ],
    'conference_archive_cancelled_label': [
        'Cancelled',
    ],
    'conference_archive_on_record': [
        'Sessions on record',
    ],
    'conference_archive_timeline_title': [
        'Conference years',
    ],
    'conference_intro': [
        '<p>The WRRF Conference grew out of WRRF\u2019s Workshops. Students, mentors, and partners lead sessions on engineering, strategy, teams, and outreach. No paid speakers, no vendor pitches.</p>',
    ],
    'conference_over_days_title': [
        'The three days',
    ],
    'conference_status_title': [
        'Next workshop day',
    ],
    'contact_address_title': [
        'Mailing address',
    ],
    'contact_facts': [
        '[{"term": "Replies", "text": "We aim to answer within 3 business days."}, {"term": "Who answers", "text": "Volunteers. WRRF has no paid staff."}]',
    ],
    'contact_form_topics': [
        '[{"label": "General question", "key": "general", "icon": "question", "note": "Anything about WRRF. We pass it to the right volunteer.", "email": "", "feature_key": ""}, {"label": "CalGames", "key": "calgames", "icon": "trophy", "note": "The next CalGames, the rules, the schedule and the team packet.", "email": "", "feature_key": ""}, {"label": "Team registration", "key": "registration", "icon": "ticket", "note": "Registration status, the waitlist and payment.", "email": "", "feature_key": ""}, {"label": "Conference", "key": "conference", "icon": "presentation", "note": "Session proposals, venue offers and registration changes.", "email": "", "feature_key": ""}, {"label": "Volunteering", "key": "volunteer", "icon": "hand-heart", "note": "Roles, shifts, ages and company team days.", "email": "", "feature_key": ""}, {"label": "Sponsorship", "key": "sponsor", "icon": "handshake", "note": "Sponsorship, donations, in-kind gifts and matching gifts.", "email": "", "feature_key": ""}, {"label": "Media and press", "key": "press", "icon": "newspaper", "note": "Press questions, photo requests and logo requests.", "email": "", "feature_key": ""}, {"label": "Media or photo removal", "key": "photos", "icon": "image", "note": "Tell us which photo or video, and the page or channel where you saw it.", "email": "", "feature_key": ""}, {"label": "Language help", "key": "language", "icon": "globe", "note": "Name the language and the page or form you need help with.", "email": "", "feature_key": ""}, {"label": "Accessibility or accommodation", "key": "accessibility", "icon": "accessibility", "note": "A barrier on this site, or what you need to take part in an event.", "email": "", "feature_key": ""}, {"label": "Records request", "key": "records", "icon": "document", "note": "Name the record and the years you need.", "email": "", "feature_key": "financials_open"}]',
    ],
    'contact_press_title': [
        'Media and press',
    ],
    'custom_page_more_title': [
        'More from WRRF',
    ],
    'donate_tax_facts': [
        '[{"term": "Legal name", "text": "Western Region Robotics Forum, Inc."}, {"term": "Tax status", "text": "501(c)(3) public charity, EIN {ein}"}]',
    ],
    'error_404_title': [
        'Page not found',
    ],
    'error_429_title': [
        'Too many requests',
    ],
    'faq_items': [
        '[{"question": "Do I need robotics experience?", "answer": "<p>No. Most roles need none. You get a role card and a short briefing, then work beside someone who has done the job before.</p>", "topics": "volunteer", "show": "on", "source": "Volunteer Plan, check-in and certification rungs (L0 to L3)"}, {"question": "How old do I need to be?", "answer": "<p><em>FIRST</em> sets the minimum age for each volunteer role, and WRRF follows those standards. Your role card shows yours. The event Volunteer Coordinator can grant an exception.</p>", "topics": "volunteer", "show": "on", "source": "Owner decision, 2026-11-11 (minimum ages follow the robotics program standards)"}, {"question": "What is AB 506?", "answer": "<p>AB 506 is a California law that sets child-safety requirements for youth organizations. All WRRF volunteers follow it. Most adults already complete it for <em>FIRST</em>, so WRRF does not cover expenses or training for it.</p>", "topics": "volunteer", "show": "on", "source": "Owner decision, 2026-11-11 (AB 506 wording)"}, {"question": "Can I volunteer without a team?", "answer": "<p>Yes. A student with no team is welcome to sign up.</p>", "topics": "volunteer", "show": "on", "source": "Student Volunteer Program, section 3 (no team affiliation required); verified 2026-11-11"}, {"question": "Where is help needed most?", "answer": "<p>At CalGames, the Thursday field build and the Sunday evening load-out are the shifts we most often struggle to staff.</p>", "topics": "volunteer", "show": "on", "source": "CalGames 2026 Volunteer Plan, shift coverage notes; confirm against the next event plan"}, {"question": "Can my company send a group?", "answer": "<p>Yes. A company team can staff an area of CalGames for one day. Adult volunteer roles are for ages 18 and over, and we can provide hours for employer volunteer grant programs.</p>", "topics": "volunteer", "show": "on", "source": "Volunteer With WRRF, Company Teams fact sheet; Volunteer Coordinator to confirm"}, {"question": "Can I get a reference?", "answer": "<p>Yes. Ask for a reference letter, and we write it from your logged shifts.</p>", "topics": "volunteer", "show": "on", "source": "Volunteer Policy section 6 and Student Volunteer Program section 1 (draft for Board adoption)"}, {"question": "Is CalGames free to watch?", "answer": "<p>Yes, in person and online. Costs and the live stream are listed under <a href=\\"/calgames#watch\\" rel=\\"noopener noreferrer\\">Coming to watch</a>.</p>", "topics": "calgames", "show": "on", "source": "Owner decision, 2026-11-11 (free for spectators and online)"}, {"question": "Does my robot need a full inspection?", "answer": "<p>No. CalGames uses a streamlined inspection. Its 2027 status is under <a href=\\"/calgames#expect\\" rel=\\"noopener noreferrer\\">What to expect in 2027</a>.</p>", "topics": "calgames", "show": "on", "source": "CalGames 2026 Team Information Packet, section 6 (CG2); owner decision on 2027 expectations"}, {"question": "Which game do teams play?", "answer": "<p>The most recent <em>FIRST</em> Robotics Competition game, with a few CalGames rule changes. See <a href=\\"/calgames#rules\\" rel=\\"noopener noreferrer\\">Rules and Schedule</a>.</p>", "topics": "calgames", "show": "on", "source": "CalGames 2026 Team Information Packet, section 2"}, {"question": "Do eliminated teams keep playing?", "answer": "<p>At CalGames 2026, yes: Mentor Matches and Human Player Matches kept them playing. Their return in 2027 is to be confirmed; see <a href=\\"/calgames#expect\\" rel=\\"noopener noreferrer\\">What to expect in 2027</a>.</p>", "topics": "calgames", "show": "on", "source": "CalGames 2026 Team Information Packet, section 11; owner decision on 2027 expectations"}, {"question": "Does the Workshop Series replace the Conference?", "answer": "<p>For 2026, yes. The WRRF Conference name and the 2025 archive stay on this site.</p>", "topics": "conference", "show": "on", "source": "Owner decisions, 2026-11-11 (Workshop Series 2026)"}, {"question": "Is admission free?", "answer": "<p>Admission is planned to be free. Details are to be confirmed.</p>", "topics": "conference", "show": "on", "source": "Owner decisions, 2026-11-11 (free admission is planned, not confirmed)"}, {"question": "Who can lead a workshop?", "answer": "<p>Students, mentors, and partners lead sessions. Choose Workshop Instructor on the sign-up form, and check each day\u2019s proposal deadline.</p>", "topics": "conference", "show": "on", "source": "Owner decisions, 2026-11-11 (one form for volunteers and presenters)"}, {"question": "Are there paid speakers or sales pitches?", "answer": "<p>No. Community members teach every session. There are no paid speakers and no vendor pitches.</p>", "topics": "conference", "show": "on", "source": "WRRF Conference overview text"}]',
    ],
    'faq_title': [
        'Quick answers',
    ],
    'home_about_title': [
        'A nonprofit run by volunteers',
    ],
    'home_calendar_title': [
        'On the calendar',
    ],
    'home_calgames_title': [
        'A competition weekend each fall',
    ],
    'home_conference_title': [
        'Sessions and workshops for teams',
    ],
    'home_merch_title': [
        'WRRF and CalGames gear',
    ],
    'home_next_title': [
        'Next events',
    ],
    'home_resources_links': [
        '[{"icon": "book", "title": "Team guides", "text": "Running a team", "url": "/resources"}, {"icon": "folder", "title": "Document library", "text": "Bylaws and filings", "url": "/documents"}, {"icon": "clipboard", "title": "CalGames rules", "text": "Team packet", "url": "/calgames#rules"}, {"icon": "video", "title": "Conference sessions", "text": "2025 program", "url": "/conference/2025"}]',
    ],
    'home_sponsors_title': [
        'Sponsors and partners',
    ],
    'interns_list_title': [
        'Current interns',
    ],
    'interns_perks': [
        '[{"icon": "puzzle", "title": "A real project", "text": "Work WRRF wants and would not otherwise have.", "url": "", "link_label": ""}, {"icon": "team", "title": "A mentor", "text": "An adult who meets with you every week.", "url": "", "link_label": ""}, {"icon": "flag-checkered", "title": "An event role", "text": "A crewed role at CalGames or the Conference.", "url": "", "link_label": ""}, {"icon": "award", "title": "A reference", "text": "A letter that says what you did.", "url": "", "link_label": ""}]',
    ],
    'layout_event_cancelled': [
        'Cancelled',
    ],
    'layout_nav': [
        '[{"label": "Home", "url": "/", "sub": "off", "section": "home", "note": "", "divider": "off"}, {"label": "About", "url": "/about", "sub": "off", "section": "about", "note": "", "divider": "off"}, {"label": "Mission and story", "url": "/about", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Board of Directors", "url": "/board", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Interns", "url": "/interns", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Safety and Reporting", "url": "/safety", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "CalGames", "url": "/calgames", "sub": "off", "section": "calgames", "note": "", "divider": "off"}, {"label": "Overview", "url": "/calgames", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "CalGames 2026", "url": "/calgames/2026", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "CalGames 2025", "url": "/calgames/2025", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Archive since 2008", "url": "/calgames/archive", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Rules and team packet", "url": "/calgames#rules", "sub": "on", "section": "", "note": "", "divider": "on"}, {"label": "Team registration", "url": "/calgames#registration", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Conference", "url": "/conference", "sub": "off", "section": "conference", "note": "", "divider": "off"}, {"label": "Workshop Series 2026", "url": "/conference", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Call for presenters", "url": "/conference#present", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "2025 sessions", "url": "/conference/2025", "sub": "on", "section": "", "note": "", "divider": "on"}, {"label": "Past conferences", "url": "/conference/archive", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Resources", "url": "/resources", "sub": "off", "section": "resources", "note": "", "divider": "off"}, {"label": "Guides and links", "url": "/resources", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Document library", "url": "/documents", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Volunteer", "url": "/volunteer", "sub": "off", "section": "volunteer", "note": "", "divider": "off"}, {"label": "Calendar", "url": "/calendar", "sub": "off", "section": "calendar", "note": "", "divider": "off"}, {"label": "Merch", "url": "/merch", "sub": "off", "section": "store", "note": "", "divider": "off"}, {"label": "Contact", "url": "/contact", "sub": "off", "section": "contact", "note": "", "divider": "off"}, {"label": "Contact form", "url": "/contact", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Sponsor WRRF", "url": "/contact/sponsor", "sub": "on", "section": "", "note": "", "divider": "off"}, {"label": "Media and press", "url": "/contact#press", "sub": "on", "section": "", "note": "", "divider": "off"}]',
    ],
    'layout_search_hint': [
        'Type two or more letters. Pages, events, people and documents appear as you type.',
    ],
    'layout_search_placeholder': [
        'Try CalGames, volunteer or bylaws',
    ],
    'layout_social_intro': [
        'News, photos and video from CalGames, the WRRF Conference and our programs, all on WRRF accounts.',
    ],
    'layout_staffbar_account': [
        'My account',
    ],
    'layout_staffbar_dashboard': [
        'Staff dashboard',
    ],
    'merch_categories': [
        '[{"title": "Apparel", "text": "T-shirts and hoodies with the WRRF mark.", "art": "tee", "image": "", "image_alt": "", "url": "", "cta": ""}, {"title": "CalGames gear", "text": "Event-year hats and shirts, also sold at the competition.", "art": "cap", "image": "", "image_alt": "", "url": "", "cta": ""}, {"title": "Accessories", "text": "Laptop stickers, mugs, water bottles, and small pit-friendly items.", "art": "bottle", "image": "", "image_alt": "", "url": "", "cta": ""}]',
    ],
    'meta_calgames_archive_title': [
        'CalGames archive',
    ],
    'meta_contact_description': [
        'Contact the Western Region Robotics Forum about CalGames, the Conference, volunteering, sponsorship or press.',
    ],
    'meta_default_description': [
        'Western Region Robotics Forum, a California 501(c)(3) nonprofit supporting STEM education through off-season robotics competitions, conferences and workshops.',
    ],
    'meta_documents_title': [
        'Document library',
    ],
    'meta_resources_description': [
        'References, guides and links for robotics teams.',
    ],
    'meta_resources_title': [
        'Team resources',
    ],
    'privacy_feeds_auto': [
        '<p><strong>Social media feeds.</strong> Our site shows recent posts from WRRF\u2019s own Facebook, YouTube, and other social media accounts. Those feeds are delivered by the social media services themselves, which may set their own cookies and collect information about your visit under their own privacy policies. YouTube videos are shown in YouTube\u2019s privacy-enhanced mode.</p>',
    ],
    'privacy_feeds_click': [
        '<p><strong>Social media feeds.</strong> Our site can show recent posts from WRRF\u2019s own Facebook, YouTube, and other social media accounts. <strong>Nothing loads from those services until you choose \u201cShow recent posts.\u201d</strong> Once you do, the service delivers the feed itself and may set its own cookies and collect information about your visit under its own privacy policy. YouTube videos are shown in YouTube\u2019s privacy-enhanced mode.</p>',
    ],
    'privacy_sections': [
        '[{"slug": "who-we-are", "title": "Who we are", "body": "<p>Western Region Robotics Forum, Inc. (\u201cWRRF,\u201d \u201cwe\u201d) is a California 501(c)(3) nonprofit corporation (federal Employer Identification Number, or EIN, 57-1167186) at 2530 Berryessa Road, #134, San Jose, CA 95132. We run robotics competitions, conferences, training programs, and student internships serving K-16 students.</p><p>This policy covers <strong>wrrf.org, including CalGames (wrrf.org/calgames) and the WRRF Conference (wrrf.org/conference), and our program and event operations.</strong> The calgames.org address forwards to wrrf.org/calgames and collects nothing of its own.</p>"}, {"slug": "what-we-collect", "title": "What we collect", "body": "<p>This website itself collects contact and volunteer messages and basic technical data. The other rows are collected on forms and at events, and are kept in WRRF\u2019s Google Workspace.</p><table><caption class=\\"visually-hidden\\">What WRRF collects, by category</caption><thead><tr><th scope=\\"col\\">Category</th><th scope=\\"col\\">What</th><th scope=\\"col\\">Why</th></tr></thead><tbody><tr><td><strong>Contact form messages</strong></td><td>Name, email, team (optional), topic, subject, message, and anything you choose to include. We also keep the IP address and browser type sent with the message</td><td>To answer you and to block abuse</td></tr><tr><td><strong>Volunteer sign-ups</strong></td><td>On this site: the same fields as the contact form. On shift forms: also phone, role preferences, availability, T-shirt size, and emergency contact</td><td>To schedule and contact you at an event</td></tr><tr><td><strong>Event registrations</strong></td><td>Team number and name, contact person, participant counts, and payment status</td><td>To run the event</td></tr><tr><td><strong>Conference session proposals</strong></td><td>Presenter name, affiliation, contact, and session description</td><td>To review and schedule sessions</td></tr><tr><td><strong>Program applications</strong> (interns, student volunteers, and team grants)</td><td>Name, contact, school, grade, essays or responses, and guardian contact for minors</td><td>To evaluate and administer the program</td></tr><tr><td><strong>Guardian consents</strong> for minors</td><td>Guardian name, relationship, contact, and signature</td><td>Legal requirement</td></tr><tr><td><strong>Photographs and video</strong> at events</td><td>Images and recordings</td><td>Program documentation, communications, and sponsor reporting. See the Photo and Media Release Policy</td></tr><tr><td><strong>Mailing list</strong></td><td>Email address</td><td>To send announcements you asked for</td></tr><tr><td><strong>Website technical data</strong></td><td>IP address, browser type, and the pages requested, kept in server logs; one small cookie if you open a page with a form or sign in as staff</td><td>To operate and secure the site</td></tr></tbody></table><p><strong>We do not collect</strong> payment card numbers on our own site, government ID numbers, or biometric data. Where an event fee is paid, it is handled by a third-party processor with its own privacy terms.</p>"}, {"slug": "what-we-do-not-do", "title": "What we do not do", "body": "<ul><li><strong>We do not sell personal information. We never have and we do not intend to.</strong></li><li>We do not share your information with sponsors, and a sponsorship does not include access to attendee, volunteer, or student data.</li><li>We do not use your information for advertising or run advertising on our site.</li><li>We do not use third-party advertising trackers or analytics that build cross-site profiles.</li></ul>"}, {"slug": "how-we-share", "title": "How we share information", "body": "<p>Only in these circumstances:</p><table><caption class=\\"visually-hidden\\">Who WRRF shares information with, and when</caption><thead><tr><th scope=\\"col\\">Recipient</th><th scope=\\"col\\">Circumstance</th></tr></thead><tbody><tr><td><strong>Service providers</strong> who operate our tools</td><td>Google Workspace (email, documents, and forms), our website host, our email delivery, and our payment processor. They act on our instructions</td></tr><tr><td><strong>Host venues</strong></td><td>The minimum needed for facility access and safety, typically headcounts and a contact name</td></tr><tr><td><strong>Emergency responders</strong></td><td>Your emergency contact and relevant medical information you gave us, if there is a medical emergency</td></tr><tr><td><strong>Child welfare or law enforcement</strong></td><td>Where the law requires a report of suspected child abuse or neglect, or where required by law or legal process</td></tr><tr><td><strong>Insurers and legal counsel</strong></td><td>In connection with an incident or claim</td></tr><tr><td><strong>Publicly, with consent</strong></td><td>Photos and student profiles under a signed release; presenter names and session titles in the published program</td></tr></tbody></table>"}, {"slug": "how-we-protect-it", "title": "How we protect it", "body": "<p>Personal information is held in WRRF\u2019s Google Workspace, in Shared Drives with access limited to the volunteers who need it. Specific measures:</p><ul><li>Records about students and minors are in a <strong>restricted drive</strong> with external sharing and downloading <strong>disabled</strong>.</li><li><strong>2-Step Verification is required</strong> on every WRRF account.</li><li>Internal documents on the website are served only to signed-in staff, through an access-checked route, never a public path.</li><li>Website passwords are hashed. Forms are protected against cross-site request forgery (CSRF). Sign-in and contact forms are rate-limited.</li><li>We do not store credentials in documents.</li></ul><p><strong>No system is perfectly secure</strong>, and we will not claim otherwise. If a breach affects your personal information, we will notify you as required by California law.</p>"}, {"slug": "how-long-we-keep-it", "title": "How long we keep it", "body": "<p>Per our Document Retention Policy. In summary:</p><table><caption class=\\"visually-hidden\\">How long WRRF keeps each kind of data</caption><thead><tr><th scope=\\"col\\">Data</th><th scope=\\"col\\">Retention</th></tr></thead><tbody><tr><td>Contact form messages</td><td>3 years</td></tr><tr><td>Volunteer rosters and shift records</td><td>3 years</td></tr><tr><td>Event registration records</td><td>7 years (financial)</td></tr><tr><td><strong>Student program records and guardian consents</strong></td><td><strong>3 years after the program ends, then deleted</strong></td></tr><tr><td>Signed waivers and media releases</td><td>7 years past the participant\u2019s 18th birthday</td></tr><tr><td>Incident reports involving injury</td><td>Permanent</td></tr><tr><td>Mailing list</td><td>Until you unsubscribe</td></tr><tr><td>Website server logs</td><td>Only while the rotating log files hold them</td></tr></tbody></table>"}, {"slug": "minors", "title": "Minors", "body": "<p>WRRF works with students, including minors. <strong>We treat their information as sensitive by default.</strong></p><ul><li><strong>We do not knowingly collect personal information from a child under 13.</strong> We do not issue accounts to children under 13. If we learn we have collected such information, we delete it.</li><li><strong>For a participant under 18, we obtain written parent or guardian consent</strong> before enrolling them in a program or issuing them a WRRF account, and we re-confirm annually.</li><li><strong>A minor\u2019s identifiable photograph is published only with a signed guardian release.</strong> Refusal is honored without consequence.</li><li>We do not publish a minor\u2019s full name together with their school, home location, or contact details.</li><li><strong>A minor may ask us to remove content they posted or that identifies them, and we will remove it</strong> from our own surfaces, consistent with California law giving minors a content-removal right.</li><li><strong>We do not sell or share a minor\u2019s personal information</strong>, and we do not use it for targeted advertising.</li><li>Minors\u2019 records live in a restricted system area accessible only to the program staff who administer the program.</li></ul><p><strong>Guardians may, at any time:</strong> ask what information we hold about their child, ask us to correct it, ask us to delete it, withdraw media consent, or withdraw the child from the program. Write to [email:contact_email].</p>"}, {"slug": "your-choices", "title": "Your choices and rights", "body": "<table><caption class=\\"visually-hidden\\">Your choices and how to use them</caption><thead><tr><th scope=\\"col\\">You may</th><th scope=\\"col\\">How</th></tr></thead><tbody><tr><td>Ask what personal information we hold about you</td><td>[email:contact_email]</td></tr><tr><td>Ask us to correct it</td><td>[email:contact_email]</td></tr><tr><td>Ask us to delete it</td><td>[email:contact_email]. We will, unless we are required to retain it (financial records, incident reports, or a legal hold), and we will tell you which applies</td></tr><tr><td>Withdraw media consent, or request removal of a photo</td><td>[email:contact_media_email]. See the Photo and Media Release Policy, section 8</td></tr><tr><td>Unsubscribe from the mailing list</td><td>The unsubscribe link in any announcement, or [email:contact_email]</td></tr><tr><td>Raise a privacy or safety concern</td><td>[safety-email]</td></tr></tbody></table><p><strong>We respond within 3 business days</strong> and complete requests within <strong>30 days</strong> where we can. <strong>We will not treat you differently for making a request.</strong> A volunteer who asks us to delete something is not removed from the schedule.</p>"}, {"slug": "cookies", "title": "Cookies and tracking", "body": "<p><strong>Reading this site sets no cookie.</strong> Pages with a form (Contact and Volunteer) and the staff sign-in page set one small cookie, wrrf_session. It holds a random code that protects the form against forgery, not your identity, and your browser deletes it when you close it. Staff who sign in get the same cookie for up to 12 hours.</p><p>We use no advertising cookies, no analytics, and no cross-site trackers. Because we do not track visitors across sites, we do not respond differently to Do Not Track signals: there is nothing to turn off.</p>"}, {"slug": "third-party-links", "title": "Third-party links", "body": "<p>Our site links to The Blue Alliance, <em>FIRST</em>, YouTube, and others. <strong>Their privacy practices are their own</strong> and this policy does not cover them.</p>"}, {"slug": "changes", "title": "Changes", "body": "<p>We will update this policy as our practices change. The version and date are at the top. Material changes are announced on the website, and every superseded version is retained so it is always possible to establish what was in force at a given time.</p>"}, {"slug": "contact", "title": "Contact", "body": "<p>General questions: [email:contact_email]. Safety and youth-protection concerns: [safety-email]. [safety-note]</p><p>By mail: Western Region Robotics Forum, Inc., 2530 Berryessa Road, #134, San Jose, CA 95132.</p>"}]',
    ],
    'privacy_short_title': [
        'The short version',
    ],
    'resources_featured_title': [
        'New in the library',
    ],
    'resources_grants_facts': [
        '[{"term": "Pool", "value": "To be set by the Board"}, {"term": "Limit per team", "value": "To be set by the Board"}, {"term": "Round dates", "value": "To be announced"}]',
    ],
    'resources_grants_title': [
        'Team grants',
    ],
    'resources_programs_title': [
        '<em>FIRST</em> programs at a glance',
    ],
    'safety_standards': [
        '[{"icon": "clipboard", "title": "Screened, Trained Adults", "text": "Adults with youth contact meet the California AB 506 training and screening rules, most through their own robotics program."}, {"icon": "users", "title": "Two Adults Present", "text": "Adults work with students in pairs, in person and online."}, {"icon": "lock", "title": "No Private Messages", "text": "Adults do not message a student privately. Group chats include two adults."}, {"icon": "camera", "title": "Photos with Permission", "text": "A student appears in published photos only with a signed release. Opt-outs are honored."}]',
    ],
    'search_intro': [
        'Search events, pages, people and documents.',
    ],
    'search_links': [
        '[{"title": "CalGames", "text": "Dates, rules and registration", "url": "/calgames", "icon": "trophy"}, {"title": "WRRF Conference", "text": "Sessions and presenters", "url": "/conference", "icon": "presentation"}, {"title": "Volunteer", "text": "Roles and sign-up", "url": "/volunteer", "icon": "hand-heart"}, {"title": "Calendar", "text": "Every date in one place", "url": "/calendar", "icon": "lightning-calendar"}, {"title": "Resources", "text": "Guides and documents", "url": "/resources", "icon": "book"}, {"title": "Contact", "text": "Write to the right person", "url": "/contact", "icon": "mail"}]',
    ],
    'sponsor_levels_col_benefits': [
        'What the Sponsor Gets',
    ],
    'volunteer_screening_text': [
        '<p>All WRRF volunteers follow AB&nbsp;506, California\u2019s child-safety law. Adults already complete it for <em>FIRST</em>, so WRRF does not cover expenses or training.</p>',
    ],
}
