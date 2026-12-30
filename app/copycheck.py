"""Copy standards checker (owner COPY STANDARDS, 2026-11-11). Standard library only.

    from app.copycheck import check_text
    issues = check_text('Teams, mentors and volunteers.', kind='text')
    # [Issue(rule='serial_comma', message='Add a comma before "and" in this list.', span=(0, 30), suggestion=...)]

`kind` is 'text' (plain copy) or 'html' (tags stripped with html.parser, entities decoded, <code>, <pre>, <script>
and <style> ignored). `label` says what the copy is, which decides the capitalization rule:

    None or 'body'  running text: sentences start with a capital; no heading-case check
    'title'         a name or title: page titles (h1 and the browser title), menu and navigation labels, footer link
                    labels, chips. Must be Title Case.
    'heading'       a heading, card title or table head that may name a thing ("Board of Directors": Title Case) or
                    read as a sentence ("Three ways to join in": sentence case). Decided by a heuristic; a doubtful
                    call is reported with severity 'review', never 'error'.
    'button', 'label', 'sentence'   buttons, form labels and helper text: sentence case (a Title Case one is 'review').

Every Issue has a rule name, a message for staff, the (start, end) span in the checked plain text, a suggested rewrite
of the offending snippet ('' when there is none), the snippet itself and a severity ('error' or 'review').
Rules: serial_comma, british_spelling, dash, capitalization, first_italic, sentence_start, terminal_punctuation, time,
date, number, range, spacing, punctuation_space, apostrophe, quotes, repeated_word.

The heuristics prefer missing a doubtful case over flagging good copy. Allowlists live at the top of this file: add a
proper noun to PROPER_NOUNS (exact spelling) or PROPER_WORDS (single words allowed capitalized inside a sentence-case
heading), a phrase that contains "and" to NAMES_WITH_AND, a place to PLACES, a correct spelling to SPELLING_ALLOW.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

__all__ = ['Issue', 'check_text', 'role_for_block', 'to_title_case', 'to_sentence_case', 'is_title_case',
           'BRITISH_TO_AMERICAN', 'staff_notice', 'check_value']


@dataclass(frozen=True)
class Issue:
    rule: str
    message: str
    span: tuple
    suggestion: str = ''
    snippet: str = ''
    severity: str = 'error'   # 'error' or 'review' (a heuristic call a person should look at)

    def __str__(self) -> str:
        s = f'[{self.rule}] {self.message} "{self.snippet}"'
        return s + (f' -> "{self.suggestion}"' if self.suggestion else '')


# ============================================================================================ allowlists
# Proper nouns written exactly like this (case matters). A case variant of one of these is an error. `generic` marks
# phrases that are also ordinary lower-case words ("the blue alliance" is a side of the field): only a mixed-case
# variant is flagged for those.
PROPER_NOUNS = [
    'WRRF', 'CalGames', 'Western Region Robotics Forum', 'WRRF Conference', 'WRRF Workshop Series 2026',
    'Workshop Series 2026', 'Maker Nexus', 'Prospect High School', 'Notre Dame High School', 'Lynbrook High School',
    'Woodside High School', 'Archbishop Mitty High School', 'Fremont High School', 'Santa Clara University',
    'YouTube', 'Google Workspace', 'Google Groups', 'Google Forms', 'Google Form', 'Google Drive',
    'Chief Delphi', 'FRC Events', 'Bay Area', 'San Jose', 'Sunnyvale', 'Saratoga', 'Woodside', 'Cupertino',
    'Silicon Valley', 'Facebook', 'Instagram', 'LinkedIn', 'GitHub', 'Onshape', 'WPILib', 'CafePress',
    'Secretary of State', 'Franchise Tax Board', 'Attorney General', 'Internal Revenue Service',
]
GENERIC_PROPER = {'The Blue Alliance': 'blue alliance'}
# Acronyms and initialisms: any other case of these words is an error ("Wrrf", "frc", "Pdf"). Words that are also
# English words ("stem", "cad", "it") are not listed; they are checked only in the forms below.
ACRONYMS = ['WRRF', 'FRC', 'FTC', 'FLL', 'PDF', 'FAQ', 'FAQs', 'IRS', 'EIN', 'CPA', 'VEX', 'COVID-19', 'TBA',
            'URL', 'URLs', 'CSV', 'HTML', 'ICS', 'RSVP', 'CEO', 'CFO', 'DIY', 'USA', 'UTC', 'PST', 'PDT']
ACRONYM_FORMS = [
    (re.compile(r'\b(?:Stem|stem)\s+(?=education|program|outreach|learning|events?\b|fields?\b|careers?\b)'), 'STEM ',
     'STEM is an acronym'),
    (re.compile(r'\b(?:ab|Ab|aB)\s?506\b'), 'AB 506', 'write the bill as "AB 506"'),
    (re.compile(r'\bAB506\b'), 'AB 506', 'write the bill as "AB 506"'),
    (re.compile(r'\bCad\b'), 'CAD', 'CAD is an acronym'),
]
# Single words that may be capitalized inside a sentence-case heading (names, programs, places, days, months).
PROPER_WORDS = {
    'WRRF', 'CalGames', 'FIRST', 'FRC', 'FTC', 'FLL', 'STEM', 'Conference', 'Workshop', 'Workshops', 'Series',
    'Western', 'Region', 'Robotics', 'Forum', 'Board', 'Directors', 'California', 'Californian', 'American',
    'English', 'Spanish', 'Chinese', 'Vietnamese', 'Korean', 'Tagalog', 'Hindi', 'Japanese', 'Russian', 'Punjabi',
    'Maker', 'Nexus', 'Prospect', 'Notre', 'Dame', 'Lynbrook', 'Woodside', 'Archbishop', 'Mitty', 'Fremont',
    'High', 'School', 'University', 'Santa', 'Clara', 'San', 'Jose', 'Francisco', 'Sunnyvale', 'Saratoga',
    'Cupertino', 'Campbell', 'Bay', 'Area', 'Silicon', 'Valley', 'YouTube', 'Google', 'Groups', 'Workspace',
    'Forms', 'Form', 'Drive', 'Chief', 'Delphi', 'Blue', 'Alliance', 'Events', 'Facebook', 'Instagram',
    'LinkedIn', 'GitHub', 'Onshape', 'WPILib', 'CafePress', 'Charged', 'Up', 'Reefscape', 'Crescendo', 'Rebuilt',
    'Rapid', 'React', 'Infinite', 'Recharge', 'Destination', 'Deep', 'Space', 'Power', 'Steamworks', 'Stronghold',
    'Recycle', 'Rush', 'Aerial', 'Assist', 'Ultimate', 'Ascent', 'Rebound', 'Rumble', 'Logo', 'Motion',
    'Breakaway', 'Lunacy', 'Overdrive', 'Team', 'Teams', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday',
    'Saturday', 'Sunday', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
    'October', 'November', 'December', 'IRS', 'EIN', 'PDF', 'FAQ', 'AB', 'Inc', 'Inc.', 'I', 'TBA', 'Secretary',
    'State', 'Attorney', 'General', 'Franchise', 'Tax', 'Internal', 'Revenue', 'Service', 'Registry', 'Code',
    'Conduct', 'Policy', 'Privacy', 'Youth', 'Protection', 'Volunteer', 'Coordinator', 'Planning', 'Committee',
    'Mission', 'Treasurer', 'President', 'Chair', 'Safety', 'Lead', 'Merch', 'Staff', 'Award', 'Awards', 'Impact',
    'Inspiration', 'Design', 'Chairman', "Chairman's", "Director's", 'Rookie', 'Live', 'Scan', 'COVID-19', 'Q&A',
    'Library', 'Document', 'Documents', 'Bylaws', 'Session', 'Sessions', 'Hardware', 'Software', 'Business',
    'Day', 'Days', 'Human', 'Player', 'Mentor', 'Matches', 'Interns', 'Website', 'Content', 'Users', 'Sign-In',
    # page and staff-area names, written as names inside sentences ("the Contact page", "Staff > Sponsors")
    'About', 'Contact', 'Home', 'Donate', 'Calendar', 'Resources', 'Accessibility', 'Sponsors', 'Sponsor',
    'Records', 'Public', 'Search', 'Language', 'Help', 'Global', 'Espa\u00f1ol', 'Fundraisers', 'Charities',
}
# Phrases that contain "and" or "or" but are one name, not a list ending.
NAMES_WITH_AND = [
    'Safety and Reporting', 'Media and Press', 'Rules and Team Packet', 'Rules and Schedule',
    'For Inspiration and Recognition of Science and Technology', 'Charities and Fundraisers',
    'Registry of Charities and Fundraisers', 'Terms and Conditions', 'Questions and Answers', 'Q and A',
    'Art and Science of Machining', 'Process and Prototyping', 'Design and Media', 'Hardware and Software',
    'Matches and Human Player Matches', 'Robot Subsystems and CAD', 'Deadlines and Delegating Work',
    'Organization and Sustainability', 'Basic and Intermediate', 'Inspiration and Highest Seeded Rookie',
    'Advances in AI and Machine Learning', 'Physical AI and Robotics', 'Git and PRs', 'Letter and A4',
    'Photo and Media Release', 'Our Name and Logo', 'Financials and Policies', 'Policies and Records',
    'Name and Logo', 'Mission and Story', 'Board and Officers', 'Rules and Packet', 'Logos and Colors',
    'black and white', 'trial and error', 'pros and cons', 'rock and roll', 'nuts and bolts', 'back and forth',
    'up and down', 'more or less', 'sooner or later', 'one or two', 'two or three', 'one or more', 'or more',
    'and so on', 'peanut butter and jelly', 'questions and answers', 'Q&A',
]
# Multi-word names whose capitals are right inside a sentence-case heading (not enforced as exact spellings).
NAMES_OK = [
    'FIRST Robotics Competition', 'FIRST Tech Challenge', 'FIRST LEGO League', 'Robotics Competition',
    'Zero Waste Silicon Valley', "Dean's List", 'Language Help', 'Public Records', 'Follow WRRF', 'From the Field',
    'Code of Conduct', 'Privacy Policy', 'Youth Protection Policy', 'Photo and Media Release Policy',
    'Non-Discrimination Policy', 'Document Retention Policy', 'Sponsorship Prospectus', 'Brand and Document Standards',
    'Social Media Guidelines', 'Volunteer Coordinator', 'Planning Committee', 'Board of Directors', 'Media Kit',
    'Website Content', 'Staff Sign-In', 'Team Registration', 'Call for Presenters', 'Live Scan', 'Human Player',
    'Mentor Matches', 'Field Plate', 'Night Purple', 'Accent Gold', 'Bold Green',
]
PLACES = {
    'California', 'CA', 'Calif.', 'Sunnyvale', 'Saratoga', 'San Jose', 'Santa Clara', 'Cupertino', 'Campbell',
    'Woodside', 'Palo Alto', 'Mountain View', 'Fremont', 'Los Gatos', 'Milpitas', 'Oakland', 'San Francisco',
    'San Mateo', 'Redwood City', 'Menlo Park', 'Los Altos', 'Pittsburg', 'Sacramento', 'USA', 'United States',
    'Nevada', 'NV', 'Oregon', 'OR', 'Arizona', 'AZ', 'Washington', 'WA', 'Texas', 'TX', 'New York', 'NY',
}
SPELLING_ALLOW: set[str] = set()   # exact words to accept as written, e.g. a venue named 'Civic Centre' -> {'Centre'}

# Title Case keeps these lower case mid-title: the owner's short-word list plus the other short prepositions of
# three letters or fewer ('per', 'via'), as in AP style. Prepositions of four letters or more stay capitalized
# ('More From WRRF', 'Photos With Permission'). 'off' and 'out' are left out: in titles they are usually adverbs
# ('Load Out', 'Off-Season'), which Title Case capitalizes.
MINOR_WORDS = {'a', 'an', 'the', 'and', 'but', 'or', 'nor', 'for', 'of', 'in', 'on', 'at', 'to', 'by', 'as', 'up',
               'per', 'via'}
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MONTH_ABBR = {'Jan': 'January', 'Feb': 'February', 'Mar': 'March', 'Apr': 'April', 'Jun': 'June', 'Jul': 'July',
              'Aug': 'August', 'Sep': 'September', 'Sept': 'September', 'Oct': 'October', 'Nov': 'November',
              'Dec': 'December'}

# ======================================================================================= British spellings
_OUR = ['colour', 'flavour', 'behaviour', 'honour', 'favour', 'labour', 'neighbour', 'rumour', 'humour', 'harbour',
        'vigour', 'odour', 'armour', 'savour', 'endeavour', 'parlour', 'splendour', 'tumour', 'valour', 'vapour',
        'candour', 'clamour', 'demeanour', 'ardour', 'rigour', 'fervour', 'succour', 'saviour']
_OUR_EXTRA = {'favourite': 'favorite', 'favourites': 'favorites', 'favourable': 'favorable', 'favourably': 'favorably',
              'favouritism': 'favoritism', 'colourful': 'colorful', 'colourless': 'colorless', 'colourway': 'colorway',
              'honourable': 'honorable', 'honorary': 'honorary', 'neighbourhood': 'neighborhood',
              'neighbourhoods': 'neighborhoods', 'neighbouring': 'neighboring', 'labourer': 'laborer',
              'labourers': 'laborers', 'humourous': 'humorous', 'odourless': 'odorless', 'savoury': 'savory',
              'armoury': 'armory', 'behavioural': 'behavioral', 'flavourful': 'flavorful', 'discolour': 'discolor',
              'dishonour': 'dishonor', 'disfavour': 'disfavor', 'misbehaviour': 'misbehavior'}
_ISE = ['organise', 'recognise', 'realise', 'prioritise', 'finalise', 'apologise', 'authorise', 'categorise',
        'customise', 'emphasise', 'maximise', 'minimise', 'optimise', 'summarise', 'standardise', 'utilise',
        'specialise', 'visualise', 'criticise', 'memorise', 'mobilise', 'normalise', 'personalise', 'publicise',
        'sanitise', 'socialise', 'sympathise', 'synchronise', 'centralise', 'capitalise', 'characterise',
        'familiarise', 'formalise', 'harmonise', 'idealise', 'immunise', 'itemise', 'legalise', 'localise',
        'materialise', 'modernise', 'neutralise', 'penalise', 'popularise', 'rationalise', 'revolutionise',
        'scrutinise', 'stabilise', 'sterilise', 'subsidise', 'symbolise', 'theorise', 'vandalise', 'digitise',
        'energise', 'equalise', 'globalise', 'jeopardise', 'mesmerise', 'patronise', 'agonise', 'antagonise',
        'baptise', 'colonise', 'computerise', 'criminalise', 'decentralise', 'dramatise', 'economise',
        'evangelise', 'fantasise', 'fertilise', 'galvanise', 'hypothesise', 'initialise', 'internationalise',
        'italicise', 'liberalise', 'maximise', 'monetise', 'moisturise', 'notarise', 'pasteurise', 'polarise',
        'privatise', 'proselytise', 'randomise', 'reorganise', 'serialise', 'tokenise', 'unionise', 'urbanise',
        'vaporise', 'victimise', 'winterise', 'accessorise', 'anonymise', 'catalyse', 'analyse', 'paralyse',
        'breathalyse', 'hydrolyse', 'deputise', 'incentivise', 'prioritise', 'contextualise', 'conceptualise',
        'operationalise', 'professionalise', 'sensitise', 'desensitise', 'trivialise', 'verbalise', 'vocalise']
_ISE_NOUN = {'organisation', 'realisation', 'prioritisation', 'finalisation', 'authorisation', 'categorisation',
             'customisation', 'maximisation', 'minimisation', 'optimisation', 'standardisation', 'utilisation',
             'specialisation', 'visualisation', 'mobilisation', 'normalisation', 'personalisation', 'sanitisation',
             'socialisation', 'synchronisation', 'centralisation', 'capitalisation', 'characterisation',
             'familiarisation', 'formalisation', 'harmonisation', 'immunisation', 'legalisation', 'localisation',
             'materialisation', 'modernisation', 'neutralisation', 'popularisation', 'rationalisation',
             'stabilisation', 'sterilisation', 'digitisation', 'globalisation', 'colonisation', 'dramatisation',
             'fertilisation', 'initialisation', 'internationalisation', 'monetisation', 'pasteurisation',
             'polarisation', 'privatisation', 'randomisation', 'reorganisation', 'serialisation', 'tokenisation',
             'urbanisation', 'anonymisation', 'recognisable', 'organisational', 'organiser', 'organisers'}
_RE = {'centre': 'center', 'theatre': 'theater', 'metre': 'meter', 'litre': 'liter', 'fibre': 'fiber',
       'calibre': 'caliber', 'sabre': 'saber', 'sombre': 'somber', 'spectre': 'specter', 'lustre': 'luster',
       'meagre': 'meager', 'kilometre': 'kilometer', 'centimetre': 'centimeter', 'millimetre': 'millimeter',
       'manoeuvre': 'maneuver', 'goitre': 'goiter', 'mitre': 'miter', 'ochre': 'ocher', 'sceptre': 'scepter',
       'reconnoitre': 'reconnoiter', 'saltpetre': 'saltpeter'}
_LL = {'travelling': 'traveling', 'travelled': 'traveled', 'traveller': 'traveler', 'travellers': 'travelers',
       'cancelled': 'canceled', 'cancelling': 'canceling', 'labelled': 'labeled', 'labelling': 'labeling',
       'modelling': 'modeling', 'modelled': 'modeled', 'modeller': 'modeler', 'fuelled': 'fueled',
       'fuelling': 'fueling', 'levelled': 'leveled', 'levelling': 'leveling', 'signalled': 'signaled',
       'signalling': 'signaling', 'counselling': 'counseling', 'counselled': 'counseled', 'counsellor': 'counselor',
       'counsellors': 'counselors', 'jewellery': 'jewelry', 'marvellous': 'marvelous', 'marvelled': 'marveled',
       'totalled': 'totaled', 'totalling': 'totaling', 'channelled': 'channeled', 'channelling': 'channeling',
       'dialled': 'dialed', 'dialling': 'dialing', 'enrolment': 'enrollment', 'enrolments': 'enrollments',
       'enrol': 'enroll', 'enrols': 'enrolls', 'fulfil': 'fulfill', 'fulfils': 'fulfills', 'fulfilment': 'fulfillment',
       'instalment': 'installment', 'instalments': 'installments', 'skilful': 'skillful', 'skilfully': 'skillfully',
       'wilful': 'willful', 'distil': 'distill', 'instil': 'instill', 'instils': 'instills', 'appal': 'appall',
       'tranquillity': 'tranquility', 'woollen': 'woolen', 'jeweller': 'jeweler', 'jewellers': 'jewelers',
       'quarrelled': 'quarreled', 'quarrelling': 'quarreling', 'rivalled': 'rivaled', 'tunnelling': 'tunneling',
       'tunnelled': 'tunneled', 'shovelled': 'shoveled', 'shovelling': 'shoveling', 'pencilled': 'penciled',
       'propelled': 'propelled', 'equalled': 'equaled', 'equalling': 'equaling', 'fuelled': 'fueled',
       'grovelling': 'groveling', 'initialled': 'initialed', 'libellous': 'libelous', 'medalled': 'medaled',
       'medallist': 'medalist', 'medallists': 'medalists', 'panelled': 'paneled', 'panelling': 'paneling',
       'panellist': 'panelist', 'panellists': 'panelists', 'refuelling': 'refueling', 'remodelling': 'remodeling',
       'snorkelling': 'snorkeling', 'stencilled': 'stenciled', 'swivelled': 'swiveled', 'unravelled': 'unraveled',
       'worshipped': 'worshiped', 'kidnapped': 'kidnapped', 'barrelled': 'barreled', 'bevelled': 'beveled',
       'chiselled': 'chiseled', 'cancellable': 'cancelable', 'decelerate': 'decelerate', 'crystallise': 'crystallize'}
_ENCE = {'licence': 'license', 'licences': 'licenses', 'licenced': 'licensed', 'defence': 'defense',
         'defences': 'defenses', 'offence': 'offense', 'offences': 'offenses', 'pretence': 'pretense',
         'practise': 'practice', 'practised': 'practiced', 'practises': 'practices', 'practising': 'practicing'}
_OGUE = {'catalogue': 'catalog', 'catalogues': 'catalogs', 'catalogued': 'cataloged', 'cataloguing': 'cataloging',
         'analogue': 'analog', 'analogues': 'analogs'}
_MISC = {'grey': 'gray', 'greys': 'grays', 'greyed': 'grayed', 'greyish': 'grayish', 'programme': 'program',
         'programmes': 'programs', 'tyre': 'tire', 'tyres': 'tires', 'kerb': 'curb', 'aluminium': 'aluminum',
         'sceptical': 'skeptical', 'sceptic': 'skeptic', 'scepticism': 'skepticism', 'mould': 'mold',
         'moulds': 'molds', 'moulded': 'molded', 'moulding': 'molding', 'plough': 'plow', 'draught': 'draft',
         'draughts': 'drafts', 'storey': 'story', 'storeys': 'stories', 'whilst': 'while', 'amongst': 'among',
         'learnt': 'learned', 'spelt': 'spelled', 'judgement': 'judgment', 'judgements': 'judgments',
         'acknowledgement': 'acknowledgment', 'acknowledgements': 'acknowledgments', 'ageing': 'aging',
         'enquiry': 'inquiry', 'enquiries': 'inquiries', 'enquire': 'inquire', 'enquired': 'inquired',
         'paediatric': 'pediatric', 'encyclopaedia': 'encyclopedia', 'anaesthetic': 'anesthetic',
         'haemorrhage': 'hemorrhage', 'orthopaedic': 'orthopedic', 'foetus': 'fetus', 'diarrhoea': 'diarrhea',
         'oestrogen': 'estrogen', 'leukaemia': 'leukemia', 'anaemia': 'anemia', 'oesophagus': 'esophagus',
         'haemoglobin': 'hemoglobin', 'maths': 'math', 'aeroplane': 'airplane', 'aeroplanes': 'airplanes',
         'cosy': 'cozy', 'pyjamas': 'pajamas', 'sulphur': 'sulfur', 'artefact': 'artifact', 'artefacts': 'artifacts',
         'cheque': 'check', 'cheques': 'checks', 'chequebook': 'checkbook', 'moustache': 'mustache',
         'speciality': 'specialty', 'specialities': 'specialties', 'yoghurt': 'yogurt', 'omelette': 'omelet',
         'focussed': 'focused', 'focussing': 'focusing', 'benefitted': 'benefited', 'benefitting': 'benefiting',
         'gaol': 'jail', 'mum': 'mom', 'mums': 'moms', 'cheesecloth': 'cheesecloth', 'connexion': 'connection',
         'furore': 'furor', 'titbit': 'tidbit', 'manoeuvres': 'maneuvers', 'manoeuvred': 'maneuvered',
         'manoeuvring': 'maneuvering', 'manoeuvrable': 'maneuverable', 'percent': 'percent', 'colourise': 'colorize',
         'dreamt': 'dreamed', 'leapt': 'leaped', 'smelt': 'smelled', 'spoilt': 'spoiled', 'burnt': 'burned',
         'per cent': 'percent', 'car park': 'parking lot', 'post code': 'ZIP code', 'postcode': 'ZIP code',
         'mobile phone': 'cell phone', 'timetable': 'schedule', 'timetables': 'schedules', 'fortnight': 'two weeks',
         'queueing': 'queuing', 'ploughed': 'plowed', 'kerbs': 'curbs', 'licencing': 'licensing',
         'disc brake': 'disc brake', 'sanatorium': 'sanitarium', 'arse': 'butt', 'tonnes': 'tons', 'tonne': 'ton',
         'pedagogue': 'pedagog', 'axe': 'ax', 'whisky': 'whiskey', 'jail': 'jail', 'naivety': 'naivete',
         'tsar': 'czar', 'doughnut': 'donut', 'gramme': 'gram', 'grammes': 'grams', 'kilogramme': 'kilogram',
         'programmer': 'programmer', 'cosier': 'cozier', 'appraise': 'appraise', 'lustres': 'lusters',
         'fibreglass': 'fiberglass', 'carburettor': 'carburetor', 'pyjama': 'pajama', 'sulphate': 'sulfate',
         'aeronautics': 'aeronautics', 'aesthetic': 'aesthetic', 'vice': 'vice', 'cancelation': 'cancellation',
         'oftentimes': 'oftentimes', 'learned': 'learned', 'towards': 'toward', 'afterwards': 'afterward',
         'upwards': 'upward', 'downwards': 'downward', 'amidst': 'amid', 'unbeknownst': 'unbeknownst'}
# Words that map to themselves above are deliberately neutral (both spellings American) and are removed below.
_REVIEW_WORDS = {'towards', 'afterwards', 'upwards', 'downwards', 'mum', 'mums', 'axe', 'whisky',
                 'doughnut', 'burnt', 'dreamt', 'leapt', 'smelt', 'spoilt', 'timetable', 'timetables', 'fortnight',
                 'mobile phone', 'tonne', 'tonnes', 'amidst', 'cancelation', 'gaol', 'arse', 'pedagogue', 'tsar',
                 'naivety', 'sanatorium'}


def _build_dictionary() -> dict:
    d: dict[str, str] = {}
    for w in _OUR:
        us = w.replace('our', 'or')
        for suf in ('', 's', 'ed', 'ing', 'er', 'ers'):
            d[w + suf] = us + suf
    d.update(_OUR_EXTRA)
    for w in _ISE:
        stem = w[:-3]
        tail = w[-3:]                       # 'ise' or 'yse'
        us_tail = 'ize' if tail == 'ise' else 'yze'
        for b_suf, a_suf in (('', ''), ('s', 's'), ('d', 'd'), ('r', 'r'), ('rs', 'rs')):
            d[stem + tail + b_suf] = stem + us_tail + a_suf
        d[stem + tail[:-1] + 'ing'] = stem + us_tail[:-1] + 'ing'
    for n in _ISE_NOUN:
        d[n] = n.replace('isa', 'iza').replace('isable', 'izable').replace('iser', 'izer')
    for w, us in _RE.items():
        d[w] = us
        d[w + 's'] = us + 's'
        d[w + 'd'] = us + 'ed'
    d['centring'] = 'centering'
    d['centrepiece'] = 'centerpiece'
    for table in (_LL, _ENCE, _OGUE, _MISC):
        d.update(table)
    return {k: v for k, v in d.items() if k != v}


BRITISH_TO_AMERICAN = _build_dictionary()
_BRIT_SINGLE = {k: v for k, v in BRITISH_TO_AMERICAN.items() if ' ' not in k}
_BRIT_PHRASES = {k: v for k, v in BRITISH_TO_AMERICAN.items() if ' ' in k}

# ========================================================================================== text helpers
MASK = '\ue000'
SOFT_BREAK = '\u2029'   # between two adjacent inline elements with no space: a clause boundary for the checks
_MASK_PATTERNS = [
    re.compile(r'\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\}', re.S),            # template expressions
    re.compile(r'`[^`\n]*`'),                                         # inline code
    re.compile(r'https?://[^\s<>"]+|www\.[^\s<>"]+', re.I),          # URLs
    re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+'),                     # e-mail addresses
    re.compile(r'(?<![\w/])[\w-]+(?:\.[\w-]+)*\.(?:org|com|net|edu|gov|io|us|dev|test|app)\b(?:/[^\s<>"),;]*)?',
               re.I),                                                 # bare domains and paths on them
    re.compile(r'(?<![\w.])/[\w#./?=&%-]*[\w#/=-]'),                  # site paths
    re.compile(r'(?<!\w)\.(?:pdf|docx?|xlsx?|pptx?|csv|png|jpe?g|gif|webp|svg|ics|json|html?|txt|md|zip)\b',
               re.I),                                                 # file extensions
    re.compile(r'\{[a-z_]+\}'),                                       # placeholders such as {count}
    re.compile(r'"[a-z0-9_.#/-]+"'),                                  # quoted machine values ("calgames", "group")
    re.compile(r'(?<!\w)#[\w-]+'),                                    # hashtags and anchors
    re.compile(r'\b\w+(?:_\w+)+\b'),                                  # code identifiers with underscores
    re.compile(r'(?<![\w-])(?:\.?[a-z][\w-]*)?\w--[\w-]+|(?<![\w-])--[a-z][\w-]*'),   # CSS classes and properties
    re.compile(r'(?<![\w-])\.[a-z][\w-]*(?:\.[a-z][\w-]*)*'),         # CSS selectors (.grid.split)
    re.compile(r'(?<![\w-])(?:data|aria)-[a-z][\w-]*'),               # HTML attribute names
    re.compile(r'\b[a-z][a-z0-9]*\.[a-z][a-z0-9-]{2,}\b(?!\.)'),        # tag.class (ol.timeline, details.accordion)
    re.compile(r'(?<![\w])[a-z_]\w*\([^()\n]*\)'),                      # function calls: divider('top', 'night')
    re.compile(r'(?<![\w/])[a-z][\w-]*/[\w./-]*[\w]'),                 # relative file paths (partials/faq.html)
]


def mask_code(text: str) -> str:
    """Replace URLs, e-mail addresses, paths, placeholders and code with MASK characters of the same length."""
    for pat in _MASK_PATTERNS:
        text = pat.sub(lambda m: MASK * len(m.group(0)), text)
    return text


@dataclass
class Segment:
    text: str
    role: str | None
    start: int = 0
    italic: list = field(default_factory=list)   # per character: inside <em>/<i>


class _Extractor(HTMLParser):
    BLOCK = {'p', 'li', 'ul', 'ol', 'div', 'section', 'article', 'header', 'footer', 'main', 'nav', 'aside', 'br',
             'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'td', 'th', 'tr', 'table', 'dt', 'dd', 'dl', 'blockquote',
             'figcaption', 'caption', 'button', 'label', 'legend', 'summary', 'details', 'option', 'title', 'hr',
             'form', 'fieldset', 'figure', 'select', 'textarea', 'address', 'small', 'span'}
    SKIP = {'code', 'pre', 'script', 'style', 'kbd', 'samp', 'svg', 'template', 'textarea', 'noscript'}
    ROLE_TAGS = {'h1': 'title', 'title': 'title', 'h2': 'heading', 'h3': 'heading', 'h4': 'heading',
                 'h5': 'heading', 'h6': 'heading', 'th': 'heading', 'button': 'button', 'legend': 'label',
                 'summary': 'heading', 'label': 'label', 'dt': 'heading'}
    ATTRS = ('alt', 'aria-label', 'placeholder', 'title')
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}

    def __init__(self, role):
        super().__init__(convert_charrefs=True)
        self.base_role = role
        self.segments: list[Segment] = []
        self.cur: list[str] = []
        self.cur_italic: list[bool] = []
        self.roles: list[tuple[str, str]] = []
        self.skip = 0
        self.italic = 0
        self.glued = False
        self.tile = 0
        self.attr_segments: list[Segment] = []

    def _flush(self):
        text = ''.join(self.cur)
        if text.strip():
            role = self.roles[-1][1] if self.roles else self.base_role
            self.segments.append(Segment(text, role, italic=list(self.cur_italic)))
        self.cur, self.cur_italic = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for name in self.ATTRS:
            v = a.get(name)
            if v and v.strip() and not (tag == 'a' and name == 'title'):
                self.attr_segments.append(Segment(v, 'attr', italic=[False] * len(v)))
        if tag in self.SKIP:
            if tag not in self.VOID:
                if tag in ('code', 'kbd', 'samp') and not self.skip:
                    self.cur.append(MASK * 3)          # inline code stays a word in the sentence
                    self.cur_italic.extend([False] * 3)
                self.skip += 1
            return
        if tag in ('em', 'i', 'cite'):
            self.italic += 1
        if tag == 'span':
            self.glued = True
            classes = (a.get('class') or '').split()
            if self.tile or any(c in ('month', 'day', 'year') or c.endswith(('-month', '-day')) for c in classes):
                self.tile += 1   # a calendar date tile ("NOV / 21"): a graphic, not a written date
        if tag in self.BLOCK and tag != 'span':
            self._flush()
            if tag in self.ROLE_TAGS and tag not in self.VOID:
                self.roles.append((tag, self.ROLE_TAGS[tag]))
        if tag == 'a' and 'btn' in (a.get('class') or '').split():
            self._flush()
            self.roles.append(('a', 'button'))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag in ('em', 'i', 'cite'):
            self.italic = max(0, self.italic - 1)
        if tag == 'span':
            self.glued = True
            if self.tile:
                self.tile -= 1
        if (tag in self.BLOCK and tag != 'span') or (self.roles and self.roles[-1][0] == tag):
            self._flush()
            if self.roles and self.roles[-1][0] == tag:
                self.roles.pop()

    def handle_data(self, data):
        if self.skip:
            return
        if self.glued and self.cur and self.cur[-1][-1:].isalnum() and (data[:1].isalnum() or data[:1] in '-('):
            self.cur.append(SOFT_BREAK)          # two spans styled as separate lines: not one phrase
            self.cur_italic.append(False)
        self.glued = False
        if self.tile:
            data = re.sub(r'\S', MASK, data)
        self.cur.append(data)
        self.cur_italic.extend([self.italic > 0] * len(data))

    def close(self):
        super().close()
        self._flush()


def extract_segments(text: str, kind: str = 'text', role: str | None = None) -> list[Segment]:
    if kind == 'html':
        p = _Extractor(role)
        p.feed(text)
        p.close()
        segs = p.segments + p.attr_segments
        out = []
        for s in segs:   # collapse white space the way a browser does, keeping the italic map aligned
            chars, ital, prev_space = [], [], False
            for ch, it in zip(s.text, s.italic):
                if ch.isspace() and ch != SOFT_BREAK:
                    if prev_space:
                        continue
                    ch, prev_space = ' ', True
                else:
                    prev_space = False
                chars.append(ch)
                ital.append(it)
            t = ''.join(chars)
            lead = len(t) - len(t.lstrip())
            t2 = t.strip()
            if t2:
                out.append(Segment(t2, s.role, italic=ital[lead:lead + len(t2)]))
        return out
    lines = text.split('\n')
    return [Segment(line, role, italic=[False] * len(line)) for line in lines]


WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\u2019&.-]*[A-Za-z.]|[A-Za-z]")


def _words(text: str) -> list[re.Match]:
    return list(re.finditer(r"[^\s/]+", text))


def _core(word: str) -> str:
    return word.strip('"\'\u201c\u201d\u2018\u2019()[]{},.;:!?*')


def _is_acronymish(w: str) -> bool:
    letters = [c for c in w if c.isalpha()]
    return (sum(1 for c in letters if c.isupper()) >= 2) or any(c.isdigit() for c in w) or w == 'I'


def is_proper(word: str) -> bool:
    w = _core(word)
    if not w:
        return True
    base = re.sub(r"(?:'s|\u2019s)$", '', w)
    return (base in PROPER_WORDS or w in PROPER_WORDS or _is_acronymish(base)
            or any(base in p.split() for p in PROPER_NOUNS))


def _cap_word(w: str) -> str:
    """Capitalize a word for title case, keeping acronyms and words with inner capitals."""
    if not w or _is_acronymish(w) or any(c.isupper() for c in w[1:]):
        return w
    parts = w.split('-')
    out = []
    for i, p in enumerate(parts):
        lead = len(p) - len(p.lstrip('"\'(\u201c\u2018['))
        body = p[lead:]
        if body and (i == 0 or len(body) > 1):
            body = body[0].upper() + body[1:]
        out.append(p[:lead] + body)
    return '-'.join(out)


def to_title_case(text: str) -> str:
    toks = re.split(r'(\s+)', text)
    word_idx = [i for i, t in enumerate(toks) if t and not t.isspace()]
    out = list(toks)
    for n, i in enumerate(word_idx):
        w = toks[i]
        core = _core(w)
        first = n == 0 or toks[word_idx[n - 1]].endswith((':', '?', '.', '!'))
        last = n == len(word_idx) - 1
        if core.lower() in MINOR_WORDS and not first and not last and not _is_acronymish(core):
            out[i] = w.replace(core, core.lower(), 1) if core else w
        else:
            out[i] = _cap_word(w)
    return ''.join(out)


def to_sentence_case(text: str) -> str:
    toks = re.split(r'(\s+)', text)
    out, first_done = [], False
    prev = ''
    for t in toks:
        if not t or t.isspace():
            out.append(t)
            continue
        core = _core(t)
        if not first_done:
            out.append(_cap_word_first(t))
            first_done = True
        elif prev.endswith((':', '?', '.', '!')):
            out.append(_cap_word_first(t))
        elif core and core[0].isupper() and not is_proper(core) and not _in_proper_phrase(text, t):
            out.append(t.replace(core, core[0].lower() + core[1:], 1))
        else:
            out.append(t)
        prev = t
    return ''.join(out)


def _cap_word_first(w: str) -> str:
    for i, c in enumerate(w):
        if c.isalpha():
            return w[:i] + c.upper() + w[i + 1:]
    return w


def _in_proper_phrase(text: str, word: str) -> bool:
    core = _core(word)
    for p in PROPER_NOUNS + NAMES_WITH_AND + NAMES_OK:
        if core in p.split() and p in text.replace('\u00ae', ''):
            return True
    return False


def _title_violations(text: str) -> list[str]:
    """Words that break Title Case: lower-case major words, or capitalized minor words in the middle."""
    toks = [t for t in re.split(r'\s+', text) if t]
    bad = []
    for n, t in enumerate(toks):
        core = _core(t)
        if not core or not core[0].isalpha():
            continue
        first = n == 0 or toks[n - 1].endswith((':', '?', '.', '!'))
        last = n == len(toks) - 1
        low = core.lower()
        if low in MINOR_WORDS:
            if not first and not last and core[0].isupper() and core not in ('A', 'I') and not _is_acronymish(core):
                bad.append(t)
            continue
        if core[0].islower() and not any(c.isupper() for c in core) and low not in ('e.g.', 'i.e.', 'etc.', 'vs.',
                                                                                       'a.m.', 'p.m.', 'via'):
            if MASK in t:
                continue
            bad.append(t)
        elif '-' in core and not _is_acronymish(core):   # "Sign-in" -> "Sign-In"
            parts = core.split('-')
            if any(p and len(p) > 1 and p[0].islower() for p in parts[1:]):
                bad.append(t)
    return bad


def is_title_case(text: str) -> bool:
    return not _title_violations(text)


def _sentence_violations(text: str) -> list[str]:
    toks = [t for t in re.split(r'\s+', text) if t]
    bad = []
    for n, t in enumerate(toks[1:], 1):
        core = _core(t)
        if not core or not core[0].isupper() or MASK in t:
            continue
        if toks[n - 1].endswith((':', '?', '.', '!')) or toks[n - 1] in ('-', '|'):
            continue
        if is_proper(core) or _in_proper_phrase(text, t):
            continue
        bad.append(t)
    return bad


# heading classification: sentence-like or name-like
_IMPERATIVES = {'join', 'sign', 'send', 'find', 'get', 'read', 'see', 'ask', 'bring', 'pick', 'choose', 'meet',
                'follow', 'watch', 'learn', 'explore', 'download', 'visit', 'apply', 'support', 'become', 'help',
                'start', 'check', 'give', 'make', 'use', 'tell', 'show', 'write', 'email', 'search', 'browse',
                'donate', 'subscribe', 'share', 'request', 'report', 'keep', 'plan', 'book', 'save', 'add', 'open',
                'close', 'view', 'try', 'go', 'come', 'take', 'let', 'stay', 'look', 'leave', 'print', 'edit',
                'change', 'remove', 'delete', 'upload', 'choose', 'set', 'turn', 'put', 'reset', 'update', 'copy',
                'move', 'back', 'return', 'enter', 'type', 'press', 'click', 'tap', 'select', 'review', 'confirm',
                'mark', 'archive', 'restore', 'unlock', 'create', 'preview', 'publish', 'list', 'test', 'verify',
                'register', 'sponsor', 'volunteer', 'present', 'propose', 'submit', 'contact', 'buy', 'shop',
                'welcome', 'thank', 'thanks', 'please', 'attend', 'work', 'reach', 'talk', 'hear', 'grab', 'sort',
                'order', 'play', 'build', 'compete', 'host', 'run', 'need', 'say', 'drop', 'skip', 'hide'}
# A first word that is both a verb and a noun ("Sponsor Levels", "Search Results") is an instruction only when what
# follows reads like an object or a particle.
_AFTER_IMPERATIVE = {'a', 'an', 'the', 'your', 'our', 'us', 'in', 'at', 'for', 'with', 'to', 'on', 'up', 'out', 'more',
                     'now', 'here', 'this', 'it', 'them', 'me', 'back', 'again', 'all', 'one', 'some', 'any', 'and',
                     'or', 'from', 'by', 'off', 'down', 'over', 'what', 'how', 'when', 'where', 'who', 'wrrf'}
_THIRD_PERSON = {'keeps', 'helps', 'covers', 'pays', 'buys', 'funds', 'runs', 'gives', 'brings', 'makes', 'supports',
                 'provides', 'includes', 'means', 'gets', 'takes', 'shows', 'sends', 'opens', 'closes', 'starts', 'puts',
                 'lets', 'needs', 'works', 'goes', 'comes', 'feeds', 'buys', 'trains', 'hosts'}
_NUMBER_WORDS = {'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'a', 'one'}
_SENTENCE_WORDS = {'we', 'you', 'us', 'i', 'me', 'it', 'they', 'is', 'are',
                   'was', 'were', 'be', 'been', 'can', 'will', 'would', 'should', 'could', 'do', 'does', 'did', 'how',
                   'what', 'why', 'where', 'when', 'who', 'which', 'has', 'have', 'had', 'not', 'no', 'this',
                   'that', 'these', 'there', 'here', 'if', 'may', 'must', "don't", "isn't", "can't", "it's", 'let',
                   "we're", "you're", "what's", 'yet', 'still', 'went', 'got', 'am'}
# Headings that name a thing even though they start with a verb ("Call for Presenters").
KNOWN_NAMES = {'call for presenters', 'code of conduct', 'board of directors', 'privacy policy', 'youth protection policy',
               'document library', 'team registration', 'safety and reporting', 'workshop series 2026', 'sponsor wrrf',
               'contact form', 'past conferences', 'team resources', 'media and press', 'staff sign-in',
               'contact us', 'volunteer roles', 'volunteer registration', 'sign-in', 'mission'}


def heading_style(text: str) -> str:
    """'sentence' when a heading reads as a sentence, question or instruction; 'name' when it names a thing."""
    t = text.strip()
    low = t.lower().rstrip('.')
    if low in KNOWN_NAMES or any(low == n or low.startswith(n + ' ') for n in KNOWN_NAMES):
        return 'name'
    if t.endswith(('?', '.', '!')):
        return 'sentence'
    words = [w.lower().strip(",.:;!?\"'()") for w in t.split()]
    if not words:
        return 'name'
    if words[0] in _IMPERATIVES and len(words) > 1 and (len(words) >= 3 or words[1] in _AFTER_IMPERATIVE):
        return 'sentence'
    if any(w in _THIRD_PERSON for w in words) and len(words) > 1:
        return 'sentence'      # "Keeps the field running", "Every sponsor gets"
    if words[0] == 'please' or (len(words) > 1 and words[-1] in ('for', 'to', 'on', 'of', 'in', 'at', 'from', 'with')):
        return 'sentence'      # "Please confirm"; a lead-in that the page completes: "Nothing found for"
    if len(words) >= 3 and words[0] in _NUMBER_WORDS - {'a', 'one'} and words[1].endswith('s'):
        return 'sentence'      # "Three ways to join in", "Four things to know" (the owner's own example)
    if len(words) <= 3 and len(words) > 1 and (words[-1].endswith('ed') or words[-1] in ('sent', 'done', 'gone')):
        return 'sentence'      # a status: "Message sent", "Sign-up received"
    if any(w in _SENTENCE_WORDS for w in words):
        return 'sentence'
    if any(a == 'to' and b in _IMPERATIVES for a, b in zip(words[1:], words[2:])):
        return 'sentence'      # "Three ways to join in", "What to bring"
    if len(words) > 6:
        return 'sentence'
    if ',' in t and len(words) > 4:
        return 'sentence'
    return 'name'


# ============================================================================================== the rules
_INTRO_WORDS = {
    'after', 'before', 'during', 'in', 'on', 'at', 'for', 'with', 'without', 'by', 'from', 'to', 'since', 'until',
    'till', 'when', 'whenever', 'while', 'if', 'unless', 'because', 'although', 'though', 'as', 'once', 'here',
    'there', 'now', 'then', 'today', 'tonight', 'tomorrow', 'yesterday', 'this', 'last', 'next', 'each', 'every',
    'yes', 'no', 'also', 'however', 'instead', 'meanwhile', 'otherwise', 'finally', 'first', 'second', 'third',
    'later', 'still', 'plus', 'again', 'together', 'overall', 'ideally', 'usually', 'often', 'sometimes', 'so',
    'but', 'and', 'or', 'thanks', 'thank', 'sorry', 'please', 'note', 'remember', 'like', 'unlike', 'besides',
    'beyond', 'inside', 'outside', 'under', 'over', 'through', 'throughout', 'within', 'across', 'along', 'among',
    'around', 'behind', 'below', 'beside', 'between', 'near', 'of', 'off', 'past', 'per', 'than', 'via', 'upon',
    'alternatively', 'similarly', 'likewise', 'hi', 'hello', 'dear', 'oh', 'well', 'sure', 'okay', 'ok', 'where',
    'whether', 'what', 'who', 'how', 'why', 'which', 'either', 'neither', 'both', 'until', 'meantime', 'soon',
    'online', 'locally', 'together', 'sadly', 'luckily', 'currently', 'until', 'whatever', 'wherever', 'whoever',
}
_Y_STOP = {'we', 'you', 'they', 'he', 'she', 'it', 'i', 'there', 'this', 'that', 'these', 'those', 'which', 'who',
           'whom', 'whose', 'where', 'when', 'while', 'if', 'because', 'so', 'yet', 'though', 'although', 'unless',
           'until', 'since', 'as', 'than', 'please', 'including', 'such', 'like', 'especially', 'plus', 'then',
           'also', 'not', 'but', 'only', 'even', 'just', 'or', 'and', 'nor', 'with', 'from', 'whether', 'etc',
           'e.g.', 'i.e.', 'for', 'to', 'in', 'on', 'at', 'by', 'of', 'what', 'how', 'why', 'whatever', 'all',
           'both', 'either', 'neither', 'each', 'every', 'our', 'your', 'their', 'his', 'her', 'its', 'my',
           'otherwise', 'instead', 'however', 'is', 'are', 'was', 'were', 'be', 'will', 'can', 'may', 'must',
           'should', 'would', 'could', 'do', 'does', 'did', 'has', 'have', 'had', 'now', 'here', 'once'}
_Z_STOP = {'we', 'you', 'they', 'he', 'she', 'it', 'i', 'there', 'this', 'that', 'these', 'those', 'then', 'so',
           'not', 'also', 'is', 'are', 'was', 'were', 'will', 'can'}
_ITEM_RE = re.compile(r"^[\w\u2019'&.+$%#\- ]+$")


def _clauses(line: str):
    """Yield (start, text) for clauses: split at . ; : ! ? ( ) [ ] and quotes."""
    start = 0
    for m in re.finditer(r'[;:!?()\[\]"\u201c\u201d\u2029]|\.(?=\s|$)|\s[-\u2013\u2014]\s', line):
        yield start, line[start:m.start()]
        start = m.end()
    yield start, line[start:]


def _protect_names(text: str) -> str:
    """Hide the conjunction inside multi-word names so "Safety and Reporting" is not a list ending."""
    for name in sorted(NAMES_WITH_AND, key=len, reverse=True):
        for m in re.finditer(re.escape(name), text, re.I):
            seg = text[m.start():m.end()]
            seg = re.sub(r'\b(and|or)\b', lambda k: '\ue001' * len(k.group(0)), seg)
            text = text[:m.start()] + seg + text[m.end():]
    return text


def _serial_comma(line: str, offset: int, issues: list, role: str | None):
    work = _protect_names(line)
    for cstart, clause in _clauses(work):
        for m in re.finditer(r'(?<!,)\s(and|or)\s+(?!/)(\S+)', clause):
            if clause[m.start() - 1:m.start()] == ',':
                continue
            left = clause[:m.start()]
            if re.search(r',\s(?:and|or)\s', clause[m.end(1):]):
                continue    # "school, grade, essays or responses, and guardian contact": an item, not the end
            seps = [k.start() for k in re.finditer(r',\s', left)]
            if not seps or '/' in clause[max(0, m.start() - 1):m.end(1) + 2]:
                continue
            last = seps[-1]
            y = left[last + 1:].strip()
            prev = left[:last]
            x = prev[seps[-2] + 1:].strip() if len(seps) > 1 else prev.strip()
            n_commas = len(seps)
            yw, xw = y.split(), x.split()
            z = _core(m.group(2)).lower()
            if not y or not x or not yw or not xw or len(yw) > 4:
                continue
            if len(xw) > 6:
                if not all(len(w) >= 4 and w.islower() and w.endswith('s') and not w.endswith(('ss', 'us', 'is'))
                           for w in (_core(xw[-1]), _core(yw[-1]), z)):
                    continue
                x = ' '.join(xw[-3:])     # a long lead-in before a list of parallel plurals: keep its last words
                xw = x.split()
            if not _ITEM_RE.match(y) or MASK in y or '\ue001' in y:
                continue
            if any(w.lower() in ('and', 'or', 'but', 'nor') for w in yw):
                continue
            if yw[0].lower().strip('.') in _Y_STOP or z in _Z_STOP or not z or MASK in m.group(2):
                continue
            if re.search(r'\b(?:both|either|neither|between|whether)\b', left, re.I) and m.group(1) in ('and', 'or'):
                b = re.search(r'\b(?:both|either|neither|between|whether)\b', left, re.I)
                if b and (m.group(1) == 'and' and b.group(0).lower() in ('both', 'between')
                          or m.group(1) == 'or' and b.group(0).lower() in ('either', 'whether')):
                    continue
                if b and b.group(0).lower() == 'neither':
                    continue
            # an introductory phrase at the start of the clause is not a list item: "After the event, teams and ..."
            at_start = n_commas == 1 and prev.strip() == x
            fw = xw[0].lower().strip('"\'(')
            # three parallel plural nouns ("competitions, conferences and workshops") are a list wherever they start
            parallel = all(len(w) >= 4 and w.islower() and w.endswith('s') and not w.endswith(('ss', 'us', 'is'))
                           for w in (_core(xw[-1]), _core(yw[-1]), z))
            soft = False
            if at_start and len(xw) == 1 and (xw[0] in PROPER_NOUNS or _is_acronymish(xw[0])) and yw[0][:1].islower():
                continue        # "Name, detail" labels: "CalGames, load-in or load-out"
            if at_start:
                if len(xw) == 1 and (fw in _INTRO_WORDS or fw.endswith('ly') or re.fullmatch(r'\d{4}', xw[0])):
                    continue
                if fw in _INTRO_WORDS and fw not in ('yes', 'no', 'now', 'here', 'there', 'also', 'so', 'but',
                                                     'and', 'or', 'still', 'plus', 'online'):
                    if not parallel:
                        continue
                    soft = True
                elif len(xw) > 3 and not parallel:
                    soft = True
            # dates, places, company suffixes
            if (xw[0] in WEEKDAYS or yw[0] in MONTHS or y in PLACES or x in PLACES
                    or re.fullmatch(r'\d{4}', y) or y.rstrip('.') in ('Inc', 'Jr', 'Ltd', 'LLC', 'Sr')
                    or (any(mo in x for mo in MONTHS) and re.search(r'\d', y))):
                continue
            if xw[0].lower() in ('not', 'never', 'unlike', 'rather') or yw[0].lower() in ('not', 'never'):
                continue        # a contrast or an appositive: "WRRF, not FIRST, runs CalGames and ..."
            if re.fullmatch(r'\$?\d[\d,.]*', yw[-1]) and re.fullmatch(r'\$?\d[\d,.]*', z) and \
                    not (len(yw) == 1 and re.fullmatch(r'\d+', xw[-1])):
                continue        # a pair of numbers: "sections 5 and 6", "the 2025 and 2026 pages"
            if re.search(r'\b(?:19|20)\d\d\b', y) and len(yw) > 1:
                continue        # "a nonprofit, founded in 2000 and incorporated in ..."
            if all(re.fullmatch(r'\d[\d.]*', w) for w in yw) and re.fullmatch(r'\d[\d.]*', xw[-1]):
                severity = 'review'     # "teams 971, 254 and 692": a list, but numbers are easy to misread
            else:
                severity = 'error'
            if (soft or (len(xw) > 3 and not parallel)) and severity == 'error':
                severity = 'review'
            if yw[0][:1].isupper() and m.group(2)[:1].isupper() and role not in ('title', 'heading') and \
                    not is_proper(yw[0]) and n_commas == 1:
                severity = 'review'
            s = offset + cstart + left.rfind(x) if x in left else offset + cstart
            e = offset + cstart + m.end(2)
            conj = m.group(1)
            snippet = line[s - offset:e - offset]
            ypos = snippet.rfind(' ' + conj + ' ')
            suggestion = snippet[:ypos] + ',' + snippet[ypos:] if ypos > 0 else snippet
            issues.append(Issue('serial_comma', f'Style check: add a comma before "{conj}" in this list.', (s, e),
                                suggestion, snippet, severity))


def _british(line: str, offset: int, issues: list, original: str):
    low = line.lower()
    for phrase, us in _BRIT_PHRASES.items():
        for m in re.finditer(r'\b' + re.escape(phrase) + r'\b', low):
            issues.append(Issue('british_spelling', f'American spelling: "{us}", not "{phrase}".',
                                (offset + m.start(), offset + m.end()), us, line[m.start():m.end()],
                                'review' if phrase in _REVIEW_WORDS else 'error'))
    for m in re.finditer(r"[A-Za-z]+", line):
        w = m.group(0)
        lw = w.lower()
        if lw not in _BRIT_SINGLE:
            continue
        before = line[m.start() - 1:m.start()] if m.start() else ''
        after = line[m.end():m.end() + 1]
        if before in ('_', '.', '/', '=', '{', '#', '@', '-') and lw not in ('organise', 'organisation') or \
                after in ('_', '=', '(', '}'):
            if not (before == '-' and m.start() >= 2 and line[m.start() - 2].isalpha()):
                continue
        # a capitalized word inside a run of capitalized words is probably a proper name ("Civic Centre")
        if w[0].isupper() and m.start() > 0:
            prev_word = re.findall(r"(\S+)\s*$", line[:m.start()])
            next_word = re.findall(r"^\s*(\S+)", line[m.end():])
            before_prev = line[:m.start()].rstrip()
            before_prev = before_prev[:len(before_prev) - len(prev_word[0])].rstrip() if prev_word else ''
            prev_starts = not before_prev or before_prev.endswith(('.', '!', '?', ':'))   # "The Colour" opens a sentence
            in_name = (prev_word and prev_word[0][:1].isupper() and not prev_word[0].endswith(('.', ':'))
                       and not (prev_starts and prev_word[0].lower() in MINOR_WORDS | {'our', 'your', 'this', 'that'})) \
                or (next_word and next_word[0][:1].isupper())
            if in_name or w in SPELLING_ALLOW:
                continue
        us = _BRIT_SINGLE[lw]
        if w[0].isupper():
            us = us[0].upper() + us[1:]
        if w.isupper():
            us = us.upper()
        issues.append(Issue('british_spelling', f'American spelling: "{us}", not "{w}".',
                            (offset + m.start(), offset + m.end()), us, w,
                            'review' if lw in _REVIEW_WORDS else 'error'))


_DASH_RE = re.compile(r'[\u2013\u2014\u2012\u2015]|&(?:mdash|ndash|#821[12]|#x201[34]);', re.I)


def _dashes(line: str, offset: int, issues: list, raw_entities: bool):
    for m in _DASH_RE.finditer(line):
        if m.group(0).startswith('&') and not raw_entities:
            continue
        before, after = line[:m.start()], line[m.end():]
        rng = re.search(r'(\d|a\.m\.|p\.m\.|\b(?:' + '|'.join(MONTHS + WEEKDAYS) + r'))\s*$', before) and \
            re.match(r'\s*(\d|' + '|'.join(MONTHS + WEEKDAYS) + r')', after)
        sugg = ' to ' if rng else ', '
        what = 'en dash' if m.group(0) in ('\u2013', '&ndash;', '&#8211;', '&#x2013;') else 'em dash'
        snippet = line[max(0, m.start() - 12):m.end() + 12]
        issues.append(Issue('dash', f'No {what}: ' + ('write the range with "to".' if rng else
                                                      'use a comma, colon, or period.'),
                            (offset + m.start(), offset + m.end()),
                            (before[-12:].rstrip() + sugg + after[:12].lstrip()) if rng else
                            (before[-12:].rstrip() + sugg + after[:12].lstrip()), snippet))
    for m in re.finditer(r'(?<=[\w.,)])\s+-{1,2}\s+(?=[\w(])|(?<=[a-z])--(?=[a-z]+\s)', line):
        snippet = line[max(0, m.start() - 12):m.end() + 12]
        issues.append(Issue('dash', 'No spaced hyphen as a dash: use a comma, colon, or period.',
                            (offset + m.start(), offset + m.end()),
                            line[max(0, m.start() - 12):m.start()] + ', ' + line[m.end():m.end() + 12], snippet))


_TIME_RE = re.compile(r'\b(\d{1,2})(?::(\d{2}))?(?:\s?(?:AM|PM|A\.M\.|P\.M\.)|(?:am|pm|Am|Pm)|\s(?:am|pm)'
                      r'(?=\s*(?:$|[.,;:)!?]|to\b|and\b|or\b|until\b|-))|\s?(?:a\.m|p\.m)(?!\.))(?!\w)'
                      r'|\b(\d{1,2})(?::(\d{2}))?\s?(a\.m\.|p\.m\.)')
_TIME_SUFFIX = re.compile(r'(?:AM|PM|A\.M\.|P\.M\.|am|pm|Am|Pm|a\.m|p\.m)$')
_MONTH_ABBR_RE = re.compile(r'\b(' + '|'.join(MONTH_ABBR) + r')\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b')
_ORDINAL_RE = re.compile(r'\b(' + '|'.join(MONTHS) + r')\s+(\d{1,2})(st|nd|rd|th)\b')
_DAY_MONTH_RE = re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(' + '|'.join(MONTHS) + r')\b(?:\s+(\d{4}))?')
_NUM_RANGE_RE = re.compile(r'(?<![\w/.:$#-])(\d{1,4})-(\d{1,4})(?![\w/.:-]|\s?(?:\(|%))')


def _times_dates(line: str, offset: int, issues: list):
    for m in _TIME_RE.finditer(line):
        if m.group(3):     # already "9 a.m." or "9:30 a.m.": only ":00" is wrong
            if m.group(4) == '00':
                issues.append(Issue('time', 'Write on-the-hour times without ":00" ("9 a.m.").',
                                    (offset + m.start(), offset + m.end()), f'{int(m.group(3))} {m.group(5)}',
                                    m.group(0)))
            continue
        h, mins = m.group(1), m.group(2)
        ap = _TIME_SUFFIX.search(m.group(0)).group(0).lower().replace('.', '')
        if int(h) > 12 or (int(h) == 0):
            continue
        sugg = f'{int(h)}{":" + mins if mins and mins != "00" else ""} {"a.m." if ap == "am" else "p.m."}'
        issues.append(Issue('time', 'Write times as "9 a.m." or "9:30 a.m.".', (offset + m.start(), offset + m.end()),
                            sugg, m.group(0)))
    for m in _MONTH_ABBR_RE.finditer(line):
        full = MONTH_ABBR[m.group(1)]
        issues.append(Issue('date', f'Write the month in full: "{full} {int(m.group(2))}".',
                            (offset + m.start(), offset + m.end()), f'{full} {int(m.group(2))}', m.group(0)))
    for m in _ORDINAL_RE.finditer(line):
        issues.append(Issue('date', 'No ordinal suffix on a date ("November 21").', (offset + m.start(), offset + m.end()),
                            f'{m.group(1)} {m.group(2)}', m.group(0)))
    for m in _DAY_MONTH_RE.finditer(line):
        before = line[:m.start()].rstrip()
        if before.endswith((',', 'to', 'and')) and re.search(r'(?:' + '|'.join(MONTHS) + r')\s+\d{1,2}\s*,?\s*(?:to|and)?$', before):
            continue
        if re.search(r'\b(?:' + '|'.join(MONTHS) + r')\s*$', before):
            continue
        sugg = f'{m.group(2)} {int(m.group(1))}' + (f', {m.group(3)}' if m.group(3) else '')
        issues.append(Issue('date', 'Write dates month first ("November 21, 2026").',
                            (offset + m.start(), offset + m.end()), sugg, m.group(0), 'review'))
    for m in _NUM_RANGE_RE.finditer(line):
        a, b = m.group(1), m.group(2)
        if len(a) == 4 and len(b) == 2:      # season labels such as 2025-26
            pass
        if len(a) >= 3 and len(b) >= 3 and not (len(a) == 4 and len(b) == 4):
            continue                          # phone-like groups
        before = line[max(0, m.start() - 12):m.start()].lower()
        if re.search(r'(?:k|grade|grades|ages|age)\s*$', before) and False:
            pass
        issues.append(Issue('range', f'Write ranges with "to" ("{a} to {b}").', (offset + m.start(), offset + m.end()),
                            f'{a} to {b}', m.group(0), 'review'))


_UNITS = r'(?:a\.m\.|p\.m\.|%|percent|x\b|px|mm|cm|m\b|km|kg|g\b|lb|lbs|oz|in\b|inch|inches|ft|feet|MB|GB|KB|TB|V\b|A\b|' \
         r'W\b|Hz|minutes?|mins?|hours?|hrs?|seconds?|secs?|days?|weeks?|months?|years?|p\b)'


def _numbers(line: str, offset: int, issues: list):
    for m in re.finditer(r'(?<![\w$#.,:/-])([1-9])(?![\w.,:/%-])\s+([a-z][a-z-]*)', line):
        before = line[max(0, m.start() - 14):m.start()]
        if re.search(r'(?:team|teams|session|day|grade|room|step|no\.|level|table|field|match|week|part|section|'
                     r'chapter|version|v|round|alliance|page|option|tier|year|and|to|or|of|ages?|under|over|'
                     r'than|by|from|until|through|nov(?:ember)?|dec(?:ember)?|oct(?:ober)?|division|zone|figure|'
                     r'appendix|rule|item|phase|stage|track|lane|seat|row|award|band|group)\s*$',
                     before, re.I):
            continue
        after = line[m.start(2):]
        if re.match(_UNITS, after) or re.match(r'(?:to|or|and|of|in|out|on|by|x)\b', m.group(2)):
            continue
        words = 'one two three four five six seven eight nine'.split()
        issues.append(Issue('number', f'Spell out numbers under 10 in running text ("{words[int(m.group(1)) - 1]} '
                                      f'{m.group(2)}").', (offset + m.start(), offset + m.end()),
                            f'{words[int(m.group(1)) - 1]} {m.group(2)}', m.group(0), 'review'))


def _spacing(line: str, offset: int, issues: list, kind: str):
    if kind != 'html':
        for m in re.finditer(r'(?<=\S)  +(?=\S)', line):
            issues.append(Issue('spacing', 'One space only.', (offset + m.start(), offset + m.end()), ' ',
                                line[max(0, m.start() - 10):m.end() + 10]))
    for m in re.finditer(r'(?<=[\w)\'"])\s+([,.;:!?])(?=\s|$)', line):
        if m.group(1) == '.' and line[m.end():m.end() + 2] == '..':
            continue
        if MASK in line[max(0, m.start() - 1):m.start()]:
            continue
        issues.append(Issue('punctuation_space', f'No space before "{m.group(1)}".',
                            (offset + m.start(), offset + m.end()), m.group(1),
                            line[max(0, m.start() - 10):m.end()]))


def _apostrophes(line: str, offset: int, issues: list):
    for m in re.finditer(r"[\u2018\u2019\u02bc`\u00b4](?=\w|\s|$|[.,;:!?])", line):
        if m.group(0) == '\u2018' and not re.match(r'\w', line[m.start() - 1:m.start()] or ' '):
            rule, msg = 'quotes', 'Use straight quotes (\') like the rest of the site.'
        else:
            rule, msg = 'apostrophe', "Use the straight apostrophe (') like the rest of the site."
        snip = line[max(0, m.start() - 8):m.end() + 8]
        issues.append(Issue(rule, msg, (offset + m.start(), offset + m.end()), snip.replace(m.group(0), "'"), snip))
    for m in re.finditer(r'[\u201c\u201d\u201e]', line):
        snip = line[max(0, m.start() - 8):m.end() + 8]
        issues.append(Issue('quotes', 'Use straight double quotes (") like the rest of the site.',
                            (offset + m.start(), offset + m.end()), re.sub('[\u201c\u201d\u201e]', '"', snip), snip))


_REPEAT_OK = {'that', 'had', 'ha', 'no', 'very', 'bye', 'walla', 'bora', 'so', 'do', 'tom', 'knock', 'go'}


def _repeated(line: str, offset: int, issues: list):
    for m in re.finditer(r'\b([A-Za-z]+)[ \t]+(\1)\b', line, re.I):
        if m.group(1).lower() in _REPEAT_OK:
            continue
        issues.append(Issue('repeated_word', f'Repeated word: "{m.group(1)}".', (offset + m.start(), offset + m.end()),
                            m.group(1), m.group(0)))


_ABBR_END = re.compile(r'(?:\b(?:a\.m|p\.m|e\.g|i\.e|etc|vs|Inc|Jr|Sr|Dr|Mr|Ms|Mrs|St|No|approx|Ave|Rd|Ph\.D|U\.S|'
                       + '|'.join(MONTH_ABBR) + r')|\b[A-Z])\.$')


def _sentence_starts(line: str, offset: int, issues: list, role: str | None):
    for m in re.finditer(r'([.!?])(["\')\]]?)\s+([a-z])', line):
        before = line[:m.start() + 1]
        if _ABBR_END.search(before) or MASK in line[max(0, m.start() - 2):m.start() + 1] or before.endswith('..'):
            continue
        if m.group(2) in ('"', "'") and line[:m.start()].count(m.group(2)) % 2 == 1:
            continue        # a quoted question or sentence inside a sentence: 'the "need help?" links'
        nxt = re.match(r'[a-z][\w-]*', line[m.start(3):]).group(0)
        if nxt in ('iPhone', 'iPad', 'eBay', 'e', 'x', 'etc') or not nxt:
            continue
        issues.append(Issue('sentence_start', 'Start the sentence with a capital letter.',
                            (offset + m.start(3), offset + m.start(3) + len(nxt)), nxt.capitalize(),
                            line[max(0, m.start() - 10):m.start(3) + len(nxt)]))
    s = line.lstrip()
    lead = len(line) - len(s)
    if role in (None, 'body', 'sentence') and s and s[0].islower() and re.search(r'[.!?]["\')]?$', s) \
            and len(s.split()) >= 4 and not s.startswith(('e.g', 'i.e', 'etc')) \
            and not re.match(r'[a-z]+(?:-[a-z]+)+:', s):     # "admin-head: title ..." names a class
        w = re.match(r'[a-z][\w-]*', s).group(0)
        issues.append(Issue('sentence_start', 'Start the sentence with a capital letter.',
                            (offset + lead, offset + lead + len(w)), w.capitalize(), s[:30]))
    if role in (None, 'body') and re.search(r'[.!?]\s+[A-Z]', s) and not re.search(r'[.!?:)"\'\u201d\u2019]$', s) \
            and MASK not in s and len(s.split()) > 6 and not re.search(r'\[[\w-]+\]$', s) \
            and len(re.split(r'[.!?]\s+', s)[-1].split()) >= 4 \
            and not re.match(r'[A-Z][\w ]{0,20}:', re.split(r'[.!?]\s+', s)[-1]):
        # a closing link ("Ask for help") or a citation ("Source: ...") needs no period
        issues.append(Issue('terminal_punctuation', 'End the sentence with a period.',
                            (offset + len(line), offset + len(line)), s[-20:] + '.', s[-20:]))


def _proper_nouns(line: str, offset: int, issues: list):
    for name in PROPER_NOUNS:
        for m in re.finditer(r'(?<![\w@./#-])' + re.escape(name).replace(r'\ ', r'[ \t]+') + r'(?![\w@-]|\.(?:org|com))',
                             line, re.I):
            got = m.group(0)
            if got == name or re.sub(r'\s+', ' ', got) == name:
                continue
            if name == 'Bay Area' and got.islower():
                continue          # "bay area" as a description is rare; only a mixed case is flagged
            if name in ('Sunnyvale', 'Saratoga', 'Woodside', 'Cupertino', 'San Jose') and got.islower() and False:
                continue
            if name == 'Attorney General' and got.islower():
                continue          # "an attorney general" is an ordinary noun phrase
            if name == 'Secretary of State' and got.islower():
                continue
            issues.append(Issue('capitalization', f'Write the name exactly: "{name}".',
                                (offset + m.start(), offset + m.end()), name, got))
    for name, generic in GENERIC_PROPER.items():
        for m in re.finditer(r'\b(?:the\s+)?' + re.escape(generic) + r'\b', line, re.I):
            got = m.group(0)
            core = got.split()[-2:] if len(got.split()) >= 2 else got.split()
            phrase = ' '.join(core)
            if phrase == 'Blue Alliance' or phrase == 'blue alliance':
                continue
            issues.append(Issue('capitalization', f'Write the name exactly: "{name}".',
                                (offset + m.start(), offset + m.end()), name, got))
    for m in re.finditer(r'(?<![\w@./#-])(cal[\s-]*games?)(?![\w@-]|\.(?:org|com))', line, re.I):
        if m.group(1) != 'CalGames':
            issues.append(Issue('capitalization', 'CalGames is one word with a capital C and G.',
                                (offset + m.start(1), offset + m.end(1)), 'CalGames', m.group(1)))
    for ac in ACRONYMS:
        for m in re.finditer(r'(?<![\w@./#-])' + re.escape(ac) + r'(?![\w@-])', line, re.I):
            got = m.group(0)
            if got == ac or got.upper() == ac.upper() and got.rstrip('s') == ac.rstrip('s'):
                continue
            if ac == 'TBA' and got == 'tba':
                pass
            if ac in ('ICS', 'UTC', 'PST', 'PDT', 'URL', 'URLs', 'USA', 'CEO', 'CFO', 'DIY', 'CSV', 'HTML') and got.islower():
                continue
            issues.append(Issue('capitalization', f'{ac} is written in capitals.',
                                (offset + m.start(), offset + m.end()), ac, got))
    for m in re.finditer(r'\bFirst (?=Robotics|Tech Challenge|Lego|LEGO)', line):
        issues.append(Issue('capitalization', 'The program name is FIRST (all capitals, italic).',
                            (offset + m.start(), offset + m.end() - 1), 'FIRST', m.group(0).strip()))
    for pat, sugg, why in ACRONYM_FORMS:
        for m in pat.finditer(line):
            issues.append(Issue('capitalization', f'{why}.', (offset + m.start(), offset + m.end()), sugg, m.group(0)))
    for m in re.finditer(r'\b(' + '|'.join(MONTHS[:4] + MONTHS[5:] + WEEKDAYS) + r')\b', line, re.I):
        w = m.group(1)
        if w[0].islower() and w.lower() not in ('march',):
            issues.append(Issue('capitalization', 'Days and months start with a capital.',
                                (offset + m.start(), offset + m.end()), w.capitalize(), w))


def _first_italic(seg: Segment, text: str, offset: int, issues: list):
    for m in re.finditer(r'\bFIRST\b', text):
        if all(seg.italic[i] for i in range(m.start(), m.end()) if i < len(seg.italic)):
            continue
        issues.append(Issue('first_italic', 'FIRST (the organization) is set in italics: <em>FIRST</em>.',
                            (offset + m.start(), offset + m.end()), '<em>FIRST</em>', 'FIRST'))


def _case(seg_text: str, offset: int, issues: list, role: str | None):
    text = seg_text.strip()
    if not text or role in (None, 'body', 'attr') or MASK in text:
        return     # a heading built around template output or code cannot be judged from its source
    letters = [c for c in text if c.isalpha()]
    if len(text.split()) > 1 and letters and all(c.isupper() for c in letters) and len(letters) > 6:
        issues.append(Issue('capitalization', 'Do not type text in capitals; CSS sets capitals where the design needs '
                                              'them.', (offset, offset + len(seg_text)), to_title_case(text.lower()),
                            text, 'review'))
        return
    if role == 'title':
        bad = _title_violations(text)
        if bad and heading_style(text) == 'sentence' and text.endswith('?'):
            return
        if bad:
            issues.append(Issue('capitalization', 'Use Title Case for names, titles, menu labels, and page titles.',
                                (offset, offset + len(seg_text)), to_title_case(text), text,
                                'error' if heading_style(text) == 'name' else 'review'))
        return
    if role == 'heading':
        style = heading_style(text)
        if style == 'name':
            bad = _title_violations(text)
            if bad:
                issues.append(Issue('capitalization', 'This heading names a thing: use Title Case.',
                                    (offset, offset + len(seg_text)), to_title_case(text), text, 'review'))
        else:
            bad = _sentence_violations(text)
            if bad:
                issues.append(Issue('capitalization', 'This heading reads as a sentence: use sentence case.',
                                    (offset, offset + len(seg_text)), to_sentence_case(text), text, 'review'))
        return
    if role in ('button', 'label', 'sentence'):
        if heading_style(text) == 'name' and len(text.split()) <= 4:
            return     # "Privacy Policy" as a button names the page; either case is acceptable
        bad = _sentence_violations(text)
        if bad:
            issues.append(Issue('capitalization', 'Use sentence case for buttons, labels, and helper text.',
                                (offset, offset + len(seg_text)), to_sentence_case(text), text, 'review'))


# ================================================================================================ public API
def check_text(text: str, kind: str = 'text', label: str | None = None) -> list[Issue]:
    """Check copy against the owner's COPY STANDARDS. Returns a list of Issue (empty when clean)."""
    if not isinstance(text, str) or not text.strip():
        return []
    role = label if label in (None, 'body', 'title', 'heading', 'button', 'label', 'sentence') else None
    segments = extract_segments(text, kind, role)
    issues: list[Issue] = []
    plain_parts = []
    offset = 0
    for seg in segments:
        original = seg.text
        masked = mask_code(original)
        seg_role = seg.role
        _dashes(masked, offset, issues, raw_entities=(kind != 'html'))
        _british(masked, offset, issues, original)
        _serial_comma(masked, offset, issues, seg_role)
        _proper_nouns(masked, offset, issues)
        _times_dates(masked, offset, issues)
        if seg_role in (None, 'body', 'sentence', 'attr', 'label'):
            _numbers(masked, offset, issues)
        _spacing(masked, offset, issues, kind)
        _apostrophes(masked, offset, issues)
        _repeated(masked, offset, issues)
        _sentence_starts(masked, offset, issues, seg_role)
        if kind == 'html':
            _first_italic(seg, masked, offset, issues)
        _case(masked, offset, issues, seg_role)
        plain_parts.append(original)
        offset += len(original) + 1
    # fix snippets that came from masked text: show the original characters
    plain = '\n'.join(plain_parts)
    out, seen = [], set()
    for i in issues:
        s, e = i.span
        snip = plain[s:e] if 0 <= s < e <= len(plain) and i.rule not in ('dash', 'spacing', 'punctuation_space',
                                                                            'apostrophe', 'quotes') else i.snippet
        key = (i.rule, i.span)
        if key in seen:
            continue
        seen.add(key)
        out.append(Issue(i.rule, i.message, i.span, i.suggestion, (snip or i.snippet).replace(MASK, '\u2026'), i.severity))
    out.sort(key=lambda i: i.span)
    return out


def errors(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.severity == 'error']


# ------------------------------------------------------------------------------------- content block roles
_TITLE_KEYS = re.compile(r'^(?:meta_\w+_title|layout_footer_(?:contact|privacy|accessibility|staff)|'
                         r'layout_staffbar_(?:dashboard|account)|'
                         r'layout_search_group_\w+)$')
_TITLE_LISTS = {'layout_nav', 'layout_nav_calgames', 'layout_nav_conference'}


def role_for_block(key: str, label: str = '', field_name: str | None = None) -> str | None:
    """Guess what a content block (or one field of a list row) is, for check_text(label=...)."""
    k = key.lower()
    lab = (label or '').lower()
    if field_name:
        f = field_name.lower()
        if key in _TITLE_LISTS and f == 'label':
            return 'title'
        if f in ('title', 'heading', 'name', 'term', 'question', 'role', 'stat_label'):
            return 'heading'
        if f in ('label', 'button', 'cta', 'cta_label', 'button_label', 'link_label', 'link_text', 'action'):
            return 'button'
        if f in ('chip', 'badge', 'tag', 'status'):
            return 'heading'
        return 'body'
    if _TITLE_KEYS.match(k):
        return 'title'
    if k.endswith(('_eyebrow', '_kicker')):
        return 'label'
    if k.endswith(('_title', '_heading', '_h1', '_h2', '_name')) or 'heading' in lab:
        return 'heading'
    if k.endswith(('_button', '_btn', '_cta', '_submit', '_link_label', '_link_text', '_action')) or 'button' in lab:
        return 'button'
    if k.endswith('_label') or lab.endswith('label'):
        return 'label'
    return 'body'


def check_value(value, block_type: str, key: str = '', label: str = '', schema: list | None = None) -> list[tuple]:
    """Check one content block value. Returns [(where, Issue)], where is '' or 'row N, Field label'."""
    out: list[tuple] = []
    if block_type in ('text', 'textarea', 'html'):
        for i in check_text(value or '', kind='html' if block_type == 'html' else 'text',
                            label=role_for_block(key, label)):
            out.append(('', i))
    elif block_type == 'list' and isinstance(value, list):
        fields = [f for f in (schema or []) if f.get('type') in ('text', 'textarea', 'html')]
        for n, row in enumerate(value, 1):
            if not isinstance(row, dict):
                continue
            for f in fields:
                v = row.get(f['name'])
                if isinstance(v, str) and v.strip() and f['name'] not in MACHINE_FIELDS:
                    for i in check_text(v, kind='html' if f['type'] == 'html' else 'text',
                                        label=role_for_block(key, label, f['name'])):
                        out.append((f'row {n}, {f.get("label") or f["name"]}', i))
    return out


MACHINE_FIELDS = {'key', 'section', 'topics', 'slug', 'icon', 'kind', 'feature_key', 'status', 'id', 'target',
                  'sources', 'staff_notes', 'staff_note', 'source', 'url', 'href', 'topic', 'filter', 'tier_key', 'code',
                  'lang', 'field_sources', 'notes_staff'}


def staff_notice(where: str, issue: Issue, block_label: str = '') -> str:
    """The one-line, non-blocking notice shown to staff after a save."""
    place = ', '.join(p for p in (block_label, where) if p)
    msg = issue.message[len('Style check: '):] if issue.message.startswith('Style check: ') else issue.message
    head = 'Style check' + (' (worth a look)' if issue.severity == 'review' else '')
    s = f'{head}: {msg}'
    s += f' In "{place}": "{issue.snippet[:80]}".' if place else f' "{issue.snippet[:80]}".'
    if issue.suggestion and issue.suggestion.strip() and issue.suggestion != issue.snippet \
            and MASK not in issue.suggestion:
        s += f' Suggested: "{issue.suggestion[:80]}".'
    return s
