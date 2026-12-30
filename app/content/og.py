"""Link preview pictures (Open Graph and X/Twitter cards): the picture a chat app or social site shows when someone
pastes a WRRF link.

Three image blocks, one per sub-brand, each with its alt text. app/views.py picks the CalGames card for /calgames
pages, the Conference card for /conference pages and the WRRF card everywhere else, and works out the picture's
width and height so layout.html can ask for the large card. The defaults are the 1200 x 630 cards in
public/assets/img/og/ (made by `python -m app card`, recipe in app/cards.py). No photographs of students on cards.
"""
PAGE = 'Global'
HINT = ('A wide picture, 1200 by 630 pixels, with no photos of students. Shown when someone shares a link to {where}. '
        'Remove it to go back to the standard WRRF card.')

BLOCKS = [
    ('og_default_image', PAGE, 'Link previews: picture for WRRF pages', 'image', '/assets/img/og/og-wrrf.png',
     HINT.format(where='any page outside CalGames and the Conference')),
    ('og_default_image_alt', PAGE, 'Link previews: WRRF picture description (alt text)', 'text',
     'Western Region Robotics Forum logo on a dark purple card with a gold and green node network'),
    ('og_calgames_image', PAGE, 'Link previews: picture for CalGames pages', 'image', '/assets/img/og/og-calgames.png',
     HINT.format(where='a CalGames page')),
    ('og_calgames_image_alt', PAGE, 'Link previews: CalGames picture description (alt text)', 'text',
     'CalGames logo on a dark purple card with a gold and green node network'),
    ('og_conference_image', PAGE, 'Link previews: picture for Conference pages', 'image',
     '/assets/img/og/og-conference.png', HINT.format(where='a Conference or Workshop Series page')),
    ('og_conference_image_alt', PAGE, 'Link previews: Conference picture description (alt text)', 'text',
     'WRRF Conference logo on a dark purple card with a gold and green node network'),
]
