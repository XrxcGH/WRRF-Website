"""WRRF Conference data: the WRRF Workshop Series 2026, the Conference archive (2023 to 2025), the Workshops it grew
out of (2008 to 2014, plus 2005 and 2007 kept for staff only), every published session, and the one shared set of
topic filters.

Everything here is STARTING data. Staff edit it as list blocks (Website content, Conference):

    conference_series_days      the three Workshop Series 2026 days (date, venue, start, topics, proposal deadline)
    conference_topics           the shared topic filters (one set for every year and event)
    conference_2025_sessions    the 2025 sessions (its own page, /conference/2025)
    conference_archive_years    one row per year: Conference years and Workshops years
    conference_archive_sessions the sessions of every other year (2023 and the Workshops)
    conference_2025_committee   the 2025 planning committee (teams only; names are staff only)

Rules the data follows (owner decisions, 2026-11-11):
* No individual presenter names in public fields. A session shows its team or organization, or the presenter's
  role where there is no team. Names live only in the staff-only field `presenter_names`.
* Session titles are exactly as published (spaced hyphens included).
* Fields whose label says "staff only" (sources, notes, names) are never printed on a public page and never indexed
  by site search (schema flag `staff_only`). A row whose `show` toggle is off is staff only as a whole.
* No rows for years with no known event (2006, 2015 to 2022); the Winter Pre-Build Workshops are left out entirely.

TOPIC FILTERS were derived by clustering the 49 real session titles of 2023 and 2025 (and checked against the 14
Workshops sessions) into the groups they fall into on their own; every session sits in exactly one:
    Design and CAD            Onshape and Let's CAD a Drivetrain (2023, 2025), Design Process and Prototyping,
                              Printer Dissection (2023, 2025), Design Principles, Top-Down Design, CAD with Inventor
    Build and fabrication     machining (2023, 2025), 3D printing, bumpers, pneumatics, robot subsystems, winch design
    Electronics               electronics (four sessions), sensors and the CAN bus, troubleshooting, DC motors, PWM
    Programming and controls  coding basics, Git, simulation and testing, PID and feedforward, control systems,
                              autonomy, programming robot controllers
    Vision and AI             vision (two sessions), physical AI, AI and machine learning
    Competition and awards    match strategy, Manual to Meta (2023, 2025), Impact, Dean's List, Districts and AB 506
    Team management           decision making, team culture, deadlines, training, starting a team, sustainability
    Outreach and community    branding, storytelling and media, outreach projects and presentations, careers,
                              university robotics, Women in STEM, FRC online
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone

# ------------------------------------------------------------------------------------------- shared helpers
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
SITE_TIMEZONE = 'America/Los_Angeles'


def slug(text: str) -> str:
    """'Design and CAD' -> 'design-and-cad' (filter values, anchors)."""
    return re.sub(r'[^a-z0-9]+', '-', str(text or '').lower()).strip('-')


def _sf(name: str, label: str, ftype: str = 'text', hint: str = '') -> dict:
    """A staff-only schema field: never printed on a public page, never indexed by search."""
    return {'name': name, 'label': label, 'type': ftype, 'staff_only': True,
            'hint': hint or 'Staff only: never shown on the website.'}


# ------------------------------------------------------------------------------------------- topic filters
# Each topic has an icon and one of the three brand accents (purple, gold, green). Session cards, the topic filters,
# and the sessions-by-topic strip all draw the topic with them, so a visitor can follow a topic down the page by its
# picture and color, not only by reading its name.
TOPIC_COLORS = ('purple', 'gold', 'green')
TOPICS = [
    {'label': 'Design and CAD', 'icon': 'layers', 'color': 'purple'},
    {'label': 'Build and fabrication', 'icon': 'hammer', 'color': 'gold'},
    {'label': 'Electronics', 'icon': 'bolt', 'color': 'green'},
    {'label': 'Programming and controls', 'icon': 'code', 'color': 'purple'},
    {'label': 'Vision and AI', 'icon': 'eye', 'color': 'green'},
    {'label': 'Competition and awards', 'icon': 'trophy', 'color': 'gold'},
    {'label': 'Team management', 'icon': 'team', 'color': 'purple'},
    {'label': 'Outreach and community', 'icon': 'megaphone', 'color': 'green'},
]
TOPIC_SCHEMA = [{'name': 'label', 'label': 'Topic name (sessions use this exact name)', 'type': 'text'},
                {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
                {'name': 'color', 'label': 'Color (purple, gold, or green)', 'type': 'text',
                 'hint': 'The accent of this topic on its session cards and its filter. Leave empty and the page '
                         'picks one by the order of the list.'}]
# The topic list before it gained colors: content SUPERSEDED lists it, so a stored list that still equals it moves to
# the current default.
OLD_TOPICS_NO_COLOR = [{'label': t['label'], 'icon': t['icon']} for t in TOPICS]

# ------------------------------------------------------------------------------------------- Workshop Series 2026
FORM_URL = 'https://docs.google.com/forms/d/e/1FAIpQLSff_flxV_uby4QFHxQHAOI3pMTqbE5UEfynbe6Uc1cDkqiEjA/viewform'
SERIES_SOURCE = 'Owner statement 2026-11-11; wrrf.org/calendar'

SERIES_DAYS = [
    {'anchor': 'hardware', 'name': 'Hardware', 'icon': 'gear', 'date': '2026-11-21', 'venue': 'Maker Nexus',
     'city': 'Sunnyvale', 'start_time': '10 a.m.', 'end_time': '',
     'topics': 'Mechanical and electrical\nControl systems\nSoldering, wiring, and crimping\nDisassembly and debugging',
     'note': 'Hands-on sessions are highly encouraged.',
     'deadline_date': '2026-11-10', 'deadline_time': '12:00', 'source': SERIES_SOURCE},
    {'anchor': 'software', 'name': 'Software', 'icon': 'code', 'date': '2026-11-22', 'venue': 'Maker Nexus',
     'city': 'Sunnyvale', 'start_time': '10 a.m.', 'end_time': '',
     'topics': 'FRC programming languages\nDrive and auto programming\nVision\nGraphics, video, and animation software',
     'note': '', 'deadline_date': '2026-11-10', 'deadline_time': '12:00', 'source': SERIES_SOURCE},
    {'anchor': 'business', 'name': 'Business', 'icon': 'megaphone', 'date': '2026-12-06',
     'venue': 'Prospect High School', 'city': 'Saratoga', 'start_time': 'about 9 a.m.', 'end_time': '',
     'topics': 'Imagery and publicity\nOutreach\nFinance\nManagement and leadership',
     'note': '', 'deadline_date': '2026-11-17', 'deadline_time': '12:00', 'source': SERIES_SOURCE},
]
SERIES_DAY_SCHEMA = [
    {'name': 'anchor', 'label': 'Anchor (no # sign)', 'type': 'text'},
    {'name': 'name', 'label': 'Day theme', 'type': 'text'},
    {'name': 'icon', 'label': 'Icon name', 'type': 'text'},
    {'name': 'date', 'label': 'Date (YYYY-MM-DD)', 'type': 'text',
     'hint': 'The weekday, the date tile and the countdown are worked out from this.'},
    {'name': 'venue', 'label': 'Venue', 'type': 'text'},
    {'name': 'city', 'label': 'City', 'type': 'text'},
    {'name': 'start_time', 'label': 'Start time (for example 10 a.m.)', 'type': 'text'},
    {'name': 'end_time', 'label': 'End time (leave empty until it is set)', 'type': 'text'},
    {'name': 'topics', 'label': 'Topics, one per line', 'type': 'textarea'},
    {'name': 'note', 'label': 'One short note', 'type': 'text'},
    {'name': 'deadline_date', 'label': 'Proposal deadline date (YYYY-MM-DD)', 'type': 'text',
     'hint': 'Open or closed is worked out from this date and time in California time. Leave empty to hide the chip.'},
    {'name': 'deadline_time', 'label': 'Proposal deadline time (24-hour, for example 12:00)', 'type': 'text'},
    _sf('source', 'Source (staff only)'),
]

# Calendar rows (events table) for the three days: seed.py inserts them on a new database and migration 121 on an
# existing one. title, starts_on, ends_on, date_label, location, description, url, status, featured, sort, kind
SERIES_EVENTS = [
    ('WRRF Workshop Series 2026: Hardware Day', '2026-11-21', '2026-11-21', 'Saturday, November 21, 2026',
     'Maker Nexus, Sunnyvale, CA', 'Hands-on workshops on mechanical, electrical, and control systems.',
     '/conference', 'upcoming', 1, 1, 'conference'),
    ('WRRF Workshop Series 2026: Software Day', '2026-11-22', '2026-11-22', 'Sunday, November 22, 2026',
     'Maker Nexus, Sunnyvale, CA', 'Workshops on FRC programming, vision, and digital media.',
     '/conference', 'upcoming', 0, 1, 'conference'),
    ('WRRF Workshop Series 2026: Business Day', '2026-12-06', '2026-12-06', 'Sunday, December 6, 2026',
     'Prospect High School, Saratoga, CA', 'Workshops on outreach, publicity, finance, management, and leadership.',
     '/conference', 'upcoming', 0, 1, 'conference'),
]
OLD_UNDATED_TITLES = ('WRRF Conference', 'WRRF Conference 2026')

# ------------------------------------------------------------------------------------------- sessions
SESSION_SOURCE_2025 = 'https://wrrf.org/conference/sessions'
SESSION_SOURCE_2023 = 'https://wrrf.org/conference/2023/sessions'
TEAM_846_SOURCE = 'https://team846.github.io/workshops/wrrf'

# 2025: block, title (as published on wrrf.org), presenter (team, organization, or role), summary, topic,
# presenter names (staff only, adults listed on wrrf.org)
_S2025 = [
    ('Session 1', 'Decision-Making Processes: How to Improve Yours', 'Retired researcher and technology executive',
     'Decision making is more than brainstorming. Tools for cohesively evaluating and rating different decisions and solutions.',
     'Team management', 'Ceal Craig, Ph.D.'),
    ('Session 1', "Intermediate Onshape: Let's CAD a Drivetrain!", 'FRC 1967 mentor',
     'From a basic sketch to completed rails and gussets: variable studios, sketches, featurescripts, and drawings.',
     'Design and CAD', ''),
    ('Session 1', 'Match Strategy', 'FRC 1967 co-director',
     'Tactics for successful match play: lab drills, turning scouting data into a strong alliance, and recovering when everything goes sideways.',
     'Competition and awards', ''),
    ('Session 1', 'More than a Team: How to Build a FIRST Family', 'FRC 3256',
     'Student leadership within <em>FIRST</em> teams, and using that authority to build an inclusive team culture.',
     'Team management', ''),
    ('Session 1', 'Preparing for the Impact Presentation', 'FRC 649 mentor',
     'Presentation techniques for the Impact Award and tips for tackling Q&amp;A.', 'Competition and awards',
     ''),
    ('Session 2', 'Beautiful Brandards (Branding Standards) by the Boba Bots', 'FRC 253 (Boba Bots)',
     'Creating and maintaining a consistent team brand with color theory and graphic design.', 'Outreach and community',
     ''),
    ('Session 2', 'Electronics, Basic and Intermediate (1)', 'WRRF Board of Directors',
     "Electronics for robotics from the ground up: volts and amps, wire gauges, Ohm's Law, and the <em>FIRST</em> kit of parts.",
     'Electronics', 'Mike Schmit'),
    ('Session 2', 'Era of Physical AI and Robotics', 'NVIDIA',
     'How computer vision, vision-language models, and world foundation models are advancing physical AI.',
     'Vision and AI', 'Karthik Amirtharajan'),
    ('Session 2', 'Sticking to Deadlines and Delegating Work', 'FTC 6165',
     'Team management and organization, including visual management systems and management spreadsheets.',
     'Team management', ''),
    ('Lunch', 'Districts and AB 506 Q&A', 'Senior Regional Director for FIRST in Northern California',
     'An open, drop-in lunch session on how the District system works in California and what AB 506 means for teams.',
     'Competition and awards', 'Luan Heimlich'),
    ('Session 3', 'Avoiding Trainwrecks: Establishing Robust Training for FRC Teams', 'FRC 8033',
     'Three years of developing a training program: what worked, what did not, and the principles that transfer.',
     'Team management', ''),
    ('Session 3', 'Design Process and Prototyping', 'FRC 9470',
     'Planning, prototyping, CAD, build, and testing for FRC robots.', 'Design and CAD', ''),
    ('Session 3', 'Electronics, Basic and Intermediate (2)', 'WRRF Board of Directors',
     'A continuation of the Session 2 electronics workshop.', 'Electronics', 'Mike Schmit'),
    ('Session 3', 'FRC Coding Basics & Intro to Control Systems', 'FRC 192',
     'Subsystems and commands through open and closed loop control, PID tuning, feedforward, and sensors.',
     'Programming and controls', ''),
    ('Session 3', 'Printer Dissection', 'FRC 840',
     'Take apart an inkjet printer and see how its design choices apply to robotics.', 'Design and CAD', ''),
    ('Session 4', 'Bumpers 101', 'FRC 1967',
     'What bumpers are, ways to make them, and how to choose what is right for your team.', 'Build and fabrication',
     ''),
    ('Session 4', "Influencing Students' Careers", 'Retired researcher and technology executive',
     'Research on how FRC influences career decisions, including gender influences and influences for young students of color.',
     'Outreach and community', 'Ceal Craig, Ph.D.'),
    ('Session 4', 'Sensors, Electronics, and the CAN bus', 'FRC 846',
     'Diagnosing CAN bus issues, plus a tour of sensors and how they work.', 'Electronics', ''),
    ('Session 4', 'Storytelling and Strategy through Design and Media', 'WRRF Conference committee advisor',
     'Using layout and design elements to tell a consistent story across everything your team releases.',
     'Outreach and community', ''),
    ('Session 4', 'The Art and Science of Machining', 'FRC 100 mentor',
     'How cutting tools work, the machines that use them, the materials being machined, and useful rules of thumb.',
     'Build and fabrication', ''),
    ('Session 5', 'Challenges of Starting a FRC Team', 'FRC 2643 and 10059 mentor',
     'Obstacles to starting a team: students, mentors, teachers and administrators, funding, meeting space, and equipment.',
     'Team management', ''),
    ('Session 5', "Dean's List Panel", 'An FRC 253 mentor with student panelists from FRC 2813, 840, 5026, and 253',
     "Dean's List Finalists share how they applied, interviewed, and stood out as student leaders.",
     'Competition and awards', ''),
    ('Session 5', 'From Manual to Meta: Developing Strategy from Day 1', 'FRC 1967 co-director',
     "Turning each year's challenge into competitive objectives, and checking whether they are the right ones.",
     'Competition and awards', ''),
    ('Session 5', 'Introduction to Vision', 'FRC 8033',
     'Approaches and tools for vision and pose estimation in FRC, integration, and common pitfalls.', 'Vision and AI',
     ''),
    ('Session 5', 'Troubleshooting FIRST', 'FRC 1967 programming mentor',
     'A systematic process for narrowing down robot failures, drawn from decades of troubleshooting.', 'Electronics',
     ''),
    ('Session 6', 'Detecting Game Pieces with Vision', 'FRC 846',
     'Two methods for detecting and locating game pieces with a camera, with a live demonstration.', 'Vision and AI',
     ''),
    ('Session 6', 'From Idea to Impact: Building Outreach Projects that Last', 'FRC 1868',
     'Starting an outreach initiative from the ground up and getting team members involved.',
     'Outreach and community', ''),
    ('Session 6', 'Simulation and Automated Testing', 'FRC 6238',
     'Simulation with WPILib, unit testing, mocks, and folding testing into your development process.',
     'Programming and controls', ''),
    ('Session 6', 'University-Level Robotics', 'SJSU Robotics',
     'The University Rover Challenge, the design process, and robotics safety.', 'Outreach and community', ''),
    ('Session 6', "Will You Want a Pneumatic System on Your 2026 FRC 'Bot?", 'FRC 2643 robot inspector and mentor',
     'A complete FRC pneumatic system demonstrated and explained, with guidance on when pneumatics beat electric motors.',
     'Build and fabrication', ''),
]

SESSIONS_2025 = [
    {'block': b, 'title': t, 'presenter': p, 'summary': s, 'topic': k, 'presenter_names': n,
     'source': SESSION_SOURCE_2025, 'staff_note': ('Also confirmed on the FRC 253 team site.' if 'Brandards' in t else '')}
    for b, t, p, s, k, n in _S2025]

LUNCH_BLOCK = 'lunch'      # the lunch Q&A row is listed with the sessions but is not a talk or workshop
# The ONE count of 2025 sessions: the list minus the lunch Q&A. Pages read it through {sessions} tokens or the
# session_count() helpers, and the starting copy that cannot hold a token (home tile, calendar row, About
# timeline, Resources card) formats it from here, so it is typed nowhere.
SESSIONS_2025_COUNT = sum(1 for r in SESSIONS_2025 if r['block'].strip().lower() != LUNCH_BLOCK)

SESSION_2025_SCHEMA = [
    {'name': 'block', 'label': 'Block (must match a Step name in the schedule)', 'type': 'text'},
    {'name': 'title', 'label': 'Title, exactly as published', 'type': 'text'},
    {'name': 'presenter', 'label': 'Team or organization (or the role where there is no team)', 'type': 'text',
     'hint': 'Never a person\'s name: names go in the staff-only field below.'},
    {'name': 'summary', 'label': 'Summary', 'type': 'html'},
    {'name': 'topic', 'label': 'Topic filter (one name from the topic filters list)', 'type': 'text'},
    _sf('presenter_names', 'Presenter names (staff only)', 'textarea'),
    _sf('source', 'Source (staff only)'),
    _sf('staff_note', 'Staff note (staff only)', 'textarea'),
]

# Every other year's sessions: year, block, time, date, title, presenter, duration, topic, show, names, source, note
_ARCHIVE_SESSIONS = [
    # ---- WRRF Conference 2023 (wrrf.org/conference/2023/sessions; presenters not recorded)
    ('2023', 'Session 1', '9:40 to 11:10 a.m.', 'From Manual to Meta: Developing Strategy from Day 1', 'Competition and awards'),
    ('2023', 'Session 1', '9:40 to 11:10 a.m.', 'Getting Started with Git and PRs', 'Programming and controls'),
    ('2023', 'Session 1', '9:40 to 11:10 a.m.', "Let's CAD a Drivetrain!", 'Design and CAD'),
    ('2023', 'Session 1', '9:40 to 11:10 a.m.', 'Outreach Presentation Techniques', 'Outreach and community'),
    ('2023', 'Session 1', '9:40 to 11:10 a.m.', 'Printer Dissection', 'Design and CAD'),
    ('2023', 'Session 2', '11:20 a.m. to 12:20 p.m.', 'Automatic Coffee Purchasing - Scaling Autonomy', 'Programming and controls'),
    ('2023', 'Session 2', '11:20 a.m. to 12:20 p.m.', 'Introduction to Robot Subsystems: Electrical & Pneumatics', 'Electronics'),
    ('2023', 'Session 2', '11:20 a.m. to 12:20 p.m.',
     'Machining by the Numbers - Quantitative Rules of Thumb and the Reasons Behind Them', 'Build and fabrication'),
    ('2023', 'Session 2', '11:20 a.m. to 12:20 p.m.', 'Introduction to 3D Printing', 'Build and fabrication'),
    ('2023', 'Session 2', '11:20 a.m. to 12:20 p.m.', 'Women in STEM Town Hall', 'Outreach and community'),
    ('2023', 'Session 3', '1 to 2:30 p.m.', 'Basic Electronics', 'Electronics'),
    ('2023', 'Session 3', '1 to 2:30 p.m.', 'Intermediate/Advanced Design Principles', 'Design and CAD'),
    ('2023', 'Session 3', '1 to 2:30 p.m.', 'Team Organization and Sustainability', 'Team management'),
    ('2023', 'Session 4', '2:40 to 3:40 p.m.', 'Intermediate Electronics', 'Electronics'),
    ('2023', 'Session 4', '2:40 to 3:40 p.m.', 'Introduction to Robot Subsystems: Drivetrain, Sensors, and Electronics',
     'Build and fabrication'),
    ('2023', 'Session 4', '2:40 to 3:40 p.m.', 'Welcome to the Internet - A Guide to FRC Online', 'Outreach and community'),
    ('2023', 'Session 5', '3:50 to 4:50 p.m.',
     'Effective Top-Down Design in OnShape for FRC: Mastersketching and KrayonCAD', 'Design and CAD'),
    ('2023', 'Session 5', '3:50 to 4:50 p.m.', 'Introduction to Controls (PID and Feedforward)', 'Programming and controls'),
    ('2023', 'Session 5', '3:50 to 4:50 p.m.', 'Leveraging Advances in AI and Machine Learning for your Robot', 'Vision and AI'),
]

ARCHIVE_SESSIONS = [
    {'year': y, 'block': b, 'time': tm, 'date': '', 'title': t, 'presenter': '', 'duration': '', 'topic': k,
     'show': 'on', 'presenter_names': '', 'source': SESSION_SOURCE_2023,
     'staff_note': ('Published as 11:20pm-12:20pm; the lunch at 12:20 shows it was a morning block (owner decision).'
                    if b == 'Session 2' else '')}
    for y, b, tm, t, k in _ARCHIVE_SESSIONS]


def _ws(year, day, title, presenter, duration, topic, show='on', note='', source=TEAM_846_SOURCE):
    return {'year': year, 'block': '', 'time': '', 'date': day, 'title': title, 'presenter': presenter,
            'duration': duration, 'topic': topic, 'show': show, 'presenter_names': '', 'source': source,
            'staff_note': note}


ARCHIVE_SESSIONS += [
    _ws('2014', '2014-12-13', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846) students', '2 hours',
        'Build and fabrication', note='Aimed at rookie members, per the team site.'),
    _ws('2014', '2014-12-13', 'DC Permanent Magnet Motors', '', '2 hours', 'Electronics',
        note='Listed on the Lynbrook Robotics (FRC 846) team site; presenter not stated.'),
    _ws('2014', '', 'Throwing Balls and other stuff', '', '2 hours', 'Build and fabrication', show='off',
        note='Undated on the source; only a Dec2014 file name links it to this event. Staff only until confirmed.'),
    _ws('2013', '2013-12-14', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846) students', '2.5 hours',
        'Build and fabrication', note='Listed as the 2013 version.'),
    _ws('2013', '2013-12-14', 'Introduction to CAD with Autodesk Inventor', 'Lynbrook Robotics (FRC 846) students',
        '5 hours in total', 'Design and CAD',
        note='Also in the team newsletter: https://team846.github.io/uploads/newsletters/winter13.pdf'),
    _ws('2012', '2012-12-08', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846) students', '2.75 hours',
        'Build and fabrication'),
    _ws('2011', '2011-12-10', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846)', '2.75 hours',
        'Build and fabrication', note='Listed as the 2011 version, per the team site.'),
    _ws('2011', '2011-12-10', 'DC Permanent Magnet Motors', '', '', 'Electronics',
        note='Listed as the 2011 version; presenter and length not stated.'),
    _ws('2010', '2010-12-11', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846) students', '2.75 hours',
        'Build and fabrication', note='Listed as the 2010 version.'),
    _ws('2010', '2010-12-11', "Feedback Control for your Robot's Drivetrain", 'Lynbrook Robotics (FRC 846) mentor',
        '1.5 hours', 'Programming and controls',
        note='Covers dynamic braking for turning, motor velocity control, and basic stability in control loops.'),
    _ws('2009', '2009-12-05', 'Basic Control Systems', 'Lynbrook Robotics (FRC 846) mentor', '',
        'Programming and controls'),
    _ws('2009', '', 'A Tutorial Winch Design', '', '', 'Build and fabrication', show='off',
        note='No date or presenter; only the file name suggests December 2009. Staff only until confirmed.'),
    _ws('2008', '2008-09-27', 'Introduction to Robot Subsystems', 'Lynbrook Robotics (FRC 846) students', '',
        'Build and fabrication'),
    _ws('2007', '2007-09-15', 'PWM Motor Control with IFI Robotics Victor884 Electronic Speed Controller', '', '',
        'Electronics', show='off', note='9/15/2007 is the presentation date on the team site, not a confirmed WRRF event date.'),
    _ws('2005', '2005-11-12', 'How to Get Started Programming the EDU/VEX/FRC Robot Controllers',
        'FRC 846 parent mentor', '', 'Programming and controls', show='off',
        note='Handout byline: FRC Team 846, Lynbrook High School. Team site lists it as presented 11/2005.',
        source='https://team846.github.io/resourcefiles/How%20to%20Get%20Started%20Programming%20the%20EDU.pdf'),
]

ARCHIVE_SESSION_SCHEMA = [
    {'name': 'year', 'label': 'Year (must match a row in the years list)', 'type': 'text'},
    {'name': 'block', 'label': 'Block (for example Session 1; empty for a Workshops session)', 'type': 'text'},
    {'name': 'time', 'label': 'Block time (for example 9:40 to 11:10 a.m.)', 'type': 'text'},
    {'name': 'date', 'label': 'Date given (YYYY-MM-DD, staff reference)', 'type': 'text', 'staff_only': True,
     'hint': 'Staff only: never shown on the website.'},
    {'name': 'title', 'label': 'Title, exactly as published', 'type': 'text'},
    {'name': 'presenter', 'label': 'Team or organization (or the role where there is no team)', 'type': 'text',
     'hint': 'Never a person\'s name: names go in the staff-only field below.'},
    {'name': 'duration', 'label': 'Length (for example 2 hours)', 'type': 'text'},
    {'name': 'topic', 'label': 'Topic filter (one name from the topic filters list)', 'type': 'text'},
    {'name': 'show', 'label': 'Show on the website', 'type': 'toggle'},
    _sf('presenter_names', 'Presenter names (staff only)', 'textarea'),
    _sf('source', 'Source (staff only)'),
    _sf('staff_note', 'Staff note (staff only)', 'textarea'),
]

# ------------------------------------------------------------------------------------------- years
def _year(**kw) -> dict:
    row = {k: '' for k, *_ in ARCHIVE_FIELDS}
    row.update(kw)
    row['show'] = kw.get('show', 'on')
    return row


ARCHIVE_FIELDS = [
    # name, label, type, staff_only
    ('year', 'Year', 'text', False),
    ('series', 'Series (conference or workshops)', 'text', False),
    ('name', 'Event name', 'text', False),
    ('status', 'Status (held or cancelled)', 'text', False),
    ('dates', 'Dates as shown (for example Sunday, December 3, 2023)', 'text', False),
    ('venue', 'Venue', 'text', False),
    ('city', 'City', 'text', False),
    ('state', 'State (two letters)', 'text', False),
    ('host', 'Host (only when a source names one)', 'text', False),
    ('organizer', 'Organizer', 'text', False),
    ('format', 'Format (one or two short sentences)', 'textarea', False),
    ('theme', 'Theme (only when stated)', 'text', False),
    ('notes', 'Notes', 'textarea', False),
    ('page', 'Year page link', 'url', False),
    ('show', 'Show on the website', 'toggle', False),
    ('start', 'First day (YYYY-MM-DD, staff reference)', 'text', True),
    ('sources', 'Sources, one per line: field | link (staff only)', 'textarea', True),
    ('checked_on', 'Last checked (staff only)', 'text', True),
    ('staff_notes', 'Staff notes (staff only)', 'textarea', True),
]
ARCHIVE_SCHEMA = [({'name': n, 'label': lbl, 'type': t, 'staff_only': True, 'hint': 'Staff only: never shown on the website.'}
                   if so else {'name': n, 'label': lbl, 'type': t}) for n, lbl, t, so in ARCHIVE_FIELDS]

_T846 = 'dates | ' + TEAM_846_SOURCE + '\nsessions | ' + TEAM_846_SOURCE
_NO_CITY = ('City and state left empty: the only location statement (annual WRRF Robotics Workshops in San Jose, CA, '
            'on the FRC 846 site) is not tied to any one year.')

ARCHIVE_YEARS = [
    _year(year='2025', series='conference', name='WRRF Conference 2025', status='held', dates='Sunday, September 7, 2025',
          venue='Notre Dame High School', city='San Jose', state='CA',
          format='One day, in person: six session blocks of workshops and panels, plus a lunch Q&A. $5 per person; volunteers free.',
          page='/conference/2025', start='2025-09-07',
          sources=('dates, venue, city, state | https://wrrf.org/conference\nformat | https://wrrf.org/conference/attend\n'
                   'sessions | https://wrrf.org/conference/sessions\nvenue | Conference Playbook (WRRF library)'),
          checked_on='2026-11-11',
          staff_notes=('Street address 596 South Second Street; check-in at Manley Hall. Not recorded or livestreamed. '
                       'Zero Waste Silicon Valley supplied an e-waste bin. Notre Dame is named as venue, not host. '
                       'Confidence: high.')),
    _year(year='2024', series='conference', name='WRRF Conference 2024', status='held', dates='Sunday, November 10, 2024',
          venue='Santa Clara University', city='Santa Clara', state='CA', start='2024-11-10',
          sources='dates, venue, city, state | https://wrrf.org/conference/2024', checked_on='2026-11-11',
          staff_notes=('Only the thank-you page survives on wrrf.org. Session records are lost: show date and venue only '
                       '(owner decision). Lead: Wayback snapshot of the 2024 sessions page. Confidence: medium.')),
    _year(year='2023', series='conference', name='WRRF Conference 2023', status='held', dates='Sunday, December 3, 2023',
          venue='Notre Dame High School', city='San Jose', state='CA', host='FRC Team 1967', organizer='WRRF',
          format='One day, in person: an opening, five session blocks, lunch, and a closing. $5 per attendee; volunteers free.',
          start='2023-12-03',
          sources=('dates, venue, city, state | https://wrrf.org/conference/2023\nformat | https://wrrf.org/conference/2023/attend\n'
                   'sessions | https://wrrf.org/conference/2023/sessions\nhost | https://groups.google.com/g/hbrobotics/c/Ap-FoLVEgd8\n'
                   'host, organizer | owner decision 2026-11-11'),
          checked_on='2026-11-11',
          staff_notes=('Learning Commons, Manley Hall, 596 South Second Street. Check-in 8:30 a.m., closing 5 p.m. '
                       'Presenter names appear on wrrf.org but were not recorded (adult status unconfirmed). Confidence: high.')),
    _year(year='2014', series='workshops', name='WRRF Robotics Workshops 2014', status='held', dates='December 13, 2014',
          start='2014-12-13', sources=_T846, checked_on='2026-11-11',
          staff_notes='Date is the presentation date of two sessions on one team archive page. ' + _NO_CITY + ' Confidence: low.'),
    _year(year='2013', series='workshops', name='WRRF Robotics Workshops 2013', status='held', dates='December 14, 2013',
          format='Lynbrook Robotics students taught two introductory classes, Robot Subsystems and CAD, open to neighboring teams.',
          start='2013-12-14',
          sources=_T846 + '\nformat | https://team846.github.io/uploads/newsletters/winter13.pdf', checked_on='2026-11-11',
          staff_notes=('An unopened CA FIRST blog entry lists a December 14 WRRF Workshops at Santa Clara University '
                       '(https://cafirst.org/page/17/?p=info). ' + _NO_CITY + ' Confidence: medium.')),
    _year(year='2012', series='workshops', name='WRRF Robotics Workshops 2012', status='held', dates='December 8, 2012',
          start='2012-12-08', sources=_T846, checked_on='2026-11-11',
          staff_notes='Date is the presentation date of the one session on record. ' + _NO_CITY + ' Confidence: low.'),
    _year(year='2011', series='workshops', name='WRRF Robotics Workshops 2011', status='held', dates='December 10, 2011',
          start='2011-12-10', sources=_T846, checked_on='2026-11-11',
          staff_notes='Date is the presentation date of both sessions on record. ' + _NO_CITY + ' Confidence: low.'),
    _year(year='2010', series='workshops', name='WRRF Robotics Workshops 2010', status='held', dates='December 11, 2010',
          start='2010-12-11', sources=_T846, checked_on='2026-11-11',
          staff_notes='Date is the presentation date of both sessions on record. ' + _NO_CITY + ' Confidence: low.'),
    _year(year='2009', series='workshops', name='WRRF Robotics Workshops 2009', status='held', dates='December 5, 2009',
          start='2009-12-05', sources=_T846, checked_on='2026-11-11',
          staff_notes='Date is the presentation date of one session; event length not stated. ' + _NO_CITY + ' Confidence: low.'),
    _year(year='2008', series='workshops', name='Fall 2008 Workshops', status='held', dates='September 27, 2008',
          start='2008-09-27',
          sources=('name, dates | https://www.chiefdelphi.com/uploads/default/original/3X/3/5/35ace7a40fcbbc2a9365d4208b871a9b334d3c23.pdf\n'
                   + _T846),
          checked_on='2026-11-11',
          staff_notes=('Name and date from the WRRF CalGames 2008 flyer schedule (on Chief Delphi); the team site confirms '
                       'the date. The flyer address is a mailing address, not a venue. ' + _NO_CITY + ' Confidence: medium.')),
    _year(year='2007', series='workshops', name='WRRF Robotics Workshops 2007', show='off',
          sources='sessions | ' + TEAM_846_SOURCE, checked_on='2026-11-11',
          staff_notes=('Staff only (owner decision): not confirmed by WRRF. Keep hidden until WRRF or a second source '
                       'confirms a 2007 workshop day. Confidence: very low.')),
    _year(year='2005', series='workshops', name='WRRF Workshop 2005', dates='November 12, 2005', show='off',
          theme='Programming the EDU, VEX, and FRC robot controllers in C', start='2005-11-12',
          sources=('dates, theme, sessions | https://team846.github.io/resourcefiles/How%20to%20Get%20Started%20Programming%20the%20EDU.pdf\n'
                   'sessions | ' + TEAM_846_SOURCE),
          checked_on='2026-11-11',
          staff_notes=('Staff only (owner decision). Earliest dated WRRF workshop on record; the date is printed in the '
                       'handout footers. No WRRF page confirms it. Confidence: low.')),
]

# The years list as it was before the 2024 row gained its weekday ("November 10, 2024"): content SUPERSEDED lists it,
# so a stored list that still equals it moves to the current default.
OLD_ARCHIVE_YEARS_NO_WEEKDAY = [dict(r, dates='November 10, 2024') if r['year'] == '2024' else dict(r)
                                for r in ARCHIVE_YEARS]

# ------------------------------------------------------------------------------------------- 2025 committee
COMMITTEE_2025 = [
    {'group': 'Co-Chairs', 'detail': 'FRC 1967 alum', 'name_staff': ''},
    {'group': 'Co-Chairs', 'detail': 'FRC 2643 alum', 'name_staff': ''},
    {'group': 'Co-Chairs', 'detail': 'FRC 649 alum', 'name_staff': ''},
    {'group': 'Co-Chairs', 'detail': 'FRC 972', 'name_staff': ''},
    {'group': 'Advisor', 'detail': 'Former planning committee co-chair', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 840', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 972', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 253', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 3256', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 2643', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 846', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 766', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 649 alum', 'name_staff': ''},
    {'group': 'Members', 'detail': 'FRC 2135', 'name_staff': ''},
]
COMMITTEE_SCHEMA = [{'name': 'group', 'label': 'Group (Co-Chairs, Advisor, Members)', 'type': 'text'},
                    {'name': 'detail', 'label': 'Team or role (shown)', 'type': 'text'},
                    _sf('name_staff', 'Name (staff only)')]

# ------------------------------------------------------------------------------------------- earlier defaults
# The defaults these lists had before this release. Migration 121 treats a stored list that still equals one of
# them as untouched (it moves to the new default); anything else is staff work and is only reshaped, never replaced.
# None: that value is not kept here. OLD_COLUMN_SHA256 covers the whole column (every row's value, joined by newlines).
OLD_COLUMN_SHA256 = {'speaker': '8bbba9549c03669cb414e181d3e6b1aeee4e42aa3d49a5b02fbf16af841f5805',
                     'name': 'bdce9900d3c2acd4073c19b9278ff48a99a2f0b8ac037f058aa8673faa8a74b5'}
OLD_SESSIONS_2025 = [
    ('Session 1', 'Decision-Making Processes: How to Improve Yours',
     'Ceal Craig, Ph.D., retired researcher and technology executive',
     'Decision making is more than brainstorming. Tools for cohesively evaluating and rating different decisions and solutions.',
     'Team management'),
    ('Session 1', 'Intermediate Onshape: Let&rsquo;s CAD a Drivetrain!', None,
     'From a basic sketch to completed rails and gussets: variable studios, sketches, featurescripts and drawings.',
     'Technical'),
    ('Session 1', 'Match Strategy', None,
     'Tactics for successful match play: lab drills, turning scouting data into a strong alliance, and recovering when everything goes sideways.',
     'Competition and awards'),
    ('Session 1', 'More than a Team: How to Build a <em>FIRST</em>&reg; Family', None,
     'Student leadership within <em>FIRST</em> teams, and using that authority to build an inclusive team culture.',
     'Team management'),
    ('Session 1', 'Preparing for the Impact Presentation', None,
     'Presentation techniques for the Impact Award and tips for tackling Q&amp;A.', 'Competition and awards'),
    ('Session 2', 'Beautiful Brandards by the Boba Bots', 'FRC 253',
     'Creating and maintaining a consistent team brand with color theory and graphic design.', 'Team management'),
    ('Session 2', 'Electronics, Basic and Intermediate (1)', 'Mike Schmit, WRRF Board of Directors',
     'Electronics for robotics from the ground up: volts and amps, wire gauges, Ohm&rsquo;s Law and the <em>FIRST</em> kit of parts.',
     'Technical'),
    ('Session 2', 'Era of Physical AI and Robotics', 'Karthik Amirtharajan, NVIDIA',
     'How computer vision, vision-language models and world foundation models are advancing physical AI.', 'Technical'),
    ('Session 2', 'Sticking to Deadlines and Delegating Work', 'FTC 6165',
     'Team management and organization, including visual management systems and management spreadsheets.',
     'Team management'),
    ('Lunch', 'Districts and AB 506 Q&amp;A', 'Luan Heimlich, Senior Regional Director',
     'An open lunch session on how the District system works in California and what AB 506 means for teams. Led for <em>FIRST</em> in Northern California. No registration was required.',
     'Competition and awards'),
    ('Session 3', 'Avoiding Trainwrecks: Establishing Robust Training', None,
     'Three years of developing a training program: what worked, what did not and the principles that transfer.',
     'Team management'),
    ('Session 3', 'Design Process and Prototyping', None,
     'Planning, prototyping, CAD, build and testing for FRC robots.', 'Technical'),
    ('Session 3', 'Electronics, Basic and Intermediate (2)', 'Mike Schmit, WRRF Board of Directors',
     'A continuation of the Session 2 electronics workshop.', 'Technical'),
    ('Session 3', 'FRC Coding Basics and Intro to Control Systems', None,
     'Subsystems and commands through open and closed loop control, PID tuning, feedforward and sensors.', 'Technical'),
    ('Session 3', 'Printer Dissection', 'FRC 840',
     'Take apart an inkjet printer and see how its design choices apply to robotics.', 'Technical'),
    ('Session 4', 'Bumpers 101', None,
     'What bumpers are, ways to make them and how to choose what is right for your team.', 'Technical'),
    ('Session 4', 'Influencing Students&rsquo; Careers', 'Ceal Craig, Ph.D.',
     'Research on how FRC influences career decisions, including gender influences and influences for young students of color.',
     'Outreach and community'),
    ('Session 4', 'Sensors, Electronics and the CAN Bus', 'FRC 846',
     'Diagnosing CAN bus issues, plus a tour of sensors and how they work.', 'Technical'),
    ('Session 4', 'Storytelling and Strategy through Design and Media', None,
     'Using layout and design elements to tell a consistent story across everything your team releases.',
     'Team management'),
    ('Session 4', 'The Art and Science of Machining', None,
     'How cutting tools work, the machines that use them, the materials being machined and useful rules of thumb.',
     'Technical'),
    ('Session 5', 'Challenges of Starting a FRC Team', None,
     'Obstacles to starting a team: students, mentors, teachers and administrators, funding, meeting space and equipment.',
     'Outreach and community'),
    ('Session 5', 'Dean&rsquo;s List Panel', None,
     'Dean&rsquo;s List Finalists share how they applied, interviewed and stood out as student leaders.',
     'Competition and awards'),
    ('Session 5', 'From Manual to Meta: Developing Strategy from Day 1', None,
     'Turning each year&rsquo;s challenge into competitive objectives, and checking whether they are the right ones.',
     'Competition and awards'),
    ('Session 5', 'Introduction to Vision', None,
     'Approaches and tools for vision and pose estimation in FRC, integration and common pitfalls.', 'Technical'),
    ('Session 5', 'Troubleshooting <em>FIRST</em>', None,
     'A systematic process for narrowing down robot failures, drawn from decades of troubleshooting.', 'Technical'),
    ('Session 6', 'Detecting Game Pieces with Vision', 'FRC 846',
     'Two methods for detecting and locating game pieces with a camera, with a live demonstration.', 'Technical'),
    ('Session 6', 'From Idea to Impact: Building Outreach Projects that Last', 'FRC 1868',
     'Starting an outreach initiative from the ground up and getting team members involved.',
     'Outreach and community'),
    ('Session 6', 'Simulation and Automated Testing', None,
     'Simulation with WPILib, unit testing, mocks and folding testing into your development process.', 'Technical'),
    ('Session 6', 'University-Level Robotics', 'SJSU Robotics',
     'The University Rover Challenge, the design process and robotics safety.', 'Technical'),
    ('Session 6', 'Will You Want a Pneumatic System on Your 2026 FRC Bot?',
     None,
     'A complete FRC pneumatic system demonstrated and explained, with guidance on when pneumatics beat electric motors.',
     'Technical'),
]
OLD_SESSIONS_2025_ROWS = [{'block': b, 'title': t, 'speaker': s, 'summary': d, 'track': k}
                          for b, t, s, d, k in OLD_SESSIONS_2025]
OLD_COMMITTEE_ROWS = [{'group': r['group'], 'name': r['name_staff'] or None,
                       'detail': r['detail']} for r in COMMITTEE_2025]
OLD_ARCHIVE_YEARS = [
    {'year': '2025', 'status': 'held', 'dates': 'September 7, 2025', 'venue': 'Notre Dame High School, San Jose',
     'notes': 'Six session blocks with {sessions} presentations and workshops, plus a Districts and AB 506 Q&A.',
     'page': '/conference/2025'},
    {'year': '2024', 'status': '', 'dates': '', 'venue': '', 'notes': '', 'page': ''},
    {'year': '2023', 'status': '', 'dates': '', 'venue': '', 'notes': '', 'page': ''},
]


# ------------------------------------------------------------------------------------------- time
def site_now() -> datetime:
    """The current instant (timezone aware). Tests, and staff checking a page as it will look on another day, set
    app.config['WRRF_NOW'] (or the WRRF_NOW variable outside production) to an ISO date-time."""
    value = None
    try:
        from flask import current_app
        value = current_app.config.get('WRRF_NOW')
    except RuntimeError:
        value = None
    if not value and os.environ.get('WRRF_ENV', '').lower() != 'production':
        value = os.environ.get('WRRF_NOW') or None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip())
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=_pacific_tz(parsed.date()))
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _pacific_tz(day: date) -> timezone:
    from ..views import pacific_offset   # California rules written out: no time zone database needed
    sign, hh, mm = pacific_offset(day)[0], int(pacific_offset(day)[1:3]), int(pacific_offset(day)[4:6])
    delta = timedelta(hours=hh, minutes=mm)
    return timezone(-delta if sign == '-' else delta)


def pacific_today(now: datetime | None = None) -> date:
    now = now or site_now()
    utc = now.astimezone(timezone.utc)
    guess = utc.date()
    return (utc.astimezone(_pacific_tz(guess))).date()


def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value or '').strip()[:10])
    except ValueError:
        return None


_CLOCK = re.compile(r'(?i)\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\b\.?')


def parse_clock(text: str, default: str = '09:00') -> str:
    """'10 a.m.' -> '10:00'; 'About 9 a.m.' -> '09:00'; 'noon' -> '12:00'; '13:30' -> '13:30'."""
    text = str(text or '').strip()
    if re.search(r'(?i)\bnoon\b', text):
        return '12:00'
    m = _CLOCK.search(text)
    if m:
        h, mins = int(m.group(1)) % 12, int(m.group(2) or 0)
        if m.group(3).lower() == 'p':
            h += 12
        return f'{h:02d}:{mins:02d}'
    m = re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b', text)
    if m:
        return f'{int(m.group(1)):02d}:{m.group(2)}'
    return default


def clock_words(hhmm: str) -> str:
    """'12:00' -> 'noon'; '17:00' -> '5 p.m.'; '09:30' -> '9:30 a.m.'."""
    m = re.match(r'^\s*(\d{1,2}):(\d{2})', str(hhmm or ''))
    if not m:
        return ''
    h, mins = int(m.group(1)), int(m.group(2))
    if h == 12 and mins == 0:
        return 'noon'
    if h == 0 and mins == 0:
        return 'midnight'
    suffix = 'a.m.' if h < 12 else 'p.m.'
    h12 = h % 12 or 12
    return f'{h12}:{mins:02d} {suffix}' if mins else f'{h12} {suffix}'


def instant(day: date, hhmm: str) -> datetime:
    h, m = (int(x) for x in parse_clock(hhmm, '12:00').split(':'))
    return datetime(day.year, day.month, day.day, h, m, tzinfo=_pacific_tz(day))


def long_date(day: date, weekday: bool = True) -> str:
    text = f'{MONTHS[day.month - 1]} {day.day}, {day.year}'
    return f'{WEEKDAYS[day.weekday()]}, {text}' if weekday else text


def deadline_status(day_value, time_value, now: datetime | None = None) -> dict:
    """{'state': 'open' | 'closed' | '', 'until': 'November 17 at noon', 'iso': instant}. Worked out from the date
    and time staff typed and the site time zone (America/Los_Angeles); never typed as a status."""
    day = parse_day(day_value)
    if not day:
        return {'state': '', 'until': '', 'iso': ''}
    when = instant(day, time_value or '12:00')
    now = now or site_now()
    words = clock_words(parse_clock(time_value or '12:00', '12:00'))
    return {'state': 'open' if now < when else 'closed', 'until': f'{MONTHS[day.month - 1]} {day.day} at {words}',
            'iso': when.isoformat()}


# ------------------------------------------------------------------------------------------- readers
def _lists() -> dict:
    try:
        from ..content_store import get_lists
        return get_lists()
    except Exception:
        return {}


def topics(lists: dict | None = None) -> list[dict]:
    """The shared topic filters, in staff order: label, key (filter value), icon, color (a brand accent)."""
    rows = (lists if lists is not None else _lists()).get('conference_topics')
    rows = TOPICS if rows is None else rows
    out, seen = [], set()
    for r in rows:
        label = str((r or {}).get('label') or '').strip()
        key = slug(label)
        if not key or key in seen:
            continue
        seen.add(key)
        color = str(r.get('color') or '').strip().lower()
        if color not in TOPIC_COLORS:      # nothing typed (or a word that is not a brand accent): by position in the list
            color = TOPIC_COLORS[len(out) % len(TOPIC_COLORS)]
        out.append({'label': label, 'key': key, 'icon': str(r.get('icon') or '').strip() or 'star', 'color': color})
    return out


def day_end(day: date, end_time: str = '') -> datetime:
    """When a workshop day stops counting as "Happening now". A typed end time is used as it is. While the end time
    is still to be announced (empty), the day stays live until 23:59 Pacific time that day: no end is invented, so
    the countdown never calls a day over while people may still be there."""
    return instant(day, parse_clock(end_time, '23:59') if str(end_time or '').strip() else '23:59')


def series_over(days: list[dict]) -> bool:
    """True once every dated day of the series is behind us (the day after the last one, California time): the
    pages then show the series as past and switch off sign-ups. False while any day is today or ahead, and when no
    day has a date."""
    dated = [d for d in days if d.get('day')]
    return bool(dated) and all(d['past'] for d in dated)


def proposals_closed(days: list[dict]) -> bool:
    """True once no day still takes workshop proposals: every day that is not yet past has a proposal deadline and
    that deadline has passed (California time), which includes the time after the whole series. False while any
    coming day is open or has no deadline typed, and when no day has a deadline at all, so the Present card, the
    hero button, and the Call for Presenters menu row never say "closed" on a guess."""
    if not any((d.get('deadline') or {}).get('state') for d in days):
        return False
    return all((d.get('deadline') or {}).get('state') == 'closed' for d in days if not d.get('past'))


def series_days(lists: dict | None = None, now: datetime | None = None) -> list[dict]:
    """The Workshop Series days with everything a card needs worked out: weekday, date tile, deadline state."""
    rows = (lists if lists is not None else _lists()).get('conference_series_days')
    rows = SERIES_DAYS if rows is None else rows
    now = now or site_now()
    today = pacific_today(now)
    out = []
    for r in rows:
        r = {k: str(v or '').strip() for k, v in (r or {}).items()}
        day = parse_day(r.get('date'))
        if not (r.get('name') or day):
            continue
        start_clock = parse_clock(r.get('start_time'), '09:00')
        item = dict(r)
        item.update({
            'day': day, 'label': long_date(day) if day else '',
            'weekday': WEEKDAYS[day.weekday()] if day else '', 'date_words': long_date(day, False) if day else '',
            'weekday_short': WEEKDAYS[day.weekday()][:3] if day else '', 'month_short': MONTHS[day.month - 1][:3] if day else '',
            'day_number': str(day.day) if day else '', 'iso': day.isoformat() if day else '',
            'past': bool(day and day < today), 'topic_list': [t.strip() for t in (r.get('topics') or '').splitlines() if t.strip()],
            'deadline': deadline_status(r.get('deadline_date'), r.get('deadline_time'), now),
            'start_iso': instant(day, start_clock).isoformat() if day else '',
            'end_iso': day_end(day, r.get('end_time')).isoformat() if day else '',
            'place': ', '.join(x for x in (r.get('venue'), r.get('city')) if x),
        })
        out.append(item)
    return out


def event_instants(ev: dict | None, lists: dict | None = None) -> dict | None:
    """{'start', 'end'} for data-countdown when a one-day events row stands for a Workshop Series day (same date):
    the day's own start time and day_end, the instants the Conference page counts to. Home and the Calendar use it
    so the three pages show the same countdown and switch to "Happening now" in the same minute. None for every
    other event (the caller keeps its all-day instants)."""
    start = parse_day((ev or {}).get('starts_on'))
    if not start or (parse_day(ev.get('ends_on')) or start) != start:
        return None
    for d in series_days(lists):
        if d.get('day') == start and d.get('start_iso') and d.get('end_iso'):
            return {'start': d['start_iso'], 'end': d['end_iso']}
    return None


def first_upcoming_day(days: list[dict], now: datetime | None = None) -> dict | None:
    today = pacific_today(now)
    dated = sorted((d for d in days if d['day'] and d['day'] >= today), key=lambda d: d['day'])
    return dated[0] if dated else None


def day_is_on(day: dict | None, now: datetime | None = None) -> bool:
    """True while a workshop day is running (from its start to day_end), the window the countdown calls
    "Happening now". The overview uses it so the card in the page head reads "Today" without waiting for the script."""
    if not day or not day.get('start_iso') or not day.get('end_iso'):
        return False
    now = now or site_now()
    try:
        return datetime.fromisoformat(day['start_iso']) <= now <= datetime.fromisoformat(day['end_iso'])
    except ValueError:
        return False


_GLUE_NUMBER = re.compile(r'\b(Sessions?|Blocks?|Day|Part|Step) (?=\d)')
_GLUE_HYPHEN = re.compile(r'(?<=[A-Za-z])-(?=[A-Za-z])')


def glue(html_text: str) -> str:
    """Keep tight pairs on one line in a short, balanced text: "Session 2" (a no-break space) and a hyphenated
    compound such as "vision-language" (a word joiner after the hyphen, which has no width and no glyph). Only the
    text between tags is touched, so links and attributes stay as typed; the stored text is never changed."""
    parts = re.split(r'(<[^>]*>)', str(html_text or ''))
    for i in range(0, len(parts), 2):
        parts[i] = _GLUE_HYPHEN.sub('-\u2060', _GLUE_NUMBER.sub(lambda m: m.group(1) + '\u00a0', parts[i]))
    return ''.join(parts)


def archive_years(lists: dict | None = None) -> list[dict]:
    """Every year row as staff keep it (strings, every field present), newest first, one row per year."""
    rows = (lists if lists is not None else _lists()).get('conference_archive_years')
    rows = ARCHIVE_YEARS if rows is None else rows
    out: dict[int, dict] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        m = re.search(r'\b(19|20)\d\d\b', str(r.get('year') or ''))
        if not m or int(m.group(0)) in out:
            continue
        row = {k: str(r.get(k) or '').strip() for k, *_ in ARCHIVE_FIELDS}
        row['year'] = int(m.group(0))
        row['series'] = 'workshops' if row['series'].lower().startswith('workshop') else 'conference'
        status = row['status'].lower()
        row['status'] = 'cancelled' if status.startswith('cancel') else ('held' if status in ('held', 'yes', 'done') else '')
        row['public'] = row['show'].lower() != 'off'
        out[row['year']] = row
    return [out[y] for y in sorted(out, reverse=True)]


def public_years(lists: dict | None = None) -> list[dict]:
    return [y for y in archive_years(lists) if y['public']]


def archive_sessions(lists: dict | None = None, public: bool = True) -> list[dict]:
    rows = (lists if lists is not None else _lists()).get('conference_archive_sessions')
    rows = ARCHIVE_SESSIONS if rows is None else rows
    out = []
    for r in rows:
        r = {k: str(v or '').strip() for k, v in (r or {}).items()}
        if not r.get('title'):
            continue
        if public and r.get('show', '').lower() == 'off':
            continue
        out.append(r)
    return out


def public_conference_history() -> list[dict]:
    """conference_history() rows (app/data/history.py shape) for site search, without the staff-only years."""
    from .history import normalise
    return normalise([{k: y[k] for k in ('year', 'status', 'dates', 'venue', 'notes', 'page')}
                      for y in public_years()])
