"""Merch page (the store; canonical address /merch): every visitor-facing string, link and image.

Group in the staff area: Merch. `store_url` and the two meta blocks come from core.py and are redefined here so
they sit in this group (the page module's definition wins).
"""

PAGE = 'Merch'

_ICON_HINT = ('Icon names that exist: shirt, bag, gift, flag-checkered, trophy, award, hand-heart, team, field, stage, '
              'food, clipboard, handshake, heart, star.')

BLOCKS = [
    ('meta_merch_title', PAGE, 'Browser tab title', 'text', 'Merch'),
    ('meta_merch_description', PAGE, 'Page description (search engines and link previews)', 'textarea',
     'WRRF and CalGames merchandise. Proceeds support our events.'),
    ('store_url', PAGE, 'Store link (the external store)', 'url', 'https://www.cafepress.com/shop/wrrf',
     'Every "Visit the store" button uses this one link. Must start with https://.'),

    # ------------------------------------------------------------------ page head
    ('merch_crumb_home', PAGE, 'Breadcrumb: Home', 'text', 'Home'),
    ('merch_eyebrow', PAGE, 'Page head: small label', 'text', 'The WRRF store'),
    ('merch_title', PAGE, 'Page head: heading', 'text', 'Merch'),
    ('merch_summary', PAGE, 'Page head: one-line summary', 'text', 'Wear the forum: shirts, hats, and gear for WRRF and CalGames.'),
    ('merch_store_button', PAGE, 'Page head: store button text', 'text', 'Visit the store'),
    ('merch_store_note', PAGE, 'Page head: line under the store button', 'text', 'Sold through our CafePress store.'),
    ('merch_store_missing', PAGE, 'Message for staff when the store link is empty', 'text',
     'The store link is empty. Add it under Website Content, Merch.'),
    ('merch_team_button', PAGE, 'Page head: second button text', 'text', 'Team orders'),
    ('merch_team_button_url', PAGE, 'Page head: second button link', 'url', '#teams'),
    ('merch_hero_image', PAGE, 'Page head: picture', 'image', '', 'Leave empty to show the brand illustration.'),
    ('merch_hero_image_alt', PAGE, 'Page head: picture description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ categories
    ('merch_cats_eyebrow', PAGE, 'Categories: small label', 'text', 'Shop by type'),
    ('merch_cats_title', PAGE, 'Categories: heading', 'text', 'Pick your gear'),
    {'key': 'merch_categories', 'page': PAGE, 'label': 'Product categories', 'type': 'list',
     'hint': 'One card per kind of product. Pick the artwork (tee, cap, or bottle) or add a photo; a photo wins. '
             'Cards show no link by default: the one store button under the cards covers it. '
             'Fill "Link text" to add a link to a card; it goes to the store, or to the address in "Link" '
             '(a page inside the store).',
     'schema': [{'name': 'title', 'label': 'Category name', 'type': 'text'},
                {'name': 'text', 'label': 'One short sentence', 'type': 'text'},
                {'name': 'art', 'label': 'Artwork: tee, cap, or bottle', 'type': 'text'},
                {'name': 'image', 'label': 'Photo', 'type': 'image'},
                {'name': 'image_alt', 'label': 'Photo description (alt text)', 'type': 'text'},
                {'name': 'url', 'label': 'Link (optional)', 'type': 'url'},
                {'name': 'cta', 'label': 'Link text (shows a link on the card)', 'type': 'text'}],
     'value': [
         {'title': 'Apparel', 'text': 'T-shirts and hoodies with the WRRF mark.', 'art': 'tee',
          'image': '', 'image_alt': '', 'url': '', 'cta': ''},
         {'title': 'CalGames Gear', 'text': 'Event-year hats and shirts, also sold at the competition.',
          'art': 'cap', 'image': '', 'image_alt': '', 'url': '', 'cta': ''},
         {'title': 'Accessories', 'text': 'Laptop stickers, mugs, water bottles, and small pit-friendly items.',
          'art': 'bottle', 'image': '', 'image_alt': '', 'url': '', 'cta': ''},
     ]},

    # ------------------------------------------------------------------ how it supports WRRF
    ('merch_uses_toggle', PAGE, 'Show the "where the money goes" band', 'toggle', 'on'),
    ('merch_uses_eyebrow', PAGE, 'Where the money goes: small label', 'text', 'Where the money goes'),
    ('merch_uses_title', PAGE, 'Where the money goes: heading', 'text', 'Every order supports WRRF'),
    ('merch_uses_text', PAGE, 'Where the money goes: one line', 'text',
     'WRRF is a 501(c)(3) nonprofit. Like registration fees, merch proceeds pay for our events.'),
    {'key': 'merch_uses', 'page': PAGE, 'label': 'Where the money goes: the list', 'type': 'list',
     'hint': 'Short labels, one to three words. Leave the list empty to hide the icons. Only list what WRRF pays for '
             'today: team grants are a proposal for the Board, so that row shows only once "Publish the team grants '
             'proposal" (Resources) is on. ' + _ICON_HINT,
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'label', 'label': 'Label', 'type': 'text'},
                {'name': 'feature_key', 'label': 'Show only while this switch is on (staff setting: leave as it is)',
                 'type': 'text', 'no_search': True,
                 'hint': 'The key of a "Publish ..." switch, for a row about a hidden proposal (grants_show for team '
                         'grants). Blank: shown with the other rows.'}],
     'value': [
         {'icon': 'field', 'label': 'Field rental', 'feature_key': ''},
         {'icon': 'stage', 'label': 'Venue costs', 'feature_key': ''},
         {'icon': 'clipboard', 'label': 'Event supplies', 'feature_key': ''},
         {'icon': 'hand-heart', 'label': 'Team grants', 'feature_key': 'grants_show'},
     ]},

    # ------------------------------------------------------------------ team orders and giving
    ('merch_teams_toggle', PAGE, 'Show the team orders card', 'toggle', 'on'),
    ('merch_teams_title', PAGE, 'Team orders: heading', 'text', 'Buying for a team?'),
    ('merch_teams_text', PAGE, 'Team orders: one or two sentences', 'text',
     'Tell us the quantity and the timing, and we will see what we can arrange.'),
    ('merch_teams_button', PAGE, 'Team orders: button text', 'text', 'Ask about bulk orders'),
    ('merch_teams_button_url', PAGE, 'Team orders: button link', 'url', '/contact'),
    ('merch_give_toggle', PAGE, 'Show the giving card', 'toggle', 'on'),
    ('merch_give_title', PAGE, 'Giving: heading', 'text', 'Prefer to give directly?'),
    ('merch_give_text', PAGE, 'Giving: one or two sentences', 'text',
     'Donations to WRRF are tax-deductible to the extent allowed by law.'),
    ('merch_give_button', PAGE, 'Giving: button text', 'text', 'Sponsor WRRF'),
    ('merch_give_button_url', PAGE, 'Giving: button link', 'url', '/contact/sponsor'),
]

# Old defaults that move to the current one where staff never reworded them (an edited text is left alone).
# Team grants are a proposal behind 'grants_show' (owner, 2026-11-11), so the public page may not name them as a
# place merch money goes: the description lost the words and the list row now waits for that switch.
SUPERSEDED = {
    # Final quality pass (2026-11-29). The line over the icons said where the money goes by pointing at another fee
    # ("go where registration fees go"); it now says it outright. The team card repeated its own heading as a question.
    'merch_uses_text': ['WRRF is a 501(c)(3) nonprofit. Merch proceeds go where registration fees go.'],
    'merch_teams_text': ['Ordering in bulk for a team or school? Tell us the quantity and the timing. We will see what '
                         'we can arrange.'],
    'meta_merch_description': ['WRRF and CalGames merchandise. Proceeds support our events and team grants.'],
    'merch_uses': [[{'icon': 'field', 'label': 'Field rental'}, {'icon': 'stage', 'label': 'Venue costs'},
                    {'icon': 'clipboard', 'label': 'Event supplies'}, {'icon': 'food', 'label': 'Volunteer meals'},
                    {'icon': 'hand-heart', 'label': 'Team grants'}],
                   # owner, 2026-12-28: WRRF does not cover volunteer expenses, so the meals row went
                   [{'icon': 'field', 'label': 'Field rental', 'feature_key': ''},
                    {'icon': 'stage', 'label': 'Venue costs', 'feature_key': ''},
                    {'icon': 'clipboard', 'label': 'Event supplies', 'feature_key': ''},
                    {'icon': 'food', 'label': 'Volunteer meals', 'feature_key': ''},
                    {'icon': 'hand-heart', 'label': 'Team grants', 'feature_key': 'grants_show'}]],
}
