"""Privacy policy page: the full policy as editable sections, plus the plain-language summary.

Group in the staff area: Privacy. The policy text follows the WRRF Privacy Policy (v1.0 draft for Board adoption)
and states only what this website actually does: readers get no cookie; pages with a form and the staff sign-in
set one small signed cookie; contact and volunteer messages are stored and emailed to staff; social feeds load
only on request (unless staff switch Feed loading to auto, which changes the matching text below).

No email address is typed into the policy: [email:<block key>], [safety-email] and [safety-note] placeholders are filled
in from the Global address blocks when the page is drawn (app/views.py, email_tokens), so the addresses follow the
"WRRF email addresses are live" and "Safety address is live" switches like every other page.
"""
import json
from pathlib import Path

PAGE = 'Privacy'

BLOCKS = [
    ('meta_privacy_title', PAGE, 'Browser tab title', 'text', 'Privacy Policy'),
    ('meta_privacy_description', PAGE, 'Page description (search engines and link previews)', 'textarea',
     'What personal information WRRF collects, why, and how to see, change, or remove it.'),

    # ------------------------------------------------------------------ page head
    ('privacy_crumb_home', PAGE, 'Breadcrumb: Home', 'text', 'Home'),
    ('privacy_eyebrow', PAGE, 'Page head: small label', 'text', 'Legal'),
    ('privacy_title', PAGE, 'Page head: heading', 'text', 'Privacy Policy'),
    ('privacy_summary', PAGE, 'Page head: one-line summary', 'text',
     'What WRRF collects, why, and how you can see, change, or remove it.'),
    {'key': 'privacy_facts', 'page': PAGE, 'label': 'Page head: facts card', 'type': 'list',
     'hint': 'Version, date, and scope of the policy. Update the date and version when the Board adopts a change.',
     'schema': [{'name': 'term', 'label': 'Label', 'type': 'text'},
                {'name': 'text', 'label': 'Value', 'type': 'text'}],
     'value': [
         {'term': 'Version', 'text': '1.0 (draft)'},
         {'term': 'Dated', 'text': 'December 31, 2026'},
         {'term': 'Covers', 'text': 'wrrf.org, CalGames, and the WRRF Conference'},
     ]},
    ('privacy_draft_toggle', PAGE, 'Show the draft notice', 'toggle', 'on',
     'Turn off once the Board has adopted the policy.'),
    ('privacy_draft_title', PAGE, 'Draft notice: heading', 'text', 'Draft for Board Adoption'),
    ('privacy_draft_text', PAGE, 'Draft notice: text', 'text',
     'This draft is with the Board for adoption. This page is updated when it is adopted.',
     'Name no month or meeting here: a date goes stale the day after it passes.'),
    ('privacy_hero_image', PAGE, 'Picture beside the policy sections', 'image', '',
     'Leave empty to show the brand illustration. Never a photo of an identifiable person without a signed release.'),
    ('privacy_hero_image_alt', PAGE, 'Picture beside the policy sections: description (alt text)', 'text', ''),

    # ------------------------------------------------------------------ the short version
    ('privacy_short_eyebrow', PAGE, 'Short version: small label', 'text', 'In plain words'),
    ('privacy_short_title', PAGE, 'Short version: heading', 'text', 'The Short Version'),
    ('privacy_short_text', PAGE, 'Short version: one line', 'text', 'The full policy follows. These five points come first.'),
    {'key': 'privacy_short_items', 'page': PAGE, 'label': 'Short version: the points', 'type': 'list',
     'hint': 'Icon names that exist: shield, lock, mail, globe, check-circle, eye, heart, clipboard, megaphone, user.',
     'schema': [{'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'title', 'label': 'Short title', 'type': 'text'},
                {'name': 'text', 'label': 'One sentence', 'type': 'text'}],
     'value': [
         {'icon': 'shield', 'title': 'We sell nothing',
          'text': 'We never sell personal information. We run no ads and no cross-site trackers.'},
         {'icon': 'lock', 'title': 'Readers get no cookie',
          'text': 'Only pages with a form, and staff sign-in, set one small security cookie.'},
         {'icon': 'mail', 'title': 'Messages are kept',
          'text': 'Contact and volunteer messages are saved and emailed to WRRF staff.'},
         {'icon': 'check-circle', 'title': 'You stay in control',
          'text': 'Ask to see, fix, or delete your information. We will not treat you differently for asking.'},
     ]},
    ('privacy_short_feeds_title', PAGE, 'Short version: social feeds point, title', 'text', 'Social feeds wait for you'),
    ('privacy_short_feeds_click', PAGE, 'Short version: social feeds point, text when feeds load on click', 'text',
     'Nothing loads from social media until you choose Show recent posts.'),
    ('privacy_short_feeds_auto', PAGE, 'Short version: social feeds point, text when feeds load automatically', 'text',
     'Social feeds load with the page and may set their own cookies.'),

    # ------------------------------------------------------------------ figures
    {'key': 'privacy_stats', 'page': PAGE, 'label': 'Figures band', 'type': 'list',
     'hint': 'Four short figures. Leave the list empty to hide the band.',
     'schema': [{'name': 'number', 'label': 'Number', 'type': 'text'},
                {'name': 'label', 'label': 'What it counts', 'type': 'text'}],
     'value': [
         {'number': '3', 'label': 'business days to reply to a request'},
         {'number': '30', 'label': 'days to complete a request'},
         {'number': '0', 'label': 'advertising trackers'},
         {'number': '0', 'label': 'sales of personal information'},
     ]},

    # ------------------------------------------------------------------ the policy
    {'key': 'privacy_sections', 'page': PAGE, 'label': 'The policy, section by section', 'type': 'list',
     'hint': 'One row per section. Numbers are added for you. The short address (lowercase letters and hyphens) is '
             'the link to the section. Use headings no larger than a small heading and keep tables to three columns. '
             'The section with the address "cookies" also shows the social feed paragraph below. Never type an email '
             'address: write [email:contact_email] (or the key of another address block in the Global group, such as '
             '[email:contact_media_email]) and the page fills in the current address. [safety-email] is the safety '
             'address (the primary address until "Safety address is live" is on) and [safety-note] its "being set up" '
             'note.',
     'schema': [{'name': 'slug', 'label': 'Short address', 'type': 'text'},
                {'name': 'title', 'label': 'Section title', 'type': 'text'},
                {'name': 'body', 'label': 'Section text', 'type': 'html'}],
     'value': [
         {'slug': 'who-we-are', 'title': 'Who We Are', 'body':
          '<p>Western Region Robotics Forum, Inc. ("WRRF," "we") is a California 501(c)(3) '
          'nonprofit corporation (federal Employer Identification Number, or EIN, 57-1167186) at 2530 Berryessa '
          'Road, #134, San Jose, CA 95132. We run robotics competitions, conferences, training programs, and student '
          'internships serving K-16 students.</p>'
          '<p>This policy covers <strong>wrrf.org, including CalGames (wrrf.org/calgames) and the WRRF Conference '
          '(wrrf.org/conference), and our program and event operations.</strong> The calgames.org address forwards '
          'to wrrf.org/calgames and collects nothing of its own.</p>'},
         {'slug': 'what-we-collect', 'title': 'What We Collect', 'body':
          '<p>This website itself collects contact and volunteer messages and basic technical data. The other rows '
          'are collected on forms and at events, and are kept in WRRF\'s Google Workspace.</p>'
          '<table><caption class="visually-hidden">What WRRF collects, by category</caption><thead><tr><th scope="col">Category</th><th scope="col">What</th><th scope="col">Why</th></tr></thead><tbody>'
          '<tr><td><strong>Contact form messages</strong></td><td>Name, email, team (optional), topic, subject, message, '
          'and anything you choose to include. We also keep the IP address and browser type sent with the message.</td>'
          '<td>To answer you and to block abuse</td></tr>'
          '<tr><td><strong>Volunteer sign-ups</strong></td><td>On this site: the same fields as the contact form. On '
          'shift forms: also phone, role preferences, availability, T-shirt size, and emergency contact.</td>'
          '<td>To schedule and contact you at an event</td></tr>'
          '<tr><td><strong>Event registrations</strong></td><td>Team number and name, contact person, participant '
          'counts, and payment status</td><td>To run the event</td></tr>'
          '<tr><td><strong>Conference session proposals</strong></td><td>Presenter name, affiliation, contact, and session '
          'description</td><td>To review and schedule sessions</td></tr>'
          '<tr><td><strong>Program applications</strong> (interns and student volunteers)</td><td>Name, '
          'contact, school, grade, essays or responses, and guardian contact for minors</td>'
          '<td>To evaluate and administer the program</td></tr>'
          '<tr><td><strong>Guardian consents</strong> for minors</td><td>Guardian name, relationship, contact, and '
          'signature</td><td>Legal requirement</td></tr>'
          '<tr><td><strong>Photographs and video</strong> at events</td><td>Images and recordings</td><td>Program '
          'documentation, communications, and sponsor reporting. See the Photo and Media Release Policy.</td></tr>'
          '<tr><td><strong>Mailing list</strong></td><td>Email address</td><td>To send announcements you asked '
          'for. Our lists are Google Groups: Google keeps the address and handles unsubscribing.</td></tr>'
          '<tr><td><strong>Website technical data</strong></td><td>IP address, browser type, and the pages requested, '
          'kept in server logs; one small cookie if you open a page with a form or sign in as staff</td>'
          '<td>To operate and secure the site</td></tr>'
          '</tbody></table>'
          '<p><strong>Confirmation emails.</strong> When you send the Contact or Volunteer form, we may email you once '
          'to confirm that we received it. We keep a record of that email (your address, your IP address, and '
          'whether it was sent) for 90 days, to prevent abuse.</p>'
          '<p><strong>Signing up for a list here.</strong> Where a list offers sign-up on this website, we email you '
          'a confirmation link. The link holds your address in sealed form, so it cannot be read from the link or '
          'from server logs, and it expires after three days. We add you to the Google Group only after you confirm. '
          'The website keeps no copy of your address: its records note only the name of the list.</p>'
          '<p><strong>We do not collect</strong> payment card numbers on our own site, government ID numbers, or '
          'biometric data. Where an event fee is paid, it is handled by a third-party processor with its own '
          'privacy terms.</p>'},
         {'slug': 'what-we-do-not-do', 'title': 'What We Do Not Do', 'body':
          '<ul>'
          '<li><strong>We do not sell personal information. We never have and we do not intend to.</strong></li>'
          '<li>We do not share your information with sponsors, and a sponsorship does not include access to '
          'attendee, volunteer, or student data.</li>'
          '<li>We do not use your information for advertising or run advertising on our site.</li>'
          '<li>We do not use third-party advertising trackers or analytics that build cross-site profiles.</li>'
          '</ul>'},
         {'slug': 'how-we-share', 'title': 'How We Share Information', 'body':
          '<p>Only in these circumstances:</p>'
          '<table><caption class="visually-hidden">Who WRRF shares information with, and when</caption><thead><tr><th scope="col">Recipient</th><th scope="col">Circumstance</th></tr></thead><tbody>'
          '<tr><td><strong>Service providers</strong> who operate our tools</td><td>Google Workspace (email, '
          'documents, forms, and the Google Groups that run our mailing lists), our website host, our email delivery, and our payment processor. They act on our '
          'instructions.</td></tr>'
          '<tr><td><strong>Host venues</strong></td><td>The minimum needed for facility access and safety, typically '
          'headcounts and a contact name</td></tr>'
          '<tr><td><strong>Emergency responders</strong></td><td>Your emergency contact and relevant medical '
          'information you gave us, if there is a medical emergency</td></tr>'
          '<tr><td><strong>Child welfare or law enforcement</strong></td><td>Where the law requires a report of '
          'suspected child abuse or neglect, or where required by law or legal process</td></tr>'
          '<tr><td><strong>Insurers and legal counsel</strong></td><td>In connection with an incident or claim</td></tr>'
          '<tr><td><strong>Publicly, with consent</strong></td><td>Photos and student profiles under a signed '
          'release; presenter names and session titles in the published program</td></tr>'
          '</tbody></table>'},
         {'slug': 'how-we-protect-it', 'title': 'How We Protect It', 'body':
          '<p>Messages sent through the forms on this website are stored in the website\'s own database. Other '
          'personal information is held in WRRF\'s Google Workspace, in Shared Drives with access limited to '
          'the volunteers who need it. Specific measures:</p>'
          '<ul>'
          '<li>Records about students and minors are in a <strong>restricted drive</strong> with external sharing '
          'and downloading <strong>disabled</strong>.</li>'
          '<li>Internal documents on the website are served only to signed-in staff, through an access-checked '
          'route, never a public path.</li>'
          '<li>Website passwords are hashed. Forms are protected against cross-site request forgery (CSRF). Sign-in '
          'and contact forms are rate-limited.</li>'
          '<li>We do not store credentials in documents.</li>'
          '</ul>'
          '<p><strong>No system is perfectly secure</strong>, and we will not claim otherwise. If a breach affects '
          'your personal information, we will notify you as required by California law.</p>'},
         {'slug': 'how-long-we-keep-it', 'title': 'How Long We Keep It', 'body':
          '<p>Per our Document Retention Policy. In summary:</p>'
          '<table><caption class="visually-hidden">How long WRRF keeps each kind of data</caption><thead><tr><th scope="col">Data</th><th scope="col">Retention</th></tr></thead><tbody>'
          '<tr><td>Contact form messages</td><td>3 years</td></tr>'
          '<tr><td>Confirmation email records</td><td>90 days</td></tr>'
          '<tr><td>Volunteer rosters (the days and roles each volunteer works)</td><td>3 years</td></tr>'
          '<tr><td>Event registration records</td><td>7 years (financial)</td></tr>'
          '<tr><td><strong>Student program records and guardian consents</strong></td><td><strong>3 years after the '
          'program ends, then deleted</strong></td></tr>'
          '<tr><td>Signed waivers and media releases</td><td>7 years past the participant\'s 18th birthday</td></tr>'
          '<tr><td>Incident reports involving injury</td><td>Permanent</td></tr>'
          '<tr><td>Mailing list</td><td>Until you unsubscribe (kept by Google Groups; the website keeps no '
          'copy)</td></tr>'
          '<tr><td>Website server logs</td><td>Only while the rotating log files hold them</td></tr>'
          '<tr><td>Staff sign-in and activity log, including sign-in attempts</td><td>3 years</td></tr>'
          '</tbody></table>'
          '<p>Deleted messages stay in backup copies until those copies are replaced.</p>'},
         {'slug': 'minors', 'title': 'Minors', 'body':
          '<p>WRRF works with students, including minors. <strong>We treat their information as sensitive by '
          'default.</strong></p>'
          '<ul>'
          '<li><strong>We do not knowingly collect personal information from a child under 13.</strong> We do not '
          'issue accounts to children under 13. If we learn we have collected such information, we delete it.</li>'
          '<li><strong>For a participant under 18, we obtain written parent or guardian consent</strong> before '
          'enrolling them in a program or issuing them a WRRF account, and we re-confirm annually.</li>'
          '<li><strong>A minor\'s identifiable photograph is published only with a signed guardian '
          'release.</strong> Refusal is honored without consequence.</li>'
          '<li>We do not publish a minor\'s full name together with their school, home location, or contact '
          'details.</li>'
          '<li><strong>A minor may ask us to remove content they posted or that identifies them, and we will remove '
          'it</strong> from our own surfaces, consistent with California law giving minors a content-removal '
          'right.</li>'
          '<li><strong>We do not sell or share a minor\'s personal information</strong>, and we do not use it '
          'for targeted advertising.</li>'
          '<li>Minors\' records live in a restricted system area accessible only to the program staff who '
          'administer the program.</li>'
          '</ul>'
          '<p><strong>Guardians may, at any time:</strong> ask what information we hold about their child, ask us '
          'to correct it, ask us to delete it, withdraw media consent, or withdraw the child from the program. '
          'Write to [email:contact_email].</p>'},
         {'slug': 'your-choices', 'title': 'Your Choices and Rights', 'body':
          '<table><caption class="visually-hidden">Your choices and how to use them</caption><thead><tr><th scope="col">You may</th><th scope="col">How</th></tr></thead><tbody>'
          '<tr><td>Ask what personal information we hold about you</td><td>[email:contact_email]</td></tr>'
          '<tr><td>Ask us to correct it</td><td>[email:contact_email]</td></tr>'
          '<tr><td>Ask us to delete it</td><td>[email:contact_email]. We will, unless we '
          'are required to retain it (financial records, incident reports, or a legal hold), and we will tell you '
          'which applies</td></tr>'
          '<tr><td>Withdraw media consent, or request removal of a photo</td><td>'
          '[email:contact_media_email]. See the Photo and Media Release Policy, section 8</td></tr>'
          '<tr><td>Unsubscribe from the mailing list</td><td>The unsubscribe link in any announcement, or '
          '[email:contact_email]</td></tr>'
          '<tr><td>Raise a privacy or safety concern</td><td>[safety-email]</td></tr>'
          '</tbody></table>'
          '<p><strong>We respond within three business days</strong> and complete requests within <strong>30 days</strong> '
          'where we can. <strong>We will not treat you differently for making a request.</strong> A volunteer who '
          'asks us to delete something is not removed from the schedule.</p>'},
         {'slug': 'cookies', 'title': 'Cookies and Tracking', 'body':
          '<p><strong>Reading this site sets no cookie.</strong> Pages with a form (Contact, Volunteer, and the '
          'mailing list sign-up and confirmation pages) and the staff sign-in page set one small cookie, wrrf_session. It holds a random code that protects the form '
          'against forgery, not your identity, and your browser deletes it when you close it. Staff who sign in '
          'get the same cookie for up to 12 hours.</p>'
          '<p>We use no advertising cookies, no analytics, and no cross-site trackers. Because we do not track '
          'visitors across sites, we do not respond differently to Do Not Track signals: there is nothing to turn '
          'off.</p>'},
         {'slug': 'third-party-links', 'title': 'Third-Party Links', 'body':
          '<p>Our site links to The Blue Alliance, <em>FIRST</em>, YouTube, and others. <strong>Their privacy '
          'practices are their own</strong> and this policy does not cover them.</p>'},
         {'slug': 'changes', 'title': 'Changes', 'body':
          '<p>We will update this policy as our practices change. The version and date are at the top. Material '
          'changes are announced on the website, and every superseded version is retained so it is always possible '
          'to establish what was in force at a given time.</p>'},
         {'slug': 'contact', 'title': 'Contact', 'body':
          '<p>General questions: [email:contact_email]. Safety and youth-protection concerns: [safety-email]. '
          '[safety-note]</p>'
          '<p>By mail: Western Region Robotics Forum, Inc., 2530 Berryessa Road, #134, San Jose, CA 95132.</p>'},
     ]},
    ('privacy_feeds_click', PAGE, 'Social media feeds paragraph, when feeds load on click', 'html',
     '<p><strong>Social media feeds.</strong> Our site can show recent posts from WRRF\'s own Facebook, YouTube, '
     'and other social media accounts. <strong>Nothing loads from those services until you choose "Show '
     'recent posts."</strong> Once you do, the service delivers the feed itself and may set its own cookies '
     'and collect information about your visit under its own privacy policy. YouTube videos are shown in '
     'YouTube\'s privacy-enhanced mode.</p>',
     'Shown in the Cookies section while Feed loading (Social media group) is set to click.'),
    ('privacy_feeds_auto', PAGE, 'Social media feeds paragraph, when feeds load automatically', 'html',
     '<p><strong>Social media feeds.</strong> Our site shows recent posts from WRRF\'s own Facebook, YouTube, '
     'and other social media accounts. Those feeds are delivered by the social media services themselves, which '
     'may set their own cookies and collect information about your visit under their own privacy policies. YouTube '
     'videos are shown in YouTube\'s privacy-enhanced mode.</p>',
     'Shown in the Cookies section while Feed loading (Social media group) is set to auto.'),

    # ------------------------------------------------------------------ addresses (none is live yet)
    ('privacy_emails_note', PAGE, 'Note beside the policy while WRRF email addresses are not live', 'text',
     'For any request in this policy, use the contact form. The addresses shown are not active yet.',
     'Shown with a contact form button while "WRRF email addresses are live" (Global group) is off. Lead with what '
     'a reader can do today.'),

    # ------------------------------------------------------------------ closing band
    ('privacy_cta_title', PAGE, 'Closing band: heading', 'text', 'Questions about your information?'),
    ('privacy_cta_text', PAGE, 'Closing band: one line', 'text', 'Write to us and we will answer.'),
    ('privacy_cta_button', PAGE, 'Closing band: button text', 'text', 'Contact WRRF'),
    ('privacy_cta_button_url', PAGE, 'Closing band: button link', 'url', '/contact'),
    ('privacy_cta_policies', PAGE, 'Closing band: second button text', 'text', 'Read our other policies'),
    ('privacy_cta_policies_url', PAGE, 'Closing band: second button link', 'url', '/documents'),
]

_V1 = Path(__file__).resolve().parent.parent / 'data' / 'privacy_sections_v1.json'   # v1.0 text, addresses typed in

# The mailing-list pass (November 2026) added the Google Groups facts and named the sign-up pages in the cookie text.
# (new text, the text it replaced): undoing them rebuilds the previous default, so an untouched row moves forward.
_LISTS_PASS = [
    ('for. Our lists are Google Groups: Google keeps the address and handles unsubscribing.</td>', 'for</td>'),
    ('<p><strong>Signing up for a list here.</strong> Where a list offers sign-up on this website, we email you '
     'a confirmation link. The link holds your address in sealed form, so it cannot be read from the link or '
     'from server logs, and it expires after three days. We add you to the Google Group only after you confirm. '
     'The website keeps no copy of your address: its records note only the name of the list.</p>', ''),
    ('forms, and the Google Groups that run our mailing lists)', 'and forms)'),
    ('Until you unsubscribe (kept by Google Groups; the website keeps no copy)', 'Until you unsubscribe'),
    ('(Contact, Volunteer, and the mailing list sign-up and confirmation pages)', '(Contact and Volunteer)'),
]


# The policy's section titles are Title Case like every other title (owner capitalization rule); these six had been
# written in sentence case, so an untouched row stored with them moves forward.
_SENTENCE_TITLES = {'Who We Are': 'Who we are', 'What We Collect': 'What we collect', 'What We Do Not Do': 'What we do not do',
                    'How We Share Information': 'How we share information', 'How We Protect It': 'How we protect it',
                    'How Long We Keep It': 'How long we keep it'}


# The visual pass (November 2026) took team grants out of the program applications row: team grants are a proposal
# behind 'grants_show' (Resources), so the policy may not list their applications as something WRRF collects yet.
# (new text, the text it replaced): every older default held the old words, so the helpers below start from them.
_GRANTS_PASS = [('(interns and student volunteers)', '(interns, student volunteers, and team grants)')]


# The hours pass (owner, 2026-11-13): WRRF does not log volunteer hours; the Volunteer Coordinator knows the day or
# days and the role or roles each volunteer works. The retention table said "Volunteer rosters and shift records".
# (new text, the text it replaced): every older default held the old words, so the helpers below start from them.
_HOURS_PASS = [('Volunteer rosters (the days and roles each volunteer works)', 'Volunteer rosters and shift records')]


# Confirmation emails (owner, 2026-12-30): what the site records about them and for how long.
# (new text, the text it replaced): every older default lacked both, so the helpers below start from them.
_CONFIRM_PASS = [
    ('<p><strong>Confirmation emails.</strong> When you send the Contact or Volunteer form, we may email you once '
     'to confirm that we received it. We keep a record of that email (your address, your IP address, and '
     'whether it was sent) for 90 days, to prevent abuse.</p>', ''),
    ('<tr><td>Confirmation email records</td><td>90 days</td></tr>', ''),
]


# The accuracy pass (2026-12-31): where form messages are stored, no 2-Step Verification claim until the owner
# confirms it, the
# staff sign-in log, and backup copies. (new text, the text it replaced): every older default had the old words.
_ACCURACY_PASS = [
    ('<p>Messages sent through the forms on this website are stored in the website\'s own database. Other '
     'personal information is held', '<p>Personal information is held'),
    ('<li>Internal documents on the website', '<li><strong>2-Step Verification is required</strong> on every WRRF account.</li>'
     '<li>Internal documents on the website'),
    ('<tr><td>Staff sign-in and activity log, including sign-in attempts</td><td>3 years</td></tr>', ''),
    ('<p>Deleted messages stay in backup copies until those copies are replaced.</p>', ''),
]


def _rows_before_accuracy() -> list[dict]:
    """The current default rows as they read before the accuracy pass."""
    rows = next(b['value'] for b in BLOCKS if isinstance(b, dict) and b['key'] == 'privacy_sections')
    out = []
    for row in rows:
        body = row['body']
        for new, old in _ACCURACY_PASS:
            body = body.replace(new, old)
        out.append({**row, 'body': body})
    return out


def _before_accuracy_pass() -> list[str]:
    """[the default before the accuracy pass]"""
    return [json.dumps(_rows_before_accuracy(), ensure_ascii=False)]


def _rows_before_confirm() -> list[dict]:
    """The rows before the accuracy pass, without the confirmation email text."""
    rows = _rows_before_accuracy()
    out = []
    for row in rows:
        body = row['body']
        for new, old in _CONFIRM_PASS:
            body = body.replace(new, old)
        out.append({**row, 'body': body})
    return out


def _before_confirm_pass() -> list[str]:
    """[the default before the policy described confirmation emails]"""
    return [json.dumps(_rows_before_confirm(), ensure_ascii=False)]


def _rows_before_hours() -> list[dict]:
    """The rows before the confirmation pass, with the retention table row as it read before the hours pass."""
    rows = _rows_before_confirm()
    out = []
    for row in rows:
        body = row['body']
        for new, old in _HOURS_PASS:
            body = body.replace(new, old)
        out.append({**row, 'body': body})
    return out


def _before_hours_pass() -> list[str]:
    """[the default before the retention table row stopped naming shift records]"""
    return [json.dumps(_rows_before_hours(), ensure_ascii=False)]


def _rows_before_grants() -> list[dict]:
    """The rows before the hours pass, with the program applications row as it read before team grants left it."""
    rows = _rows_before_hours()
    out = []
    for row in rows:
        body = row['body']
        for new, old in _GRANTS_PASS:
            body = body.replace(new, old)
        out.append({**row, 'body': body})
    return out


def _before_grants_pass() -> list[str]:
    """[the default before team grants left the program applications row]"""
    return [json.dumps(_rows_before_grants(), ensure_ascii=False)]


def _before_lists_pass() -> list[str]:
    """[the default before the mailing-list pass], or [] once a later edit changed one of those sentences (then a
    new SUPERSEDED entry belongs to that edit; tests/test_privacy_cookies.py notices the gap)."""
    rows = _rows_before_grants()
    whole = ''.join(r['body'] for r in rows)
    if any(whole.count(new) != 1 for new, _ in _LISTS_PASS):
        return []
    out = []
    for row in rows:
        body = row['body']
        for new, old in _LISTS_PASS:
            body = body.replace(new, old)
        out.append({**row, 'body': body, 'title': _SENTENCE_TITLES.get(row['title'], row['title'])})
    return [json.dumps(out, ensure_ascii=False)]


def _before_title_case() -> list[str]:
    """[the default with the six sentence-case section titles it had before the capitalization pass]"""
    rows = _rows_before_grants()
    return [json.dumps([{**r, 'title': _SENTENCE_TITLES.get(r['title'], r['title'])} for r in rows], ensure_ascii=False)]

# Old defaults that move to the current one where staff never changed them (an edited text is left alone).
SUPERSEDED = {
    'meta_privacy_title': ['Privacy policy'],
    'privacy_title': ['Privacy policy'],
    'privacy_draft_title': ['Draft for Board adoption'],
    # The notice named a month ("in November 2026"), which reads as stale from December 1, 2026 (final review pass).
    'privacy_draft_text': ['The Board is reviewing this policy in November 2026. This page is updated when it is adopted.'],
    # The note led with what is missing; it now leads with what a reader can do today.
    'privacy_emails_note': ['The addresses in this policy are not active yet.'],
    'meta_privacy_description': ['What personal information WRRF collects, why, and how to see, change or remove it.'],
    'privacy_summary': ['What WRRF collects, why, and how you can see, change or remove it.'],
    'privacy_facts': [[{'term': 'Version', 'text': '1.0 (draft)'}, {'term': 'Dated', 'text': 'August 10, 2026'},
                       {'term': 'Covers', 'text': 'wrrf.org, CalGames and the WRRF Conference'}],
                      [{'term': 'Version', 'text': '1.0 (draft)'}, {'term': 'Dated', 'text': 'August 10, 2026'},
                       {'term': 'Covers', 'text': 'wrrf.org, CalGames, and the WRRF Conference'}],
                      [{'term': 'Version', 'text': '1.0 (draft)'}, {'term': 'Dated', 'text': 'December 30, 2026'},
                       {'term': 'Covers', 'text': 'wrrf.org, CalGames, and the WRRF Conference'}]],
    **{b[0]: [b[4].replace('YouTube, and other', 'YouTube and other')] for b in BLOCKS
       if isinstance(b, tuple) and b[0] in ('privacy_feeds_click', 'privacy_feeds_auto')},   # before the serial comma
    'privacy_short_items': [[{**i, 'text': i['text'].replace('see, fix, or delete', 'see, fix or delete')}
                             for i in next(b['value'] for b in BLOCKS if isinstance(b, dict)
                                           and b['key'] == 'privacy_short_items')]],
    # The v1.0 sections typed info@, media@ and safety@ by hand; they now read each address from its Global block.
    'privacy_sections': ([json.dumps(json.loads(_V1.read_text(encoding='utf-8')), ensure_ascii=False)] if _V1.is_file()
                         else []) + _before_lists_pass() + _before_title_case() + _before_grants_pass()
                        + _before_hours_pass() + _before_confirm_pass() + _before_accuracy_pass(),
}
