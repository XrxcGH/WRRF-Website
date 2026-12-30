"""Security contact: the address published at /.well-known/security.txt (RFC 9116).

The block is blank on purpose: WRRF has no security group yet, and the address must reach more than one person.
While it is blank, /.well-known/security.txt answers 404 and SECURITY.md sends reports to the primary contact
email (the 'contact_email' block) or the contact form.
"""
PAGE = 'Global'

BLOCKS = [
    ('security_contact_email', PAGE, 'Security contact email: proposed address (not live yet)', 'text', '',
     'Leave blank until a WRRF group address exists that reaches at least two people (proposal: security@wrrf.org). '
     'While blank, /.well-known/security.txt is not published and reports go to the primary contact email.'),
    ('security_policy_url', PAGE, 'Security contact: page that explains how reports are handled', 'url', '',
     'Optional. A page on this site (for example a custom page) or another https address. Listed as Policy in '
     '/.well-known/security.txt. Leave blank to leave it out.'),
]
