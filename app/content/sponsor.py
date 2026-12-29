"""Sponsor WRRF (/contact/sponsor): what a gift funds, ways to give, what sponsors get, and the proposed levels.

Facts come from WRRF's Sponsorship Prospectus v1.0 (draft for Board adoption, August 10, 2026), the Individual
Giving Plan, and the IRS rule on written acknowledgments, as checked in the verified web research (items F1 to F5
and G2). Four parts stay hidden until someone decides (each is a 'Publish ...' toggle, off by default; signed-in
staff see a preview on the page):

* sponsor_costs_show: the cost tiles. The owner has not approved publishing the cost ranges yet.
* sponsor_commitments_show: what every sponsor gets and what no sponsor gets. They come from the draft Prospectus
  (sections 5 and 6), which the Board has not adopted, so WRRF does not promise them in public yet. The printable
  one-pager follows the same switch.
* sponsor_levels_show: the levels table. The Board sets levels by resolution; the values here are proposals.
* sponsor_why_show: the cited outcome line. The research check corrected it rather than verifying it as written.

What gifts fund (owner, 2026-11-11): all WRRF volunteers follow California AB 506 and adults already complete it for
their robotics program, so WRRF does NOT pay for volunteer screening, background checks, training, or volunteer expenses. The
Prospectus's "background screening" row and its Live Scan in-kind line are left out on purpose; never describe a gift
as paying for screened adults. Team grants are a proposal behind the 'grants_show' switch (Resources), so a tile or
level row about team grants carries feature_key 'grants_show' and shows only once that switch is on. Retired
defaults are listed in app/content/sponsor_fix.py so unedited rows upgrade.

Where a gift goes (quality pass, 2026-11-29): the three things the page head sentence used to list (the field, the
insurance for school venues, and rides for students) are the public list `sponsor_uses`, shown as icons beside brand
artwork. It names no costs, and it steps aside while the cost tiles are published.

The EIN is not typed here: the page reads the Global block `tax_id`. Keys start with `sponsor_` so site search maps
them to /contact/sponsor.
"""
from __future__ import annotations

PAGE = 'Contact'

BLOCKS = [
    ('meta_sponsor_title', PAGE, 'Sponsor page: browser tab title', 'text', 'Sponsor WRRF'),
    ('meta_sponsor_description', PAGE, 'Sponsor page: search engine and link preview description', 'textarea',
     'Sponsor the Western Region Robotics Forum: what gifts fund, ways to give, and in-kind help.'),

    # ------------------------------------------------------------------ page head
    ('sponsor_crumb', PAGE, 'Sponsor page: breadcrumb for this page', 'text', 'Sponsor WRRF'),
    ('sponsor_eyebrow', PAGE, 'Sponsor page: small label above the heading', 'text', 'Support WRRF'),
    ('sponsor_title', PAGE, 'Sponsor page: heading', 'text', 'Sponsor WRRF'),
    # One short sentence (quality pass, 2026-11-29). The three things a gift pays for moved out of this sentence into
    # the picture band right under the page head (list sponsor_uses), so they are said once, as icons.
    ('sponsor_summary', PAGE, 'Sponsor page: one-line summary under the heading', 'textarea',
     'WRRF has no paid staff, so every gift goes to the events.',
     'One sentence, 35 words at most. What a gift pays for is listed under "Where a gift goes", so do not repeat it '
     'here. Volunteers complete AB 506 through their robotics program, so never say gifts pay for screening.'),
    ('sponsor_head_button', PAGE, 'Sponsor page: page head button text', 'text', 'See ways to give'),
    ('sponsor_head_url', PAGE, 'Sponsor page: page head button link', 'url', '#ways'),
    ('sponsor_taxid_label', PAGE, 'Sponsor page: tax ID label (the number is the Global Tax ID block)', 'text', 'Tax ID'),
    ('sponsor_receipt_note', PAGE, 'Sponsor page: receipt note under the tax ID', 'text',
     'Gifts of $250 or more get a written acknowledgment with our legal name, EIN, and the amount.'),
    ('sponsor_facts_label', PAGE, 'Sponsor page: link to the nonprofit facts on About', 'text',
     'Nonprofit facts and status checks'),
    ('sponsor_facts_url', PAGE, 'Sponsor page: nonprofit facts link', 'url', '/about#facts'),
    ('sponsor_preview_note', PAGE, 'Sponsor page: note staff see above a hidden section (never shown to visitors)', 'text',
     'Preview for staff: visitors do not see this section until it is published in Website Content.'),

    # ------------------------------------------------------------------ where a gift goes (public: three short labels)
    # The three things the page head sentence used to list, shown as icons beside brand artwork. No costs: the cost
    # tiles below stay hidden until approved, and while they are published this band steps aside for them.
    ('sponsor_uses_title', PAGE, 'Where a gift goes: heading', 'text', 'Where a gift goes'),
    {'key': 'sponsor_uses', 'page': PAGE, 'label': 'Where a gift goes: the list', 'type': 'list',
     'hint': 'Three short labels of one to four words, each with an icon. Only what gifts pay for today, and no '
             'costs. WRRF does not pay for volunteer screening or training (volunteers complete AB 506 through their '
             'robotics program), so no row may say it does. Leave the list empty to hide the band. It also hides '
             'itself while the gift cost tiles are published, because they say the same with costs. Icon names: '
             'field, shield, bus, stage, clipboard, trophy, heart, team, map.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'label', 'label': 'Label', 'type': 'text'}],
     'value': [{'icon': 'field', 'label': 'The field'},
               {'icon': 'shield', 'label': 'Insurance for school venues'},
               {'icon': 'bus', 'label': 'Rides for students'}]},
    ('sponsor_uses_image', PAGE, 'Where a gift goes: picture beside the list', 'image', '',
     'Optional. Leave empty to show brand artwork. Square pictures work best. A photo of people needs a signed media '
     'release on file.'),
    ('sponsor_uses_image_alt', PAGE, 'Where a gift goes: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ what a gift funds (hidden until approved)
    ('sponsor_costs_show', PAGE, 'Publish the gift cost tiles', 'toggle', 'off',
     'Off until the owner approves publishing the cost ranges and the Treasurer confirms them. Signed-in staff see a '
     'preview on the page.'),
    ('sponsor_funds_title', PAGE, 'Gift costs: heading', 'text', 'What a gift funds'),
    {'key': 'sponsor_funds', 'page': PAGE, 'label': 'Gift costs: tiles', 'type': 'list',
     'hint': 'Three tiles fit best. Approximate costs from the Sponsorship Prospectus, section 2. WRRF does not pay for '
             'volunteer screening or training (volunteers complete AB 506 through their robotics program), so no tile may say it does.',
     'schema': [{'name': 'number', 'label': 'Cost (for example $20 to $60)', 'type': 'text'},
                {'name': 'label', 'label': 'What it buys', 'type': 'text'},
                {'name': 'text', 'label': 'Short note', 'type': 'text'},
                {'name': 'as_of', 'label': 'As of (date text, shown under the tile)', 'type': 'text', 'no_search': True},
                {'name': 'source', 'label': 'Source (staff only: where this figure comes from)', 'type': 'text',
                 'staff_only': True, 'hint': 'Staff only: never shown on the website.'},
                {'name': 'feature_key', 'label': 'Show only while this switch is on (staff setting: leave as it is)',
                 'type': 'text', 'no_search': True,
                 'hint': 'The key of a "Publish ..." switch, for a tile about a hidden proposal (grants_show for team '
                         'grants). Blank: shown with the other tiles.'}],
     'value': [
         {'number': '$20 to $60', 'label': 'One student ride', 'text': 'Transit to an event for one student.',
          'as_of': 'August 2026', 'source': 'Sponsorship Prospectus v1.0 (draft), section 2', 'feature_key': ''},
         {'number': 'Yearly', 'label': 'Event insurance',
          'text': 'The liability policy that lets WRRF hold events at schools.',
          'as_of': 'August 2026', 'source': 'Sponsorship Prospectus v1.0 (draft), section 2', 'feature_key': ''},
         {'number': 'Every event', 'label': 'The field', 'text': 'Field elements and the parts matches use up.',
          'as_of': 'August 2026', 'source': 'Sponsorship Prospectus v1.0 (draft), section 2', 'feature_key': ''},
         {'number': '$150 to $500', 'label': 'A team grant', 'text': 'Registration or parts for one team.',
          'as_of': 'August 2026', 'source': 'Sponsorship Prospectus v1.0 (draft), section 2',
          'feature_key': 'grants_show'}]},
    ('sponsor_funds_note', PAGE, 'Gift costs: note under the tiles', 'text',
     'Approximate costs. Restricted gifts are welcome.'),

    # ------------------------------------------------------------------ ways to give and in-kind help
    ('sponsor_ways_title', PAGE, 'Ways to give: heading', 'text', 'Ways to give'),
    ('sponsor_ways_lead', PAGE, 'Ways to give: one line under the heading', 'text',
     'Cash is one way to help. Time, space, gear, and expertise count too.'),
    {'key': 'sponsor_ways', 'page': PAGE, 'label': 'Ways to give: cards', 'type': 'list',
     'hint': 'Six cards fit best. Icon names: handshake, heart, team, map, camera, clipboard, gift, trophy, bulb, wrench.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Title', 'type': 'text'},
                {'name': 'text', 'label': 'One short line', 'type': 'text'}],
     'value': [
         {'icon': 'handshake', 'title': 'Sponsor an Event', 'text': 'Back CalGames, the WRRF Conference, or a workshop day.'},
         {'icon': 'heart', 'title': 'Matching Gifts', 'text': 'Ask your employer. Many match gifts at no cost to you.'},
         # Owner, 2026-11-13: hours can be submitted for employer volunteer grant programs; WRRF does not log them.
         {'icon': 'team', 'title': 'Employee Volunteers',
          'text': 'Release time. Hours can be submitted for volunteer grants.'},
         {'icon': 'map', 'title': 'Venue or Meeting Space', 'text': 'A place for training sessions and committee work.'},
         {'icon': 'camera', 'title': 'Equipment and Printing', 'text': 'Cameras, capture hardware, signage, and printing.'},
         {'icon': 'clipboard', 'title': 'Professional Time', 'text': 'Pro bono legal review or CPA time.'}]},

    # ------------------------------------------------------------------ what sponsors get and never get (single source)
    ('sponsor_commitments_show', PAGE, 'Publish sponsor commitments (draft Prospectus, needs Board approval)', 'toggle',
     'off',
     'Off: what every sponsor gets and what no sponsor gets come from the draft Sponsorship Prospectus (sections 5 and '
     '6), which the Board has not adopted. Promising them in public (an impact report within 60 days, for example) '
     'commits WRRF before the Board agrees. Switch on once the Board adopts the Prospectus; it also shows them on the '
     'printable sponsor one-pager. Signed-in staff see a preview.'),
    ('sponsor_promise_title', PAGE, 'Sponsor commitments: heading', 'text', 'What sponsors can expect'),
    ('sponsor_image', PAGE, 'Sponsor commitments: picture beside the lists', 'image', '',
     'Optional. Leave empty to show brand artwork. Square pictures work best.'),
    ('sponsor_image_alt', PAGE, 'Sponsor commitments: picture description (alt text)', 'text', ''),
    ('sponsor_get_title', PAGE, 'Sponsor commitments: heading of what sponsors get', 'text', 'Every sponsor gets'),
    {'key': 'sponsor_get', 'page': PAGE, 'label': 'Sponsor commitments: what every sponsor gets', 'type': 'list',
     'hint': 'The one place these commitments are written (Sponsorship Prospectus, sections 5 and 6). Other pages link here.',
     'schema': [{'name': 'text', 'label': 'Commitment', 'type': 'text'}],
     'value': [{'text': 'Your logo on agreed surfaces'},
               {'text': 'Your name in announcements'},
               {'text': 'An impact report within 60 days'},
               {'text': 'A written acknowledgment for your tax records'}]},
    ('sponsor_never_title', PAGE, 'Sponsor commitments: heading of what no sponsor gets', 'text', 'No sponsor gets'),
    {'key': 'sponsor_never', 'page': PAGE, 'label': 'Sponsor commitments: what no sponsor gets', 'type': 'list',
     'hint': 'What sponsorship never includes (Sponsorship Prospectus, section 5).',
     'schema': [{'name': 'text', 'label': 'Limit', 'type': 'text'}],
     'value': [{'text': 'Student, volunteer, or team contact data'},
               {'text': 'Unsupervised access to minors without the same clearance every volunteer completes'},
               {'text': 'A product endorsement from WRRF'}]},
    ('sponsor_thanks_title', PAGE, 'Sponsor logos: heading (shows only when active sponsors exist in Staff, Sponsors)',
     'text', 'Thank you to our sponsors'),

    # ------------------------------------------------------------------ sponsor levels (proposed, hidden)
    ('sponsor_levels_show', PAGE, 'Publish the sponsor levels table', 'toggle', 'off',
     'Off until a Board resolution sets the level names, amounts, and benefits. Signed-in staff see a preview.'),
    ('sponsor_levels_title', PAGE, 'Sponsor levels: heading', 'text', 'Sponsor Levels'),
    ('sponsor_levels_status', PAGE, 'Sponsor levels: status line above the table', 'text',
     'Proposed levels, pending Board approval', 'Clear this line once the Board approves the levels.'),
    ('sponsor_levels_col_name', PAGE, 'Sponsor levels: first column heading', 'text', 'Level'),
    ('sponsor_levels_col_amount', PAGE, 'Sponsor levels: second column heading', 'text', 'Suggested Amount'),
    ('sponsor_levels_col_benefits', PAGE, 'Sponsor levels: third column heading', 'text', 'What the sponsor gets'),
    {'key': 'sponsor_levels', 'page': PAGE, 'label': 'Sponsor levels: rows (proposed values)', 'type': 'list',
     'hint': 'Proposed values from the Sponsorship Prospectus, section 3. The Board sets the real ones.',
     'schema': [{'name': 'name', 'label': 'Level name', 'type': 'text'},
                {'name': 'amount', 'label': 'Suggested amount', 'type': 'text'},
                {'name': 'benefits', 'label': 'What the sponsor gets', 'type': 'textarea'},
                {'name': 'feature_key', 'label': 'Show only while this switch is on (staff setting: leave as it is)',
                 'type': 'text', 'no_search': True,
                 'hint': 'The key of a "Publish ..." switch, for a level tied to a hidden proposal (grants_show for '
                         'the Team Grant level). Blank: shown with the other levels.'}],
     'value': [
         {'name': 'Presenting', 'amount': '$5,000 and up',
          'benefits': 'Named with CalGames or the Conference. Logo on the event stream, signage, and site. Named in '
                      'announcements. Impact report with photos. Invitation to speak or judge.'},
         {'name': 'Program', 'amount': '$2,500',
          'benefits': 'Logo on the stream, signage, and site. Named in announcements. Impact report.'},
         {'name': 'Supporting', 'amount': '$1,000',
          'benefits': 'Logo on the site and event signage. Named in announcements. Impact report.'},
         {'name': 'Team Grant', 'amount': '$500',
          'benefits': 'Funds one or more team grants. Named in the award letters. Report on what the teams did.',
          'feature_key': 'grants_show'},
         {'name': 'Community', 'amount': '$250', 'benefits': 'Logo on the site. Named in the annual thank-you.'},
         {'name': 'In-Kind', 'amount': 'Equivalent value', 'benefits': 'Recognized at the matching level.'}]},

    # ------------------------------------------------------------------ why robotics (hidden: verdict was 'corrected')
    ('sponsor_why_show', PAGE, 'Publish the why robotics line', 'toggle', 'off',
     'Off: the research check corrected this line instead of verifying it as written. Re-check the source each year.'),
    ('sponsor_why_text', PAGE, 'Why robotics: the cited line', 'html',
     'In a ten-year Brandeis University study, 83% of <em>FIRST</em>&reg; alumni pursue STEM majors by their fourth '
     'year of college.'),
    ('sponsor_why_source', PAGE, 'Why robotics: attribution under the line', 'html',
     'Source: <em>FIRST</em>, Ten Year Final Report, September 2024. These are <em>FIRST</em> figures, not WRRF figures.'),
    ('sponsor_why_url', PAGE, 'Why robotics: source link', 'url', 'https://www.firstinspires.org/about/impact'),
    ('sponsor_why_link_label', PAGE, 'Why robotics: source link text', 'text', 'Read the study summary'),

    # ------------------------------------------------------------------ closing call to action
    ('sponsor_cta_title', PAGE, 'Closing band: heading', 'text', 'Ready to talk?'),
    ('sponsor_cta_text', PAGE, 'Closing band: one line', 'text',
     'Tell us what you would like to fund, and a volunteer will suggest a good fit.'),
    ('sponsor_cta_label', PAGE, 'Closing band: button text', 'text', 'Start a sponsorship conversation'),
    ('sponsor_cta_url', PAGE, 'Closing band: button link', 'url', '/contact?topic=sponsor#message'),
]

# Old defaults that move to the current one on sites where staff never changed them (an edited list is left alone).
# Older retired sponsor defaults are in sponsor_fix.py and copyedit.py.
SUPERSEDED = {
    # The page head sentence listed what a gift pays for; the list now has its own band (quality pass, 2026-11-29).
    'sponsor_summary': [
        'WRRF has no paid staff, so every gift goes to the events: the field, the insurance that lets us use school '
        'venues, and rides for students.',
    ],
    # The Employee Volunteers card said "plus volunteer-grant hours"; the owner's words are that hours can be submitted
    # for employer volunteer grant programs, and WRRF does not log them (2026-11-13).
    'sponsor_ways': [[
        {'icon': 'handshake', 'title': 'Sponsor an Event', 'text': 'Back CalGames, the WRRF Conference, or a workshop day.'},
        {'icon': 'heart', 'title': 'Matching Gifts', 'text': 'Ask your employer. Many match gifts at no cost to you.'},
        {'icon': 'team', 'title': 'Employee Volunteers', 'text': 'Release time for your team, plus volunteer-grant hours.'},
        {'icon': 'map', 'title': 'Venue or Meeting Space', 'text': 'A place for training sessions and committee work.'},
        {'icon': 'camera', 'title': 'Equipment and Printing', 'text': 'Cameras, capture hardware, signage, and printing.'},
        {'icon': 'clipboard', 'title': 'Professional Time', 'text': 'Pro bono legal review or CPA time.'}]],
}
