"""Old sponsor and contact defaults retired by the sponsor copy fix (verifier items B3, M1 and L3, 2026-11-12).

This module defines no blocks. Its SUPERSEDED table lists the exact defaults that the fix replaced, so a database row
that still holds one moves to the new default at boot even if a staff save marked it edited (rows nobody touched move
anyway; app/migrations/000_base.py). Rows staff actually reworded keep their words.

Why the old words went (owner, 2026-11-11): all WRRF volunteers follow California AB 506 and adults already complete it
for their robotics program, so WRRF does NOT pay for volunteer screening, background checks, training, or volunteer expenses. The old
lines said gifts paid for "screened adults" and "volunteer screening", and a gift tile priced "One screened adult".
The team grant tile and level now carry feature_key 'grants_show' (team grants are a hidden proposal), and the report
promise left the cost note because the commitments are behind 'sponsor_commitments_show'.
List values are stored as JSON text, exactly as the content table holds them.
"""
import json

_SRC = 'Sponsorship Prospectus v1.0 (draft), section 2'


def _j(rows):
    return json.dumps(rows, ensure_ascii=False)


SUPERSEDED = {
    'sponsor_summary': [
        'WRRF has no paid staff, so every gift pays for what students use: screened adults, rides to events, and the '
        'field itself.',
    ],
    'contact_sponsor_text': [
        'Sponsors fund volunteer screening, student rides, and the events themselves.',
    ],
    'meta_sponsor_description': [
        'Sponsor the Western Region Robotics Forum: what gifts fund, ways to give, and what every sponsor can expect.',
    ],
    'sponsor_funds_note': [
        'Approximate costs. Restricted gifts are welcome, and you get a report on what yours funded.',
    ],
    'sponsor_funds': [_j([
        {'number': '$150 to $500', 'label': 'A team grant', 'text': 'Registration or parts for one team.',
         'as_of': 'August 2026', 'source': _SRC},
        {'number': '$25 to $75', 'label': 'One screened adult',
         'text': 'Youth protection clearance for an adult who works with students.',
         'as_of': 'August 2026', 'source': _SRC},
        {'number': '$20 to $60', 'label': 'One student ride', 'text': 'Transit to an event for one student.',
         'as_of': 'August 2026', 'source': _SRC}])],
    'sponsor_ways': [_j([
        {'icon': 'handshake', 'title': 'Sponsor an event', 'text': 'Back CalGames, the WRRF Conference, or a workshop day.'},
        {'icon': 'heart', 'title': 'Matching Gifts', 'text': 'Ask your employer. Many match gifts at no cost to you.'},
        {'icon': 'team', 'title': 'Employee Volunteers', 'text': 'Release time for your team, plus volunteer-grant hours.'},
        {'icon': 'map', 'title': 'Venue or Meeting Space', 'text': 'A place for training sessions and committee work.'},
        {'icon': 'camera', 'title': 'Equipment and Printing', 'text': 'Cameras, capture hardware, signage, and printing.'},
        {'icon': 'clipboard', 'title': 'Professional Time', 'text': 'Pro bono legal review, CPA time, or Live Scan access.'}]),
        _j([{'icon': 'handshake', 'title': 'Sponsor an event', 'text': 'Back CalGames, the WRRF Conference, or a workshop day.'}, {'icon': 'heart', 'title': 'Matching Gifts', 'text': 'Ask your employer. Many match gifts at no cost to you.'}, {'icon': 'team', 'title': 'Employee Volunteers', 'text': 'Release time for your team, plus volunteer-grant hours.'}, {'icon': 'map', 'title': 'Venue or Meeting Space', 'text': 'A place for training sessions and committee work.'}, {'icon': 'camera', 'title': 'Equipment and Printing', 'text': 'Cameras, capture hardware, signage, and printing.'}, {'icon': 'clipboard', 'title': 'Professional Time', 'text': 'Pro bono legal review or CPA time.'}])],
    'sponsor_never': [_j([
        {'text': 'Student, volunteer, or team contact data'},
        {'text': 'Unsupervised access to minors without the same screening as every volunteer'},
        {'text': 'A product endorsement from WRRF'}])],
    'sponsor_levels': [_j([
        {'name': 'Presenting', 'amount': '$5,000 and up',
         'benefits': 'Named with CalGames or the Conference. Logo on the event stream, signage, and site. Named in '
                     'announcements. Impact report with photos. Invitation to speak or judge.'},
        {'name': 'Program', 'amount': '$2,500',
         'benefits': 'Logo on the stream, signage, and site. Named in announcements. Impact report.'},
        {'name': 'Supporting', 'amount': '$1,000',
         'benefits': 'Logo on the site and event signage. Named in announcements. Impact report.'},
        {'name': 'Team Grant', 'amount': '$500',
         'benefits': 'Funds one or more team grants. Named in the award letters. Report on what the teams did.'},
        {'name': 'Community', 'amount': '$250', 'benefits': 'Logo on the site. Named in the annual thank-you.'},
        {'name': 'In-Kind', 'amount': 'Equivalent value', 'benefits': 'Recognized at the matching level.'}])],
}
