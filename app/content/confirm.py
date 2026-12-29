"""Confirmation email to people who send the Contact or Volunteer form (Contact group in Staff > Website content).

Off until staff turn on `contact_confirm_email`. It is sent only when the server has SMTP settings, only after the
message is stored, and never repeats what the person wrote (see app/mailer.py: queue_confirmation). The reply
promise in the email is the "Replies" row of the Contact page's response facts, so it is written once.

These keys start with `mail_` so site search does not index email wording as page text.
"""

PAGE = 'Contact'

BLOCKS = [
    ('contact_confirm_email', PAGE, 'Email a confirmation to people who send the Contact or Volunteer form', 'toggle',
     'off',
     'Off by default. Turn on only when the server can send mail (SMTP is set up). Replies go to the primary contact '
     'address only while "WRRF email addresses are live" (Global group) is on; until then the email offers no '
     'address to write back to and points to the Contact form instead. At most one confirmation goes to an '
     'address per day, none to role or no-reply addresses, and the email never repeats the message. The promise '
     'about reply time comes from the "Replies" row of Response facts on this page.'),
    ('mail_confirm_subject_contact', PAGE, 'Confirmation email: subject (Contact form)', 'text',
     'We received your message'),
    ('mail_confirm_subject_volunteer', PAGE, 'Confirmation email: subject (Volunteer sign-up)', 'text',
     'We received your volunteer sign-up'),
    ('mail_confirm_intro_contact', PAGE, 'Confirmation email: first paragraph (Contact form)', 'textarea',
     'Thank you for writing to the Western Region Robotics Forum. We received your message.'),
    ('mail_confirm_intro_volunteer', PAGE, 'Confirmation email: first paragraph (Volunteer sign-up)', 'textarea',
     'Thank you for offering to volunteer with the Western Region Robotics Forum. We received your sign-up.'),
    ('mail_confirm_next', PAGE, 'Confirmation email: what happens next', 'textarea',
     'A WRRF volunteer will read it and write back.',
     'Follows the reply-time promise from Response facts. Make no promise here that WRRF cannot keep.'),
    ('mail_confirm_more', PAGE, 'Confirmation email: how to add something', 'textarea',
     'To add something, reply to this email.',
     'Used while "WRRF email addresses are live" (Global group) is on, when replies reach the primary contact address.'),
    ('mail_confirm_more_form', PAGE, 'Confirmation email: how to add something, while WRRF addresses are not live',
     'textarea', 'To add something, send another message through the contact form on our website.',
     'Used while "WRRF email addresses are live" is off: the email then has no reply address, so name no mailbox here.'),
    ('mail_confirm_ignore', PAGE, 'Confirmation email: note for the wrong recipient', 'textarea',
     'You are receiving this one-time confirmation because someone entered this address on our website. If that was '
     'not you, no action is needed, and we will not email you again.'),
    ('mail_confirm_signoff', PAGE, 'Confirmation email: sign-off', 'text', 'The WRRF volunteers'),
    ('mail_confirm_org', PAGE, 'Confirmation email: organization name (top bar and sender name)', 'text',
     'Western Region Robotics Forum'),
]
