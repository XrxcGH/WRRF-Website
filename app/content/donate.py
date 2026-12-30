"""Donate (/donate), built ahead and HIDDEN until 'donate_open' is switched on (app/features.py).

Owner (2026-11-11): donations are still work in progress (no payment processor chosen); Attorney General Registry
status is current. Sources: Individual Giving Plan (three suggested amounts, a monthly option, what each amount funds,
check Registry status before asking), Financial Controls and Procedures 5.1 (acknowledgments, no values stated for
donated goods, volunteered time is not deductible), Donor Acknowledgment Letter template (legal name, 501(c)(3), EIN),
Sponsorship Prospectus section 2 (what money buys).

Rules kept here:
* The give buttons are plain links to a HOSTED processor page ('donate_url', 'donate_monthly_url'). No embedded
  script, form or frame, so the page needs no CSP change and visitors still get no cookie.
* The EIN is not retyped: '{ein}' in the tax facts is replaced by the Global 'tax_id' block.
* Amounts and what they fund are PROPOSALS for the Treasurer to confirm before publishing.
* No in-kind or restricted gifts online until the Board adopts a gift acceptance policy.
* The Registry lookup link is not a block here: the page uses the Attorney General row of 'records_verify'
  (app/content/financials.py), the one place the Registry address is written.
* Gifts never pay for volunteer screening or training (volunteers complete AB 506 through their robotics program; owner, 2026-11-11).
"""

PAGE = 'Contact'

BLOCKS = [
    ('donate_open', PAGE, 'Publish the Donate page', 'toggle', 'off',
     'Before switching on: the Treasurer has chosen a hosted payment page (fill in the give link below), confirmed the '
     'Attorney General Registry status, and confirmed the amounts. Once on, add a "Donate" row under Contact in the '
     'menu (Global, Primary navigation) if you want it there.'),
    ('meta_donate_title', PAGE, 'Donate page: browser tab title', 'text', 'Donate'),
    ('meta_donate_description', PAGE, 'Donate page: search engine and link preview description', 'textarea',
     'Give to the Western Region Robotics Forum, an all-volunteer California 501(c)(3). Gifts fund events and '
     'students, not salaries.'),

    # ---- page head
    ('donate_crumb_home', PAGE, 'Donate page: breadcrumb, first item', 'text', 'Home'),
    ('donate_eyebrow', PAGE, 'Donate page: small label above the heading', 'text', 'Support WRRF'),
    ('donate_title', PAGE, 'Donate page: heading', 'text', 'Donate'),
    ('donate_summary', PAGE, 'Donate page: one-line summary', 'textarea',
     'WRRF has no paid staff, so gifts fund events and students, not salaries.'),
    ('donate_url', PAGE, 'Donate page: give link (hosted payment page)', 'url', '',
     'The https address of the payment page your processor hosts. A plain link only: never paste a script or a form. '
     'While this is blank the give buttons are replaced by one "Ask how to give" button that opens the contact form.'),
    ('donate_button', PAGE, 'Donate page: give button text', 'text', 'Give online'),
    ('donate_monthly_url', PAGE, 'Donate page: monthly gift link (hosted payment page)', 'url', '',
     'Optional. Leave blank to hide the monthly option.'),
    ('donate_monthly_button', PAGE, 'Donate page: monthly gift button text', 'text', 'Give monthly'),
    ('donate_ask_button', PAGE, 'Donate page: button shown while the give link is blank', 'text', 'Ask how to give',
     'Opens the contact form with the sponsorship topic picked, so a published page always has one way to give. '
     'It disappears as soon as a give link is filled in. Leave blank to show no button.'),
    ('donate_ask_note', PAGE, 'Donate page: line under that button', 'text',
     'Online giving is not set up yet. Write to us and a volunteer will reply.',
     'Shown only with the button above, while the give link is blank.'),

    # ---- suggested amounts
    ('donate_tiers_title', PAGE, 'Donate page: suggested amounts, heading', 'text', 'What a gift does'),
    {'key': 'donate_tiers', 'page': PAGE, 'label': 'Donate page: suggested amounts (proposed)', 'type': 'list',
     'hint': 'Proposed amounts: the Treasurer confirms each amount and what it funds before the page is published. '
             'Three tiles fit best. Sponsorship Prospectus section 2.',
     'schema': [{'name': 'amount', 'label': 'Amount (for example $25)', 'type': 'text'},
                {'name': 'title', 'label': 'What it does (short)', 'type': 'text'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'textarea'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'}],
     'value': [
         {'amount': '$25', 'title': 'Gets a student there', 'icon': 'bus',
          'text': 'Helps one student travel to an event, so cost is not the reason they miss it.'},
         {'amount': '$100', 'title': 'Keeps the field running', 'icon': 'field',
          'text': 'Helps pay for field elements and the parts matches use up.'},
         {'amount': '$250', 'title': 'Helps insure an event', 'icon': 'shield',
          'text': 'Liability insurance is what lets WRRF hold events at schools.'},
     ]},

    # ---- tax and receipts
    ('donate_tax_title', PAGE, 'Donate page: tax and receipts, heading', 'text', 'Tax and Receipts'),
    {'key': 'donate_tax_facts', 'page': PAGE, 'label': 'Donate page: tax and receipt facts', 'type': 'list',
     'hint': '{ein} is replaced by the Tax ID block (Global), so the number is typed only once. The receipt line '
             'under these facts is the Sponsor page block "receipt note", so it is written once too.',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'}, {'name': 'text', 'label': 'Text', 'type': 'text'}],
     'value': [
         {'term': 'Legal Name', 'text': 'Western Region Robotics Forum, Inc.'},
         {'term': 'Tax Status', 'text': '501(c)(3) public charity, EIN {ein}'},
     ]},
    ('donate_tax_text', PAGE, 'Donate page: deductibility line', 'textarea',
     'Gifts are tax-deductible as the law allows. Volunteered time is not deductible.'),
    ('donate_registry_confirmed', PAGE, 'Donate page: Attorney General Registry status checked and current', 'toggle',
     'off', 'Staff check before publishing: look WRRF up with the link below. California does not allow a charity '
     'listed as delinquent to ask for donations. The Registry line shows only while this is on.'),
    ('donate_registry_text', PAGE, 'Donate page: Registry line', 'text',
     'WRRF is registered with the California Attorney General\'s Registry of Charities and Fundraisers.'),
    ('donate_registry_link', PAGE, 'Donate page: Registry link text', 'text', 'Check our status',
     'The link itself is the California Attorney General row of the agency lookups (About group, Records page: agency '
     'lookups), so the Registry address is typed once for About, Public Records, and Donate.'),

    # ---- giving through an employer or a company: the Sponsor WRRF page holds those details (single source)
    ('donate_other_text', PAGE, 'Donate page: line pointing to employer and company giving', 'text',
     'Giving through your employer, or as a company?'),
    ('donate_other_link', PAGE, 'Donate page: link text to the ways to give', 'text', 'See ways to give'),
    ('donate_other_url', PAGE, 'Donate page: link to the ways to give', 'url', '/contact/sponsor#ways'),
    ('donate_image', PAGE, 'Donate page: picture beside the tax facts', 'image', '',
     'Optional. Leave empty to show brand artwork. Never a photo of an identifiable student without a signed release.'),
    ('donate_image_alt', PAGE, 'Donate page: picture description (alt text)', 'text', ''),

    # ---- staff-only reminder shown on the preview (never to visitors)
    ('staff_donate_checklist', PAGE, 'Donate page: checklist shown to staff on the preview', 'textarea',
     'Before publishing:\n'
     'Add the hosted give link.\n'
     'Confirm the Registry status.\n'
     'Have the Treasurer confirm the amounts.',
     'Staff only: never shown to visitors. The first line is the heading; every line after it is one step.'),
]

# The checklist was one paragraph whose first sentence ended one word into the second line of its box (visual pass,
# November 2026). It is now a heading and one short step per line, and no longer repeats the line about the contact
# form, which the page shows right above it. A row that still holds the old paragraph follows the new default.
SUPERSEDED = {
    'staff_donate_checklist': [
        'Before publishing: add the hosted give link, confirm the Registry status, and have the Treasurer confirm the '
        'amounts. Until the give link is set, the buttons open the contact form.',
    ],
}
