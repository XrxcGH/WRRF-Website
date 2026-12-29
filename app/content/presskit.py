"""Media kit on the Contact press card (/contact#press), HIDDEN until 'presskit_open' is switched on.

Sources: WRRF Brand and Document Standards v2.0 sections 1 to 3 and 9.8 (name usage, logo versions and their
backgrounds, no combined lockups, the robotics program trademark notice; v2.0 is a DRAFT for Board approval, which is why the kit is off),
Sponsorship Prospectus section 1 (the one-paragraph description), Media Consent and Opt-Out Procedure (no student
photos in a kit).

Rules kept here:
* Logo links point only at the delivered files the Standards allow for outside use (horizontal and stacked lockups,
  the two event plates). The emblem alone is left out: it is for places where WRRF is already named.
* The kit holds no photographs. Never add a picture of a student.
* The press contact is the existing 'contact_media_email' block (Contact), not a new address.
"""

PAGE = 'Contact'

BLOCKS = [
    ('presskit_open', PAGE, 'Publish the media kit on the Contact page', 'toggle', 'off',
     'Turn on once the Board approves the Brand and Document Standards. Adds logo downloads, name usage, and the '
     'one-paragraph description to the Media and Press card.'),
    ('presskit_logos_title', PAGE, 'Media kit: logos, heading', 'text', 'Logos'),
    {'key': 'presskit_logos', 'page': PAGE, 'label': 'Media kit: logo downloads', 'type': 'list',
     'hint': 'Only files delivered by the brand lead (public/assets/img or an upload). "Dark" shows the preview on '
             'Night Purple, for the reverse files.',
     'schema': [{'name': 'label', 'label': 'Name', 'type': 'text'},
                {'name': 'file', 'label': 'File (site path)', 'type': 'url'},
                {'name': 'note', 'label': 'Where to use it', 'type': 'text'},
                {'name': 'dark', 'label': 'Preview on a dark background', 'type': 'toggle'}],
     'value': [
         {'label': 'WRRF Logo, Color', 'file': '/assets/img/WRRF-Logo-Horizontal-Color.svg',
          'note': 'White and light backgrounds', 'dark': 'off'},
         {'label': 'WRRF Logo, Reverse', 'file': '/assets/img/WRRF-Logo-Horizontal-Reverse.svg',
          'note': 'Night Purple, Purple, or dark photos', 'dark': 'on'},
         {'label': 'WRRF Logo, Stacked', 'file': '/assets/img/WRRF-Logo-Stacked-Reverse.svg',
          'note': 'Square or tall spaces on dark backgrounds', 'dark': 'on'},
         {'label': 'CalGames Plate', 'file': '/assets/img/CalGames-Logo-Color.svg',
          'note': 'CalGames stories, light backgrounds', 'dark': 'off'},
         {'label': 'WRRF Conference Plate', 'file': '/assets/img/Conference-Logo-Color.svg',
          'note': 'Conference stories, light backgrounds', 'dark': 'off'},
     ]},
    ('presskit_download', PAGE, 'Media kit: download link text (read with the logo name)', 'text', 'Download SVG'),
    ('presskit_usage_title', PAGE, 'Media kit: name and logo use, heading', 'text', 'Using Our Name and Logo'),
    {'key': 'presskit_rules', 'page': PAGE, 'label': 'Media kit: name and logo rules', 'type': 'list',
     'hint': 'Short lines from the Brand and Document Standards.',
     'schema': [{'name': 'text', 'label': 'Rule', 'type': 'html'}],
     'value': [
         {'text': 'Write Western Region Robotics Forum (WRRF) on first mention, then WRRF.'},
         {'text': 'CalGames is one word. Name the year after the event: CalGames 2027.'},
         {'text': 'Use the logo files as delivered. Do not stretch, recolor, or retype them.'},
         {'text': 'Keep other logos apart from ours, with clear space. No combined lockups.'},
         {'text': 'Never imply that <em>FIRST</em> endorses WRRF or its events.'},
     ]},
    ('presskit_boilerplate_title', PAGE, 'Media kit: description, heading', 'text', 'About WRRF in One Paragraph'),
    ('presskit_boilerplate', PAGE, 'Media kit: one-paragraph description', 'textarea',
     'Western Region Robotics Forum (WRRF) is an all-volunteer California 501(c)(3) nonprofit, founded in 2000 and '
     'incorporated in 2003. It improves STEM education for K-16 students through robotics competitions, conferences, '
     'training, and direct support to student teams. WRRF hosts CalGames, an off-season robotics competition, and '
     'the WRRF Conference.',
     'Only numbers WRRF can back up. About 60 words.'),
    ('presskit_copy', PAGE, 'Media kit: copy button text', 'text', 'Copy paragraph'),
    ('presskit_photos_note', PAGE, 'Media kit: note about photos', 'text',
     'The kit has no photos. Ask us for event images: we share only release-cleared ones.'),
]
