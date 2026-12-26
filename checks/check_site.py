#!/usr/bin/env python3
"""Checks the built site in docs/ (or the folder given). Fails loudly; prints a short result.
Standard library only; Python 3.10 or later.   python3 checks/check_site.py [folder]

What it cannot see: how a browser lays a page out (checks/look_check.py does part of that), whether the
HTML validates, and whether a link to another site still answers. "Zenodo's checksums" means the list
saved in src/releases/ on the date it names; this script never asks Zenodo."""
import zipfile
import hashlib, html, json, os, pathlib, re, shutil, subprocess, sys, tempfile, urllib.parse
from html.parser import HTMLParser
def _stopped(kind, value, tb, _here=str(pathlib.Path(__file__).resolve())):   # the file's path, kept: Python 3.13 removes __file__ before the hook runs
    """If the check itself breaks, say so in one plain line, not a traceback (the build check of candidate 4, C4-22). The line named is
    the last one of this file in the error's trace, even when the error came from inside Python's own library (run 7, S7)."""
    import traceback
    frames_ = traceback.extract_tb(tb) if tb else []
    own_ = [f for f in frames_ if str(pathlib.Path(f.filename).resolve()) == _here]
    where = (own_ or frames_ or [None])[-1]
    print('PROBLEMS:'); print(f' - the check stopped{f" at line {where.lineno} of {os.path.basename(where.filename)}" if where else ""}: {kind.__name__}: {value}')
sys.excepthook = _stopped

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUB = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'docs'
NAME = re.search(r'\bby\s+([A-Z][a-z]+ [A-Z][a-z]+)\s+is\s+marked\s+CC0', (ROOT / 'docs' / 'files' / '2026.4' / 'instruments' / 'LICENSE_RECORD_1_CC0.txt').read_text(encoding='utf-8')).group(1)   # the name no page may show, read from a release's license file
SURNAME = NAME.split()[-1]
BYLINE = 'Prepared by In-Kind Standard · Citizen-prepared working draft · Not legal advice'   # the project's name in place of the founder's since 18 November 2026, 16:26 (the Core's sheet CO-6, decision 2, brought forward)   # once: the home page's "Who prepares this work"
STATUS = 'Citizen-prepared working draft · Not legal advice'                               # on every page
GAPS = 'no county or city has adopted the model documents, no lawyer has reviewed them, and there is no organization yet.'
# The date line, the one sentence not counted in a page's words; it is taken out once, in this form only (run 7, S2).
DATE_LINE = r'Page updated \d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d\.'
MAIL = 'contact@inkindstandard.org'
TITLE = 'Model Instruments for Data Center Development in Florida Counties'   # the public title (Political Neutrality Policy, section 3.15)
LAW_PAGES = {x_['link'] for a_ in json.loads((ROOT / 'src' / 'shared' / 'answers.json').read_text(encoding='utf-8')) for x_ in a_['law'] if re.match(r'https://[\w.-]+\.(?:gov|us)/', x_['link'])}   # public bodies' own pages of law, as the shared files cite them
SHARED_GIVEN = ['makes a school board put donated work out to bid']
OUTSIDE = {'doi.org', 'screen.inkindstandard.org', 'docs.github.com'}   # the only hosts a page may link to
ALSO = {'https://github.com/InKindStandard/website',                     # and these two addresses: the site's own repository,
        'https://inkindstandard.org/funding/',                          # the funding statement's own address, in its license line,
        'https://independentsector.org/resource/charting-impact/',      # the two sources How In-Kind Standard Works v0.12 links,
        'https://ssir.org/articles/entry/making_founder_successions_work',
        # the public bodies' own pages behind the data center briefings (18 December 2026): the study the figures come from, and who sets electric rates in each state
        'https://jlarc.virginia.gov/landing-2024-data-centers-in-virginia.asp', 'https://jlarc.virginia.gov/pdfs/reports/Rpt598-2.pdf',
        'https://www.floridapsc.com/pscfiles/website-files/PDF/Publications/Consumer/Brochure/When_to_Call_the_PSC.pdf', 'https://psc.ga.gov/faqs/',
        'https://ors.sc.gov/consumers/how-rate-case-process-works/who-involved-and-what-are-their-roles',
        'https://ors.sc.gov/regulated-utilities/electric-natural-gas/electric/sc-public-service-authority-santee-cooper',
        'https://creativecommons.org/licenses/by/4.0/'}                  # and the license the license line names
# The license line for the site's own text, word for word (the founder's decision in the nonprofit project, step 60, choice 3 A;
# the wording as that project gave it in the shared log on 12 November 2026). The link's words carry four places where a line may
# break (<wbr>, which adds no character), so that at no width does a line begin with the mark that closes the bracket.
LICENSE = ('Except where otherwise noted, this page is licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). '
           'The name In-Kind Standard and its logo are not licensed, and material quoted from others stays under its own terms.')
LICENSE_HTML = ('<p class="lic">Except where otherwise noted, this page is licensed under CC BY 4.0 (<a href="https://creativecommons.org/licenses/by/4.0/">'
                'https://<wbr>creativecommons.org/<wbr>licenses/<wbr>by/<wbr>4.0/</a>). The name In-Kind Standard and its logo are not licensed, and material quoted from others '
                'stays under its own terms.</p>')
# Each license in plain words, as the Materials page gives it (C3-08).
GLOSS = {'CC0 1.0': 'free to use without credit', 'CC BY 4.0': 'free to use with credit and a note of any changes'}
# Words the home page takes from the nonprofit project's released pages, word for word.
# Since 12 November 2026 the site hosts the funding statement: AI_FULL and PAYS must also be in it, word for word (run 7, S4).
NOT_A = ('It is not a government body, a law firm, an advocacy group or a developer, and it enforces nothing. It takes no side on whether any '
         'project should be approved or built. It wants its documents used, but never asks a county or city to adopt one or to vote for or against anything.')   # How In-Kind Standard Works, section 1, without its pointer "(section 7)", which leads nowhere on another page
# Home's opening, the README, How we work and Press quote the three sentences that say what the project is, together (How In-Kind Standard Works v0.12, section 1; the nonprofit project's note of
# 17 December 2026, section 2).
WORKS_IS = 'In-Kind Standard is a nonpartisan, educational project. It gives communities and their local governments free model documents, plain explanations and public records about large projects, so that they can decide knowing the facts: what they could gain, and what it could cost them.'
WORKS_PLAN = "The plan is to do this in every state and for 18 kinds of project. So far, three states and three kinds are published. No date is set for the rest, which has no funding yet, and parts of it may not go ahead. The project's public pages show what a community could receive in all three states, for all three kinds. Its record of what counties and cities have done covers data centers only. Florida's part is published; Georgia's and South Carolina's parts are still being built, county by county."   # without its pointer "(section 6)", which leads nowhere on another page
WORKS_WHAT = WORKS_IS + ' ' + WORKS_PLAN
RECORDS_SO_FAR = " The project's public pages show what a community could receive in all three states, for all three kinds. Its record of what counties and cities have done covers data centers only. Florida's part is published; Georgia's and South Carolina's parts are still being built, county by county."   # How we work says this once, in its list of known gaps
WORKS_WHO = 'It is citizen-prepared and planned to become a charitable nonprofit.'
# Who decides the work. The build takes the sentence from src/notices.json, so that it stands in one place; it is held here too.
REVIEW = 'The founder sets the design and decides what is published.'   # this site's own pages
REVIEW_RELEASED = 'The founder sets the design and decides what is published.'   # the released texts the site hosts
AI_SITE_FULL = 'AI tools help draft and check the work. ' + REVIEW
AI_FULL = 'AI tools help draft and check the work. ' + REVIEW_RELEASED   # the funding statement v0.13
EVERY_ITEM = re.compile(r'reviews\s+every\s+item')
PAYS = 'No one but the founder has paid for it: the founder pays its small costs himself, and the project has received no money or other gifts.'   # the funding statement v0.5 (as in v0.4 and v0.3)
HOME_GAPS = ['No county or city has adopted the model documents yet, as far as we know, and no lawyer has reviewed them.',
             'Fees and mitigation amounts are blank until studies for the county or city that uses the documents supply them. None of those studies has been done.',
             'The project has no organization of its own yet, no fiscal sponsor (an established nonprofit that would oversee the work and hold its money) and no board.']   # How In-Kind Standard Works, "Known gaps"
# The line on AI tools (Political Neutrality Policy v0.20, section 3.19, which reads as in v0.19 and v0.18): a page that mentions AI tools carries
# these words. The two pages that say how the work is made carry their whole sentence, word for word: the home page the funding
# statement's (AI_FULL), the accessibility statement the site's own (AI_SITE).
AI_LINE = 'decides what is published'
AI_SITE = 'AI tools help build and check this site, and the founder decides what is published.'
# Words that name AI tools, read without regard to capitals: on a page, and in NOTICE.md, any of them asks for the line on AI tools
# (run 14, Must fix 2: the pages' list had no tool's name, the documents' list had them).
AI_NAMED = (r'\bA(?:\.\s?)?I\b|artificial intelligence|machine[- ]learning|deep[- ]learning|language models?|\bLLMs?\b|chatbots?|neural|generative'
            r'|\bGPT|\bClaude\b|ChatGPT|Copilot|Gemini')
def other_addresses(t):
    """Every email address in t but the contact address, read without regard to capitals. An address ends in letters, so a
    version such as axe-core@4.14.0 is not one; nor is git@github.com, GitHub's address for Git (runs 11 to 14). An address
    in the user part of a link is one too (run 14)."""
    return {m_.group(0).lower() for m_ in re.finditer(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}(?![A-Za-z])', t)} - {MAIL, 'git@github.com'}
# The words must say who reviews: the founder (the build check of candidate 7, N9). The two released forms say "every item" and "every page".
AI_LINE_RE = r'the founder ' + re.escape(AI_LINE) + '|' + re.escape(REVIEW) + '|' + re.escape(REVIEW_RELEASED)
# No release date is typed by hand. A date may be typed in a page's source in two places only: its "updated:" line, and a dated note
# that begins "Automated checks,", "By hand," or "Correction," (the accessibility statement's tests; a correction note on a release
# page). The rule looks for a date in words, day first or month first, a month with its year, and a date in figures.
MONTH_ = r'(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.?'
GAP_ = r'(?:\s|&nbsp;|&#160;|&#[xX][aA]0;)+'
DATE_TYPED = '|'.join([rf'\b\d{{1,2}}(?:st|nd|rd|th)?{GAP_}{MONTH_},?{GAP_}20\d\d\b', rf'\b{MONTH_}{GAP_}\d{{1,2}}(?:st|nd|rd|th)?,?{GAP_}20\d\d\b',
                       rf'\b{MONTH_}{GAP_}20\d\d\b', r'\b20\d\d[-/.]\d{1,2}[-/.]\d{1,2}\b', r'\b\d{1,2}[-/.]\d{1,2}[-/.]20\d\d\b',
                       # and, since the build check of candidate 7 (N8): "6-Nov-2026", "November the 6th, 2026", "the 6th of November, 2026"
                       rf'\b\d{{1,2}}[-/.]{MONTH_}[-/.]20\d\d\b', rf'\b{MONTH_}{GAP_}the{GAP_}\d{{1,2}}(?:st|nd|rd|th)?,?{GAP_}20\d\d\b',
                       rf'\bthe{GAP_}\d{{1,2}}(?:st|nd|rd|th)?{GAP_}of{GAP_}{MONTH_},?{GAP_}20\d\d\b'])
# A dated note's opening counts only where a paragraph or a list item begins (N8): elsewhere it could carry a release's date.
DATE_ALLOWED = (r'(?m)^updated:.*$|(?:(?<=<li>)|(?<=<p>))(?:Automated checks|By hand|Correction), \d{1,2} '
                r'(?:January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d')
# The cases in which personal details are shared, which the privacy statement names (Records and Privacy Policy v0.7, sections 4.3 and 4.6, which read as in v0.6).
# The list on the page must be these seven items and no other; the sentence on a service that holds details follows it.
CASES = ['where the law requires it;', "where another of the project's policies requires it, such as publishing donors' names and gifts;", 'with your consent;',
         'with any fiscal sponsor (an established nonprofit that would oversee the work and hold its money) or partner nonprofit, for the work it runs;',
         'with any lawyer or accountant the project engages, who is bound to keep them confidential;',
         "with emergency services, when a message shows that someone's safety is at immediate risk;",       # the limit is the Complaints Policy's, section 8.5
         'copies of messages that threaten or harass a person acting for the project, if that person goes to the police.']
SERVICE = ('A service that processes personal details for the project, bound in writing to keep them confidential, may hold them for that '
           'purpose only; that is not sharing.')                                                    # the policy's own sentence (section 4.3)
# The Contact page takes complaints about the project's own work, so it carries the released known gap on them, word for word
# (How In-Kind Standard Works v0.6, "Known gaps", the fifth, as in v0.5 and v0.4).
MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
# When a set for a further state or kind of project is published (the nonprofit project's note of 17 December 2026, section 2, its own words for the site).
FURTHER = ('a set is published only once the law it relies on has been read from its official text, it has passed its checks, and the founder decides to release it. '
           'Until a lawyer has reviewed a set, it says so at the top. No date is set.')
COMPLAINTS_GAP = ('Complaints about published work wait, with no date set, for an '
                  'advisory committee not yet formed. Reports of factual errors that show the official record '
                  'or text are checked now, and the work is corrected if the report is right.')
META = ['<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="light dark">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'self\'; style-src \'self\'; img-src \'self\'; font-src \'self\'; base-uri \'none\'; form-action \'none\'">',
        '<meta name="referrer" content="no-referrer">']
# Two-step sign-in: no page speaks of it except through the privacy statement's sentence below, which goes on the page
# when PRIVACY_SAYS_TWO_STEP is True. The founder decides when it does.
PRIVACY_SAYS_TWO_STEP = False
TWO_STEP = 'Every project account uses two-step sign-in where the service offers it.'
# Word budgets for each page's own words. Frame v0.3 (approved 11 November) set Home 250, Materials 200, a release 150, Contact 100,
# Privacy 350 and Accessibility 250. The Neutrality Test, the second check and the release editions of 11 to 12
# November added required words, so four budgets were proposed, and the founder approved them on 12 November (decision sheet 2,
# E4 A): Materials 235, a release 220, Contact 140 and Privacy 485, with a ceiling of 460 on all the home page's words. A page more than 20 percent over its budget fails, as the founder's rule sets.
# On 12 November 2026, 11:33, the founder approved the home page's ceiling at 480 in place of 460 (decision sheet 4, H2 A),
# since the released texts it quotes (How In-Kind Standard Works v0.4 and the funding statement v0.4) are 28 words longer than v0.3.
# Words marked as another project's are not counted, so a page that quotes may also carry a ceiling: the most words, of every kind,
# its main part may hold. Each page's heading block in src/pages/ gives its numbers, and they are read from there; they must equal the
# approved numbers held below. A release's own page also names its release there.
# On 12 November 2026, 13:44, the founder chose A on decision sheet 5: every page has a ceiling, the most own words its budget
# allows plus the words it quoted that day, rounded up to a multiple of ten (Home keeps 480). A release page's ceiling is approved
# with its page and held in RELEASE_CEILING; a page of another project's released pages may hold no more words, beside its date
# line, than those pages and the room its own budget leaves (C4-11 and N12 of the second check; decision sheet 6, A, 17:29).
BUDGET, CEILING, RELEASE_OF, THEIRS_OF = {}, {}, {}, {}
for f_ in sorted((ROOT / 'src' / 'pages').glob('*.html')):
    lines_ = f_.read_text(encoding='utf-8')[4:].split('\n---\n', 1)[0].splitlines()
    if any(':' not in l for l in lines_):   # named here, before the checks begin (run 7, N4)
        print('PROBLEMS:'); print(f' - src/pages/{f_.name}: a line of its heading block is not "key: value" (a blank line counts): {[l for l in lines_ if ":" not in l][0]!r}'); sys.exit(1)
    head_ = dict(l.split(':', 1) for l in lines_)
    path_ = head_['path'].strip()
    BUDGET[path_ if path_.endswith('.html') else path_ + 'index.html'] = int(head_['budget'])
    if 'ceiling' in head_: CEILING[path_ if path_.endswith('.html') else path_ + 'index.html'] = int(head_['ceiling'])
    if 'release' in head_: RELEASE_OF[path_ + 'index.html'] = head_['release'].strip()
    if 'theirs' in head_: THEIRS_OF[path_ + 'index.html'] = head_['theirs'].split()
# The places and the kinds of project come from their files, read here apart from the build: a folder in src/places/ for each place and a file in src/kinds/ for each kind, in alphabetical order by name
# (the founder's approval of 18 December 2026). Each edition of a release is named by its release and its own key, "2026.5/florida-data-centers", and exists where its data file does; a place's page where it has an edition.
def own_json_(f_): return json.loads(f_.read_text(encoding='utf-8'))
EVERY_PLACE = sorted(((own_json_(f_)['name'], f_.parent.name) for f_ in (ROOT / 'src' / 'places').glob('*/place.json')))
EVERY_KIND = sorted(((k_['name'], k_['set'], k_['part']) for k_ in (own_json_(f_) for f_ in (ROOT / 'src' / 'kinds').glob('*.json') if f_.name != 'documents.json')))
SET_NAME = {}
for n_, s_, _ in EVERY_KIND: SET_NAME[s_] = SET_NAME.get(s_, []) + [n_[0].lower() + n_[1:]]
EDITIONS = [(f'2026.5/{p_}-{k_}', s_, n_[0] if len(n_) == 1 else ', '.join(n_[:-1]) + ' and ' + n_[-1]) for s_, p_ in EVERY_PLACE for k_, n_ in SET_NAME.items() if (ROOT / 'src' / 'releases' / '2026.5' / f'{p_}-{k_}.json').is_file()]
PLACES = [(s_, p_) for s_, p_ in EVERY_PLACE if any(e_ == s_ for _, e_, _ in EDITIONS)]
KINDS = [x_ for x_ in EVERY_KIND if any(k_.endswith('-' + x_[1]) for k_, _, _ in EDITIONS)]
# A place's page has one of two lengths: the full cards of a place whose record is the Screen, or this site's own list.
PLACE_BUDGET = {f'could-receive/{p_}/index.html': (4600, 4600) for _, p_ in PLACES}
# The full lists (25 December 2026): a page for each place and each kind of project it has a set for. Their words are the shared files' (src/shared/), and each is held to them further down.
LISTS = {f'could-receive/{p_}/{f_.stem}/index.html': (p_, f_.stem) for s_, p_ in PLACES for f_ in sorted((ROOT / 'src' / 'kinds').glob('*.json')) if f_.name != 'documents.json' and f'2026.5/{p_}-{own_json_(f_)["set"]}' in {k_ for k_, _, _ in EDITIONS}}
PLACE_BUDGET.update({x_: (9700, 9700) for x_ in LISTS})
# One lasting address for each model private agreement: a page that opens the newest text at once.
LASTING = {x_.replace('could-receive/', 'private-agreement/', 1): v_ for x_, v_ in LISTS.items()}
PLACE_BUDGET.update({x_: (30, 30) for x_ in LASTING})
for k_, (b_, c_) in PLACE_BUDGET.items(): BUDGET[k_], CEILING[k_] = b_, c_
EDITION = {k_: (s_, n_) for k_, s_, n_ in EDITIONS}
HOSTED_ = ['2026.4'] + [k_ for k_, _, _ in EDITIONS]
NOTICES = json.loads((ROOT / 'src' / 'notices.json').read_text(encoding='utf-8'))
for k_ in EDITION: BUDGET[f'materials/{k_}/index.html'], RELEASE_OF[f'materials/{k_}/index.html'] = 340, k_
# Reader pages (the founder's request of 24 November 2026: "nothing should send the visitor to an unformatted Markdown page"): each hosted .md or .txt file of a
# release has a page at read/<release>/<record>/<name>/ that shows the file's text. The text is the release's, so it is held to the file word for word (reader_text_)
# and then set aside, like another project's released pages, before the page's own words are checked. READER_PAGE is the budget and ceiling of each one's own words,
# measured when they were made: 42 to 46 own words and at most 62 in all, so 46 and 70 (approved with them on merge).
READER_PAGE = (66, 82)   # 54 and 70 until 25 December 2026, when the line that says no personal name is shown added 6 words; 46 until 24 November 2026, when the line on the byline added 8 words (approved with it on merge)
def reader_slug_(name_): return pathlib.PurePosixPath(name_).stem.lower().replace('_', '-')
READER_OF = {}   # each reader page, by its address: the hosted file it shows. A file in both records has one page, under the record the release's data names for it.
SHARED_IN_ = {}  # (release, file name): that record
for rel_ in HOSTED_:
    d_ = PUB / 'files' / rel_
    rj_ = ROOT / 'src' / 'releases' / f'{rel_}.json'
    if rj_.is_file(): SHARED_IN_.update({(rel_, f_['file']): x_['record'] for x_ in json.loads(rj_.read_text(encoding='utf-8'))['shared'] for f_ in x_['files']})
    for f_ in sorted(d_.rglob('*')) if d_.is_dir() else []:
        if f_.is_file() and f_.suffix in ('.md', '.txt') and len(f_.relative_to(d_).parts) == 2 and SHARED_IN_.get((rel_, f_.name), f_.parent.name) == f_.parent.name:
            READER_OF[f'read/{rel_}/{f_.parent.name}/{reader_slug_(f_.name)}/index.html'] = f_
# A correction shown above a released text (the founder, 22 December 2026): its words are held here, it adds their number to that page's allowance, and it stands word for word on each page it
# names and on Updates and corrections, and on no other.
READER_FIX_SHA = {'truck-figure': '1db2fbce4c6503cd356c946a37b4c0780492145e5ed5ec637a606b7e78c1e43a',
                  'florida-hurricane-limits': '63157e89482613f8833d67c1280fc89a31a756caae30c3d54952e9a6158a8fa4',
                  'florida-data-centers-moratorium': 'd53c2b9c3c79b24ddb9529de55d91e560f2cef7d84691e648f4f98c651df1e91',
                  'south-carolina-moratoriums': '442fe8765ee3cfcd80a4b9a1fed695db7252bd3862d3af66d851e64bc0e6ab21',
                  'bar-report': '6aa4797a3a1485c98207ba1705111a9661c7028b6c1505034975774fa1aeba85',
                  'payment-in-lieu': 'b2934531cda4faef980726e669729df1af4a1f901ca5843e809f983994f626c9',
                  'two-model-forms': '17810a69d1dc52b973b3b112abbf9ebca9300905c749463eafd67f7ae33b96c1'}
READER_FIX = {}
def fix_words_(c_): return (c_['head'] + '\n' if 'head' in c_ else '') + c_['text']
def fix_shown_(c_): return [html.escape(x_, quote=False) for x_ in ([c_['head']] if 'head' in c_ else []) + c_['text'].split('\n\n')]
for c_ in NOTICES['reader_corrections']:
    if hashlib.sha256(fix_words_(c_).encode()).hexdigest() != READER_FIX_SHA.get(c_['key']): bad(f'src/notices.json: the correction {c_["key"]} is not in the words the founder approved')
    for p_ in c_['pages']:
        at_ = [r_ for r_, f_ in READER_OF.items() if f_.relative_to(PUB / 'files').as_posix() == p_]
        if len(at_) != 1: bad(f'src/notices.json: the correction {c_["key"]} names {p_}, which has {len(at_)} reading pages')
        for r_ in at_: READER_FIX.setdefault(r_, []).append(c_)
for q_ in PUB.rglob('*.html'):
    r_ = q_.relative_to(PUB).as_posix()
    if r_.startswith('files/'): continue
    page_ = q_.read_text(encoding='utf-8')
    for c_ in NOTICES['reader_corrections']:
        want_ = 1 if r_ == 'updates/index.html' or c_ in READER_FIX.get(r_, []) else 0
        for x_ in fix_shown_(c_):
            if page_.count(x_) != want_: bad(f'{r_}: words of the correction {c_["key"]} are there {page_.count(x_)} times, not {want_}: {x_[:50]}')
# What comes after today's places (the founder, 22 December 2026: the pages must not look as if the project stops at the states it covers). Every page that says what is covered either says itself what comes
# next, or ends with the site's one band, the same words on each, made from the published places and src/next.json.
AHEAD_RE = re.compile(r'<section class="ahead">.*?</section>', re.S)
AHEAD_WORDS, AHEAD_SAID = {}, set()
NEXT_ = json.loads((ROOT / 'src' / 'next.json').read_text(encoding='utf-8'))
SAYS_NEXT = {'index.html', 'funders/index.html', 'plans/index.html', 'sponsors/index.html', 'working-toward/index.html', 'updates/index.html'}   # these say it in their own words, or list what has changed
for q_ in PUB.rglob('*.html'):
    r_ = q_.relative_to(PUB).as_posix(); t_ = q_.read_text(encoding='utf-8'); found_a = AHEAD_RE.findall(t_)
    if len(found_a) > 1: bad(f'{r_}: the band on what comes next is there {len(found_a)} times')
    if found_a:
        w_ = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', found_a[0]))).strip(); AHEAD_SAID.add(w_); AHEAD_WORDS[r_] = len(re.findall(r"[A-Za-z0-9][\w'’.-]*", w_))
    elif r_ not in SAYS_NEXT and not r_.startswith(('files/', 'read/', 'materials/2026', 'briefings/')) and r_ not in ('funding/index.html', 'how-it-works/full/index.html') and not r_.startswith('policies/'):   # released texts, editions and briefings, each about its own place
        main_a = re.sub(r'<[^>]+>', ' ', t_[t_.index('<main'):t_.index('</main')])
        if all(s_ in main_a for s_, _ in PLACES): bad(f'{r_}: names every state covered today and does not say what comes next')
if len(AHEAD_SAID) != 1 or not all(x_ in next(iter(AHEAD_SAID)) for x_ in NEXT_['places'] + [s_ for s_, _ in PLACES] + [k_['name'].lower() for k_ in NEXT_['kinds']] + [f'{len(PLACES)} states down. {50 - len(PLACES)} to go.', f'{len(KINDS)} kinds of project down. {NEXT_["all_kinds"] - len(KINDS)} to go.']): bad(f'the band on what comes next is not in one form, naming today\'s places and what is next: {AHEAD_SAID}')
def reader_budget_(r_):   # a few of the release's document names are longer; a correction's words, with "Correction" and its date
    more_ = sum(len(fix_words_(c_).split()) + 4 for c_ in READER_FIX.get(r_, []))
    return (READER_PAGE[0] + more_, (87 if r_.startswith('read/2026.5/') else READER_PAGE[1]) + more_)
for r_ in READER_OF: BUDGET[r_], CEILING[r_] = reader_budget_(r_)
def reader_text_(rel_, t_):
    """A reader page with the release's text set aside, once that text is shown to be its file's, word for word: the same words and figures in the same
    order, the file's comments for machines (its SPDX license tags) left out; and each line of the contents is one of the page's headings."""
    m_ = re.search(r'<article class="doc theirs(?: has-toc)?" data-source="files/([^"]+)">(.*?)</article>', t_, flags=re.S)
    if not m_ or len(re.findall(r'<article\b', t_)) != 1: bad(f'{rel_}: no single <article class="doc theirs"> holding the file\'s text'); return t_
    src_ = READER_OF.get(rel_)
    if src_ is None or src_.relative_to(PUB / 'files').as_posix() != html.unescape(m_.group(1)): bad(f'{rel_}: shows {m_.group(1)}, not its own file'); return t_
    toc_ = re.findall(r'<nav class="toc toc-side"[^>]*>.*?</nav>|<details class="toc toc-top">.*?</details>', m_.group(2), flags=re.S)
    body_ = m_.group(2)
    for x_ in toc_: body_ = body_.replace(x_, '')
    sq_ = lambda x_: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x_))).strip()
    words_ = lambda x_: re.findall(r'[A-Za-z0-9]+', x_)
    shown_ = words_(html.unescape(re.sub(r'<[^>]+>', ' ', body_)))
    # The one change: no personal name is shown, in the byline, the license line, a license file or the attribution it asks for, and the page says so. The hosted file is unchanged.
    file_ = src_.read_text(encoding='utf-8'); given_, sur_ = NAME.split(); flat_ = re.sub(r'\s+', ' ', re.sub(r'<!--.*?-->', '', file_, flags=re.S))
    if re.search(rf'\b{given_}\b|\b{sur_}\b', html.unescape(body_)): bad(f'{rel_}: still shows the name')
    for o_, n_ in ((f'Prepared by {NAME} ·', 'Prepared by In-Kind Standard ·'), (f'Attribute to {NAME}.', 'Attribute to In-Kind Standard.'), (f', by {NAME} is marked CC0', ' is marked CC0'), (f'by {NAME} is licensed', 'by In-Kind Standard is licensed'), (f'{sur_}, {given_}. "Model', 'In-Kind Standard. "Model'),
                   *((f'law, {NAME} has waived all copyright and related or neighboring rights to this {w_}.', 'law, the person who applied CC0 to this document has waived all copyright and related or neighboring rights to it.') for w_ in ('instrument', 'document'))):
        flat_ = flat_.replace(o_, n_)
    says_ = 'set out for reading, with no personal name in it.' in t_
    if says_ != (NAME in re.sub(r'\s+', ' ', re.sub(r'<!--.*?-->', '', file_, flags=re.S))): bad(f'{rel_}: says that no personal name is in it, or does not, against its file')
    if shown_ != words_(flat_): bad(f'{rel_}: its text is not {src_.name} word for word, but for the name')
    heads_ = {sq_(re.sub(r'<[^>]+>', '', h_)) for h_ in re.findall(r'<h[2-6] id="[^"]+">(.*?)</h[2-6]>', body_)}
    for x_ in toc_:
        for e_ in re.findall(r'<a href="#[^"]+">(.*?)</a>', x_):
            if sq_(e_) not in heads_: bad(f'{rel_}: a line of its contents is not one of its headings: {sq_(e_)[:60]}')
    return t_.replace(m_.group(0), '')
ROOM = 1.05   # decision sheet 16, S2, option A (approved by the founder on 18 November 2026, 08:46): a page may be 5 percent over its budget, where decision sheet 2 allowed 20
# The numbers in force are also held here, so that a page cannot raise its own: its heading block must give exactly these. The founder approved them on 18 November 2026, 08:46 (decision sheet 16, S2 A), and Home's 415 and 1,540 by 10:17 (decision sheet 17), when its own words were 430; with the link to What communities could receive they are 433. What communities could receive has the 160 that frame v0.6 gives it (section 4) and the ceiling of
# decision sheet 5's rule, its measured 3,711 words rounded up to ten, for the founder's approval with the page (decision sheet 17, T4). Model documents' ceiling is 3,100, its measured 3,098 words rounded up to ten, with the three changes in the site's
# own words that the founder chose at 11:39 to name the series ("A"), approved with them when he merges. At 12:43 he asked that the benefits page and Home's section on it
# not read as data centers only; the line naming data centers as the first kind of project puts Home at 440 own words and 1,547 in all, so 420 and 1,550, approved with that change.
# Every release page has the release page's budget. A new page has none until the founder approves its frame; add it then.
# On 17 December 2026 the founder approved the frame for Release 2026.5 with its word limits (decision sheet 18, Y1 A). Each ceiling on all words is the page's measured words of that day, rounded
# up to ten (decision sheet 5, A), for his approval with the pages. Model documents was approved at 320 words of its own; its two tables, with twelve DOIs and the names of nine choices,
# need 435, which is put to him with the pages.
APPROVED = {'index.html': (640, 700), 'about/index.html': (1000, 1600), 'funders/index.html': (1000, 1050), 'materials/index.html': (800, 900), 'contact/index.html': (170, 240),
            'privacy/index.html': (600, 610), 'accessibility/index.html': (390, 420), '404.html': (40, 60),
            'funding/index.html': (35, None), 'how-it-works/full/index.html': (35, None), 'policies/index.html': (140, None), 'when-we-publish/index.html': (10, None),
            'policies/code-of-conduct/index.html': (35, None),
            'policies/compensation-policy/index.html': (35, None),
            'policies/conflict-of-interest-policy/index.html': (35, None),
            'policies/editorial-guidelines/index.html': (35, None),
            'policies/gift-acceptance-policy/index.html': (35, None),
            'policies/political-neutrality-policy/index.html': (35, None),
            'policies/records-and-privacy-policy/index.html': (35, None),
            'could-receive/index.html': (420, 480),
            'how-it-works/index.html': (1030, 1450), 'governance/index.html': (565, 590), 'plans/index.html': (930, 1080), 'sponsors/index.html': (1150, 1250),
            'records/index.html': (260, 300), 'press/index.html': (260, 300), 'updates/index.html': (2730, 2730), 'guide/index.html': (1160, 1160),
            'working-toward/index.html': (840, 850), 'complaints/index.html': (60, 110)}
APPROVED.update(PLACE_BUDGET)
# The briefings (18 December 2026): one page for each reader, state and kind of project, all made from src/briefs/ by briefs.py, with one budget.
BRIEF_READERS = ('community-groups', 'officials', 'residents', 'staff'); BRIEF_KINDS = ('automated-manufacturing', 'data-centers', 'logistics')
BRIEFS = [f'briefings/{w_}/{p_}/{k_}/index.html' for w_ in BRIEF_READERS for _, p_ in PLACES for k_ in BRIEF_KINDS]
for x_ in BRIEFS: BUDGET[x_], CEILING[x_] = APPROVED[x_] = (720, 760)
# The two story pages (the founder's approval of 22 December 2026, V1 A to V5 A and C1 A to C3 A): made by stories.py from the words he approved, which these checksums hold. Each page is read against its file further down.
STORIES = {'what-your-town-gets': '3f3b3e8241d945442557d399aad481a7bc3941f379d24330dd58db11990f1a54', 'after-20-years': '62d40860bb9f766f44d1e5cfd6614249cbbfd9240ea18e13ee2d1de4354f71dd'}
STORY_BUDGET = {'what-your-town-gets': (2330, 2330), 'after-20-years': (3150, 3150)}
for x_ in STORIES: BUDGET[f'{x_}/index.html'], CEILING[f'{x_}/index.html'] = APPROVED[f'{x_}/index.html'] = STORY_BUDGET[x_]
STUDIES = {u_.rstrip('.') for x_ in STORIES for u_ in re.findall(r'https://[^\s,<>|)]+', (ROOT / 'src' / 'stories' / f'{x_}.md').read_text(encoding='utf-8')) if not u_.startswith('https://doi.org/')}   # the studies' own pages, as the approved words cite them

# The limits of the pages drawn anew in December 2026 are set to the pages the founder approved as pictures on 17 December 2026; his reset of that day withdrew the earlier ones.
# The ceilings of Stage 1 are each page's measured words of 18 November 2026, rounded up to ten (decision sheet 5, A); the founder approved them with the pages (decision sheet 16, S2 A, 18 November 2026).
# Another project's released pages: each page's fragments, in order, and each fragment's SHA-256 as that project released it
# (the nonprofit project's folders Website_2026-12-25, Website_2026-12-25b and Website_2026-12-25c).
# The build places them unchanged; a new version comes in a new dated folder, and is added here when the founder approves the change.
RELEASED_PAGES = {'funding/index.html': ['nonprofit/Website_2026-12-25c/funding-statement.html'],
                  'how-it-works/full/index.html': ['nonprofit/Website_2026-12-25c/how-in-kind-standard-works.html'],
                  'policies/index.html': ['nonprofit/Website_2026-12-25/policies-page-note.html'],
                  'policies/code-of-conduct/index.html': ['nonprofit/Website_2026-12-25/code-of-conduct.html'],
                  'policies/compensation-policy/index.html': ['nonprofit/Website_2026-12-25/compensation-policy.html'],
                  'policies/conflict-of-interest-policy/index.html': ['nonprofit/Website_2026-12-25b/conflict-of-interest-policy.html'],
                  'policies/editorial-guidelines/index.html': ['nonprofit/Website_2026-12-25/editorial-guidelines.html'],
                  'policies/gift-acceptance-policy/index.html': ['nonprofit/Website_2026-12-25/gift-acceptance-policy.html'],
                  'policies/political-neutrality-policy/index.html': ['nonprofit/Website_2026-12-25/political-neutrality-policy.html'],
                  'when-we-publish/index.html': ['nonprofit/Website_2026-12-25/publishing-schedule.html'],
                  'policies/records-and-privacy-policy/index.html': ['nonprofit/Website_2026-12-25b/records-and-privacy-policy.html']}
RELEASED_SHA = {'nonprofit/Website_2026-12-25/code-of-conduct.html': 'c53f3445aac8dad4e9b4ab5d3a701c7fdab76078560620a7a643217da5253d3f',
                'nonprofit/Website_2026-12-25/compensation-policy.html': '3a494ea95db526801aa6203c21a12d7d993cf2b0bd6067b5c30f866d584de470',
                'nonprofit/Website_2026-12-25b/conflict-of-interest-policy.html': '0bd51888b2e33db84948db0ff23147e8850de960a03b380a99f3b4d6787268ab',
                'nonprofit/Website_2026-12-25/editorial-guidelines.html': '7734fd05638e555184036fd0a0272f4434c380242c67ec7f783e5481eaffb8ce',
                'nonprofit/Website_2026-12-25c/funding-statement.html': '8bd5bcedb64c3b14e1c9d21d20e8af4f4f462ea52b4ed0f362deceb19f4f8b31',
                'nonprofit/Website_2026-12-25/gift-acceptance-policy.html': '4349589172096fbd2f94377d5659ee4c5331247020e70606c905a628da70a55e',
                'nonprofit/Website_2026-12-25c/how-in-kind-standard-works.html': 'd96e6899856b08356a26b4cd21f2c576834ea66a597308365cc98d4a88ff1eef',
                'nonprofit/Website_2026-12-25/policies-page-note.html': '1995d2885789982924ec2c7465a50cf93c4f5e815c0e83114692a4b171ba61cd',
                'nonprofit/Website_2026-12-25/political-neutrality-policy.html': 'fd83a6e212f74a3db3b198bc316e296c5d6befe2f5ced910108aee70deec5630',
                'nonprofit/Website_2026-12-25/publishing-schedule.html': '7d2a94e8bff05f28429246c65c139c93956cb623f8c7a591871f586baa084700',
                'nonprofit/Website_2026-12-25b/records-and-privacy-policy.html': 'a5743304afdf9f28d297a10caa08a6f615c90566fa2621d8b106589dee24b609'}
SCREEN = 'https://screen.inkindstandard.org/'
SITE = 'https://inkindstandard.org/'
def printed_address_(href_, rel_):
    """The address a link to another page of the site shows on paper: the link as written, made whole from the page's own address, with a folder's index.html left off."""
    own_ = '' if rel_ == 'index.html' else (rel_[:-len('index.html')] if rel_.endswith('/index.html') else rel_)
    full_ = urllib.parse.urljoin(SITE + own_, html.unescape(href_))
    return full_[:-len('index.html')] if full_.endswith('/index.html') else full_
# The three lists of links in every page's header, each with its label and in order (frame v0.6, section 4, "On every page": the readers' links above the menu;
# a page joins the menu only once it is live), and the footer's lists (the same section; the funding page's link is in the footer, as the frame places it).
# Addresses are read from the site's root; the Screen is another site's page.
# The whole menu since the founder's request of 18 November 2026, 16:03 ("I want this to look complete").
# Since the design approved on 17 December 2026 the header has two lists: five links on a wide page, and the whole menu behind the Menu button.
NAVS = [('Main', [('about/', 'About us')]),   # one link in the header since the layout approved on 18 December 2026
        ('Main, at phone width', [('about/', 'About us'), ('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('https://screen.inkindstandard.org/', 'What a large project could bring, by state'), ('records/', 'Public records'), ('what-your-town-gets/', 'When the machines do the work'), ('after-20-years/', 'What is left after 20 years?'), ('how-it-works/', 'How we work'), ('funders/', 'For funders'), ('governance/', 'Governance'), ('plans/', 'What comes next'), ('press/', 'Press'), ('contact/', 'Contact')])]
FOOT = [('The work', [('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('https://screen.inkindstandard.org/', 'What a large project could bring, by state'), ('records/', 'Public records')]),
        ('Why we do this', [('what-your-town-gets/', 'When the machines do the work'), ('after-20-years/', 'What is left after 20 years?')]),
        ('The project', [('how-it-works/', 'How we work'), ('governance/', 'Governance'), ('plans/', 'What comes next'), ('funding/', 'Who pays for the work'), ('updates/', 'Updates and corrections')]),
        ('This site', [('funders/', 'For funders'), ('press/', 'Press and citation'), ('contact/', 'Contact'), ('privacy/', 'Privacy statement'), ('accessibility/', 'Accessibility statement')])]
RELEASE_PAGE = 340   # every release page's budget (320 since every set links to its guides' section 2, 18 December 2026; before that decision sheet 2, E4 A gave 220; the page's own words are 268 since run 19, N4, so 270, approved on decision sheet 16, S2 A, 18 November 2026)
# The logo's mark, the browser icon and the two full-colour files, held as approved (logo kit v2.3; decision sheet 15, X6 A, 17 November 2026). A new mark, icon or file
# also needs its checksum here, with the founder's approval (the runbook, section 6). The mark is src/logo.inc after its note, as the build takes it.
# The two full-colour files and the icon recolored to the founder's palette B on 24 November 2026 ("B. I think I'd rather it be true to the spectrum"), approved on merge.
MARK_SHA = '9aca9bd910f141b4b772a8c19b8f2d4f60f23b0d0e2af4a54036d8f42b0c9ae5'
ICON_SHA = 'fe3d018754c7d158cf1093b294276f3abe275be206e772f3fbb61202cfa85b99'
LOGO_FILES = {'assets/logo.svg': '47bf522435e93b54bad8cda09f89203e22540ea1aa20b6d31c50f9ad1a44171c',            # the mark on navy
              'assets/logo-on-cream.svg': 'e8f66e53aedc4f53c16376efbcbd9828726e2df8763189c1b05639c7beccaf93'}   # and on cream: the only image files on the site
# The edition pages share one text, so their own ceilings are held here, not in its heading block. A new edition has the longest of them until its own is measured and approved.
RELEASE_CEILING = {'2026.4': 1750, '2026.5/florida-data-centers': 2720, '2026.5/florida-logistics-manufacturing': 3110, '2026.5/georgia-data-centers': 1970, '2026.5/georgia-logistics-manufacturing': 2870, '2026.5/south-carolina-data-centers': 1970, '2026.5/south-carolina-logistics-manufacturing': 2890}
for k_ in EDITION: CEILING[f'materials/{k_}/index.html'] = RELEASE_CEILING.setdefault(k_, 2600)
VOID = {'meta', 'link', 'img', 'br', 'hr', 'input', 'source', 'path', 'wbr'}
# The 41 elements whose start tag ends an open paragraph (the HTML standard's parsing rules), so none may sit inside one.
BLOCKS = {'address', 'article', 'aside', 'blockquote', 'center', 'dd', 'details', 'dialog', 'dir', 'div', 'dl', 'dt', 'fieldset', 'figcaption',
          'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hgroup', 'hr', 'li', 'listing', 'main', 'menu', 'nav', 'ol', 'p',
          'plaintext', 'pre', 'search', 'section', 'summary', 'table', 'ul', 'xmp'}
AVOID = [r'\brights\b', r'\buniversal\b', '—', r'\bequity\b', r'\bBig Tech\b', r'\bfair share\b', r'\bNIMBY\b',
         r'\bred tape\b', r'\bvulnerable\b', r'\bmarginalized\b', r'\bfrontline\b', r'\bCP\b']
problems = []
def bad(msg):
    if msg not in problems: problems.append(msg)   # a fault met twice is named once (run 8, the build check, Note 3)
def stop_now(msg):
    """Stops the check with the problems found so far and this one (run 9, the build check, Note 1)."""
    print('PROBLEMS:'); [print(' -', x) for x in problems + [msg]]; sys.exit(1)
def json_of(path):
    """A JSON file of the site's, read; one that is missing or not valid JSON stops the check with its name (run 8, the build
    check, Note 3; run 9, Note 1)."""
    rel_ = path.relative_to(ROOT).as_posix()
    try: return json.loads(path.read_bytes().decode('utf-8'))
    except FileNotFoundError:
        tool_ = (f'; make it with python3 tools/make_release_data.py {path.name[:-len(".json")]} (the runbook, section 4)'
                 if path.parent.name == 'releases' and not path.name.endswith('.zenodo.json') else '')
        stop_now(f'{rel_}: missing{tool_}')
    except json.JSONDecodeError as e_:
        stop_now(f'{rel_}: not valid JSON, line {e_.lineno}, column {e_.colno}: {e_.msg}')
# An attribute in a start tag as written: its name, the spaces around "=", and its value with its quotes (run 8, Should fix 1).
ATTR_FORM = re.compile(r'''\s+([^\s"'>/=]+)(?:(\s*)=(\s*)("[^"]*"|'[^']*'|[^\s"'=<>`]+))?''')
def sums_of(path):
    """A checksum list as sha256sum writes it: \"<64 hex>  <name>\", or \"<64 hex> *<name>\" in its binary form (run 7, N4)."""
    out_ = {}
    for l in path.read_text(encoding='utf-8').splitlines():
        if not l.strip(): continue
        m = re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', l.strip())
        if not m: bad(f'{path.relative_to(ROOT).as_posix()}: a line not in the form sha256sum writes (64 lowercase hex digits, two spaces or a space and *, a file name): {l[:60]!r}'); continue
        out_[m.group(2)] = m.group(1)
    return out_
# No page asks for gifts until the organization or its fiscal sponsor is registered (Gift Acceptance Policy, section 4.3;
# frame v0.4, section 4: the funding page asks for nothing). Read in the site's own words and in what a reader meets in attributes (run 7, S8).
ASK = [r'\bdonat(?:e|es|ed|ing|ion|ions)\b', r'\bgive to\b', r'\bsupport us\b', r'\bsupport (?:the|our) (?:project|work)\b', r'\bmake a gift\b',
       r'\bcontribute to (?:the|our) (?:project|work)\b', r'\bsponsor us\b', r'\bbecome a (?:donor|sponsor|member)\b', r'\bfund (?:us|our work|the project)\b']
# The asset files, by name: every file in src/assets/ is published, so nothing else may be there (run 7, N1).
ASSETS = {'site.css', 'read.css', 'brief.css', 'story.css', 'ahead.css', 'list.css', 'site.js', 'favicon.ico', 'logo.svg', 'logo-on-cream.svg', 'fonts/AtkinsonHyperlegibleNext-wght.woff2', 'fonts/AtkinsonHyperlegibleNext-Italic-wght.woff2', 'fonts/OFL-AtkinsonHyperlegibleNext.txt',
          'fonts/AtkinsonHyperlegibleMono-wght.woff',
          'fonts/OFL-AtkinsonHyperlegible.txt', 'fonts/OFL-AtkinsonHyperlegibleMono.txt'}

class Page(HTMLParser):
    """Collects tags, text and links. Text inside an element of class "theirs" (another project's words) or
    "fixed" (the standard known-gaps notice) is not counted against a page's word budget."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.tags, self.own_text, self.all_text, self.main_text, self.unbalanced, self.links = [], [], [], [], [], [], []
        self.their_text = []; self.units = []; self.unit = None   # units: another project's words, one for each run of text between block tags
        self.in_main = 0; self.skip = 0; self.link = None
        # Run 8, the build check: where each tag sits (the open tags around it, with their classes), each start tag as written,
        # and the menu's links and loose words, so that the rules read the parsed page and not one way of writing it.
        self.ancestors, self.raw, self.classes_open, self.navs, self.cur_nav, self.link_aria = [], [], [], [], None, None
    def flush_(self):
        s_ = re.sub(r'\s+', ' ', ''.join(self.unit or [])).strip()
        if s_: self.units.append(s_)
        self.unit = [] if self.skip else None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs); self.tags.append((tag, a)); self.ancestors.append(tuple(self.classes_open)); self.raw.append(self.get_starttag_text() or '')
        if tag == 'main': self.in_main += 1
        if self.skip and tag in UNIT_BREAKS: self.flush_()
        if self.skip and tag == 'span' and self.stack and self.stack[-1][0] == 'li': self.flush_()   # a document's name and its version stand in two spans of one list item
        if tag in BLOCKS and any(x == 'p' for x, _ in self.stack): self.unbalanced.append(f'<{tag}> inside a paragraph')
        if tag in VOID: return
        t = bool({'theirs', 'fixed'} & set((a.get('class') or '').split()))
        if t and not self.skip and self.in_main: self.unit = []   # the outermost element of another project's words begins
        self.stack.append((tag, t)); self.skip += t; self.classes_open.append((tag, frozenset((a.get('class') or '').split())))
        if tag == 'nav': self.cur_nav = {'label': a.get('aria-label'), 'links': [], 'loose': []}; self.navs.append(self.cur_nav)
        if tag == 'a': self.link = [a.get('href') or '', a.get('class') or '', '']; self.link_aria = a.get('aria-current')
    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, dict(attrs))); self.ancestors.append(tuple(self.classes_open)); self.raw.append(self.get_starttag_text() or '')
        if tag in BLOCKS and any(x == 'p' for x, _ in self.stack): self.unbalanced.append(f'<{tag}> inside a paragraph')
        if self.skip and tag == 'br': self.flush_()
    def handle_endtag(self, tag):
        if tag == 'main': self.in_main -= 1
        if tag == 'a' and self.link:
            self.links.append(tuple(self.link))
            if self.cur_nav is not None: self.cur_nav['links'].append((self.link[0], self.link[2], self.link[1], self.link_aria))
            self.link = None
        if tag == 'nav': self.cur_nav = None
        if self.skip and tag in UNIT_BREAKS: self.flush_()
        if self.skip and tag == 'span' and len(self.stack) > 1 and self.stack[-2][0] == 'li': self.flush_()
        if not self.stack or self.stack[-1][0] != tag: self.unbalanced.append(tag)
        else: self.skip -= self.stack.pop()[1]; self.classes_open.pop()
        if not self.skip and self.unit is not None: self.flush_()   # the outermost element of another project's words closed
    def handle_data(self, data):
        self.all_text.append(data)
        if self.link: self.link[2] += data
        elif self.cur_nav is not None: self.cur_nav['loose'].append(data)
        if self.in_main: self.main_text.append(data)
        if self.in_main and not self.skip: self.own_text.append(data)
        if self.in_main and self.skip:
            self.their_text.append(data)
            if self.unit is not None: self.unit.append(data)

UNIT_BREAKS = BLOCKS | {'td', 'th', 'tr', 'thead', 'tbody', 'br', 'li', 'dd', 'dt', 'summary', 'text', 'g'}   # where one run of another project's words ends and the next begins
BLOCK_TAGS_ = r'(?:address|article|aside|blockquote|br|dd|details|div|dl|dt|figcaption|figure|footer|h[1-6]|header|hr|li|main|nav|ol|p|pre|section|summary|table|tbody|td|tfoot|th|thead|tr|ul)'
def block_text(h):
    """A page's words with a space at every block tag and none at an inline one, so that a phrase can be tested across table cells and definition lists."""
    h = re.sub(r'<(script|style|svg)\b.*?</\1>', ' ', h, flags=re.S)
    h = re.sub(rf'</?{BLOCK_TAGS_}\b[^>]*>', ' ', h)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()
def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
def contrast(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)
def unbroken(line):
    """The byline or status line as build.py writes it: each part in a span, the words unchanged."""
    parts = line.split(' · ')
    return ' '.join(f'<span class="nb">{html.escape(p)}{" ·" if i < len(parts) - 1 else ""}</span>' for i, p in enumerate(parts))
def exact(target):
    """True if the file exists under PUB with exactly these letters. Windows and macOS ignore case; the host does not."""
    here = PUB
    for part in target.relative_to(PUB).parts:
        if not here.is_dir() or part not in os.listdir(here): return False
        here = here / part
    return here.is_file()

def ignored(pattern, path):
    """True if one .gitignore line names this path (relative to the site's folder, with / between parts), or a folder on its
    way, read without regard to capitals, which errs toward naming it: a line that ends in / names a folder; one with a / before
    its end is read from the site's folder; any other names a file or folder at any depth; * and ? stand for anything but /,
    **/ for any number of folders, and a closing /** for all that a folder holds. A line that begins with ! names nothing. Only
    the rule that keeps the published folder in the repository (N5) uses it (run 16)."""
    if pattern.startswith('!'): return False
    folder_only = pattern.endswith('/'); p = pattern.rstrip('/'); anchored = '/' in p; p = p.lstrip('/')
    toks_, rx_ = re.findall(r'\*\*/|\*\*|\*|\?|[^*?]+', p), ''
    for i_, tok_ in enumerate(toks_):
        if tok_ == '**/': rx_ += '(?:[^/]*/)*'
        elif tok_ == '**' and i_ == len(toks_) - 1 and rx_.endswith('/'): rx_ += '.*'
        elif tok_ in ('*', '**'): rx_ += '[^/]*'
        elif tok_ == '?': rx_ += '[^/]'
        else: rx_ += re.escape(tok_)
    parts = path.split('/')
    for k in range(1, len(parts) + 1):
        if folder_only and k == len(parts): break
        if re.fullmatch(rx_, '/'.join(parts[:k]) if anchored else parts[k - 1], flags=re.I): return True
    return False

# 1. The published pages are what the assembling script writes, and the release data is what its tool makes.
if PUB == ROOT / 'docs':
    r = subprocess.run([sys.executable, str(ROOT / 'build.py'), '--check'], capture_output=True, text=True)
    if r.returncode: bad('build: ' + (r.stderr or r.stdout).strip())
# GitHub Pages builds a folder published from a branch with Jekyll, whose default plugins cannot be turned off, unless the folder
# holds an empty .nojekyll (GitHub's own pages, read 12 November 2026). The hosted files are to be served exactly as released.
if not (PUB / '.nojekyll').is_file(): bad('.nojekyll is missing from the published folder: without it GitHub Pages runs Jekyll on it')
# The CNAME file GitHub writes into the published folder when the custom domain is set names the domain and nothing else, and the
# build keeps it, as it keeps the hosted files (the build check of candidate 7, N4).
if (PUB / 'CNAME').is_file() and (PUB / 'CNAME').read_bytes() not in (b'inkindstandard.org', b'inkindstandard.org\n'): bad('CNAME: it must read exactly "inkindstandard.org"')
build_text_ = (ROOT / 'build.py').read_text(encoding='utf-8')
if PUB == ROOT / 'docs' and (len(re.findall(r'^\s*KEPT\s*(?:[-+|&^]?=)', build_text_, flags=re.M)) != 1 or re.search(r'\bKEPT\s*\.\s*(?:add|discard|remove|clear|pop|update|difference_update|intersection_update|symmetric_difference_update)\b', build_text_)):
    bad('build.py: KEPT is set more than once, or changed after it is set (run 7, N2)')
if PUB == ROOT / 'docs' and "KEPT = {'files', 'word', 'CNAME'}" not in build_text_: bad("build.py: KEPT must be {'files', 'word', 'CNAME'}, so that a build never deletes the hosted files or GitHub's CNAME file")
# What the build keeps, tried (run 8, the build check, Note 2): a build in a scratch copy of build.py and src/, with a CNAME file
# and a hosted file in its docs/, keeps both and removes a stray file.
if PUB == ROOT / 'docs':
    with tempfile.TemporaryDirectory() as tmp_:
        s_ = pathlib.Path(tmp_) / 'site'; (s_ / 'docs').mkdir(parents=True)
        shutil.copytree(ROOT / 'docs' / 'files', s_ / 'docs' / 'files')   # the build reads the hosted Plain Language Guide (the eight steps on Materials), so a clean copy needs the hosted files
        shutil.copy2(ROOT / 'build.py', s_ / 'build.py'); shutil.copy2(ROOT / 'briefs.py', s_ / 'briefs.py'); shutil.copy2(ROOT / 'stories.py', s_ / 'stories.py'); shutil.copy2(ROOT / 'lists.py', s_ / 'lists.py'); shutil.copytree(ROOT / 'src', s_ / 'src', ignore=shutil.ignore_patterns('desktop.ini'))
        shutil.copytree(ROOT / 'docs' / 'word', s_ / 'docs' / 'word'); (s_ / 'docs' / 'CNAME').write_text('inkindstandard.org\n', encoding='utf-8'); (s_ / 'docs' / 'files' / 'kept.txt').write_text('a hosted file\n', encoding='utf-8')
        (s_ / 'docs' / 'stray.txt').write_text('not part of the site\n', encoding='utf-8')
        r_ = subprocess.run([sys.executable, '-B', str(s_ / 'build.py')], capture_output=True, text=True)
        if r_.returncode or not (s_ / 'docs' / 'CNAME').is_file() or not (s_ / 'docs' / 'files' / 'kept.txt').is_file() or (s_ / 'docs' / 'stray.txt').exists():
            bad('build.py: a build in a scratch copy did not keep docs/CNAME and docs/files, or kept a stray file' + (f': {(r_.stderr or r_.stdout).strip()[-120:]}' if r_.returncode else ''))
# Nothing in .gitignore keeps the published folder, or any file in it, out of the repository (N5).
if PUB == ROOT / 'docs' and (ROOT / '.gitignore').is_file():
    lines_ = [l.strip() for l in (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines() if l.strip() and not l.strip().startswith('#')]
    for f_ in sorted(q for q in PUB.rglob('*') if q.is_file() and q.name != 'desktop.ini'):   # Windows adds desktop.ini; .gitignore keeps it out on purpose
        hit_ = next((l for l in lines_ if ignored(l, 'docs/' + f_.relative_to(PUB).as_posix())), None)
        if hit_: bad(f'.gitignore: the line "{hit_}" keeps docs/{f_.relative_to(PUB).as_posix()} out of the repository'); break

# The DOIs the site may link to: the saved Zenodo lists, and the earlier releases.
def zenodo_list_ok_(z_):   # the keys this check reads from a saved list (run 20, Note 2: a list without "release" stopped the check with a bare KeyError)
    return (isinstance(z_, dict) and 'release' in z_ and isinstance(z_.get('records'), dict) and bool(z_['records'])
            and all(isinstance(r_, dict) and {'doi', 'conceptdoi', 'files', 'total'} <= set(r_) and isinstance(r_['files'], list)
                    and all(isinstance(f_, dict) and {'name', 'size'} <= set(f_) for f_ in r_['files']) for r_ in z_['records'].values()))
for f_ in sorted((ROOT / 'src' / 'releases').rglob('*.zenodo.json')):
    if not zenodo_list_ok_(json_of(f_)):
        stop_now(f'src/releases/{f_.name}: the saved list lacks "release" or "records", or a record in it lacks "doi", "conceptdoi", "total" or "files" with names and sizes; save Zenodo\'s list of the release\'s files there again (the runbook, section 4)')
zlists = {f.relative_to(ROOT / 'src' / 'releases').as_posix()[:-len('.zenodo.json')]: json_of(f) for f in sorted((ROOT / 'src' / 'releases').rglob('*.zenodo.json'))}
if sorted(zlists) != sorted(HOSTED_): bad(f'src/releases: the saved Zenodo lists are {sorted(zlists)}; the site hosts {sorted(HOSTED_)}')
for k_, z_ in zlists.items():
    if k_ != (z_['release'] + '/' + z_['edition'] if 'edition' in z_ else z_['release']): bad(f'src/releases/{k_}.zenodo.json: the list names another release or edition')
for f_ in sorted((ROOT / 'src' / 'releases').rglob('*.json')):   # each release's data has the saved Zenodo list it is made from; without it the release pages cannot be checked
    if f_.name != 'earlier.json' and not f_.name.endswith('.zenodo.json') and not f_.with_name(f_.name[:-len('.json')] + '.zenodo.json').is_file():
        stop_now(f'src/releases/{f_.name[:-len(".json")]}.zenodo.json: missing; save Zenodo\'s list of the release\'s files there (the runbook, section 4)')
if not zlists: stop_now('src/releases: no saved Zenodo list (*.zenodo.json), so the site has no release to show (the runbook, section 4)')
earlier = json_of((ROOT / 'src' / 'releases' / 'earlier.json'))['releases']
dois = {r[k] for z in zlists.values() for r in z['records'].values() for k in ('doi', 'conceptdoi')} | {e[k] for e in earlier for k in ('instruments', 'guide')}

pages = sorted(PUB.rglob('*.html'))
if sorted(p.relative_to(PUB).as_posix() for p in pages) != sorted(BUDGET): bad(f'pages are not the expected set: {[p.relative_to(PUB).as_posix() for p in pages]}')
def release_page(rel):
    """A release's own page: at materials/<number>/, its heading block naming that release, with Zenodo's list of it saved."""
    m = re.fullmatch(r'materials/(\d{4}\.\d+(?:/[a-z0-9-]+)?)/index\.html', rel)
    return bool(m) and RELEASE_OF.get(rel) == m.group(1) and m.group(1) in zlists
for rel_ in sorted(BUDGET):
    want_ = (290 if RELEASE_OF.get(rel_) == '2026.4' else RELEASE_PAGE, RELEASE_CEILING.get(RELEASE_OF.get(rel_))) if release_page(rel_) else reader_budget_(rel_) if rel_ in READER_OF else APPROVED.get(rel_)
    if want_ is None: bad(f'{rel_}: no approved word budget; it is added to APPROVED once the founder approves the page\'s frame')
    elif (BUDGET[rel_], CEILING.get(rel_)) != want_: bad(f'{rel_}: its heading block gives budget {BUDGET[rel_]} and ceiling {CEILING.get(rel_)}; the approved are {want_[0]} and {want_[1]}')
    elif want_[1] is None and rel_ not in RELEASED_PAGES: bad(f'{rel_}: no approved ceiling on all its words; it is added once the founder approves one (decision sheet 5)')
# The funding page's own words are the one line decision sheet 6 approved (A, 17:29) and nothing else: it says that the policies
# its texts name are not on the site yet. It comes off, or is reworded, in the change that publishes the first policy it names
# (decision sheet 6; run 8, the words check, Note 2).
POLICIES_GAP = 'The Complaints Policy and the Advisory Committee Charter are not on this site yet. A copy of either is sent to anyone who asks at contact@inkindstandard.org.'
shared, counts, every, names, texts, theirs, texts_own, units_ = {}, {}, {}, {}, {}, {}, {}, {}
for p in pages:
    rel = p.relative_to(PUB).as_posix(); t = p.read_text(encoding='utf-8')
    if rel in READER_OF: t = reader_text_(rel, t)
    block = ''
    if rel in RELEASED_PAGES or rel in THEIRS_OF:
        names_ = RELEASED_PAGES.get(rel)
        if THEIRS_OF.get(rel) != names_: bad(f'{rel}: its heading block names the released pages {THEIRS_OF.get(rel)}; the check holds {names_}. A new version also needs RELEASED_PAGES and RELEASED_SHA in this check, with the founder\'s approval (the runbook, section 5)')
        parts_ = []
        for name_ in names_ or []:
            f_ = ROOT / 'src' / 'released' / name_
            b_ = f_.read_bytes() if f_.is_file() else b''
            sums_ = sums_of(f_.parent / 'SHA256SUMS.txt') if (f_.parent / 'SHA256SUMS.txt').is_file() else {}
            if hashlib.sha256(b_).hexdigest() != RELEASED_SHA.get(name_) or sums_.get(f_.name) != RELEASED_SHA.get(name_): bad(f'src/released/{name_}: not the file as released (its SHA-256, or its checksum list, differs from what the check holds)')
            parts_.append(b_.decode('utf-8', 'replace').replace('<table>', '<div class="scroll"><table class="ledger">').replace('</table>', '</table></div>').replace('<th>', '<th scope="col">'))   # a released table in the site's frame, its words as released
        block = '<div class="theirs released">\n' + ''.join(parts_) + '</div>'
        t = re.sub(r' data-label="[^"]*"', '', t)   # a column's own name, carried by its cell for phone width; no word of the text
        # Sections that open and close (the founder, 18 December 2026): the marks the build puts around a section are taken off, and what is left must be the released file, unchanged.
        folded_ = t
        def unfold_(m_):
            x_ = m_.group(0).replace('<details class="fold run" open data-fold><summary>', '<p>').replace('</summary><p class="run">', '').replace('</summary><section class="run">', '</p>').replace('</section></details>', '')
            return x_.replace('<details class="fold" open data-fold><summary>', '').replace('</summary>', '').replace('</details>', '')
        t = re.sub(r'<main\b.*?</main>', unfold_, t, flags=re.S)
        main_ = re.search(r'<main\b[^>]*>(.*?)</main>', t, flags=re.S)
        if not main_ or re.sub(r' data-label="[^"]*"', '', main_.group(1)).count(block) != 1: bad(f'{rel}: the released pages are not in the main text once, whole and unchanged, in order')
    own_html = t.replace(block, '') if block else t   # the page without another project's released words
    pg = Page(); pg.feed(folded_ if block else t); pg.close()
    released_words = None   # on a page of another project's released pages, the words of those pages are its ceiling (decision sheet 5, A)
    if block:
        pb_ = Page(); pb_.feed('<main>' + block + '</main>'); pb_.close()
        released_words = len(re.findall(r"[A-Za-z0-9][\w'’.-]*", re.sub(r'\s+', ' ', ' '.join(pb_.main_text))))
    pg_own = Page(); pg_own.feed(own_html); pg_own.close()
    if pg.unbalanced or pg.stack: bad(f'{rel}: tags do not balance {pg.unbalanced or pg.stack}')
    if not t.startswith('<!DOCTYPE html>\n<html lang="en">'): bad(f'{rel}: doctype or language missing')
    for line in META:
        if t.count(line) != 1: bad(f'{rel}: this line must be there once, word for word: {line[:60]}')
    tagnames = [x for x, _ in pg.tags]
    for one in ('h1', 'title', 'main', 'header', 'footer'):
        if tagnames.count(one) != 1: bad(f'{rel}: {tagnames.count(one)} <{one}>')
    if tagnames.count('nav') != 2: bad(f'{rel}: {tagnames.count("nav")} <nav>; the header has two lists of links')
    # No form, frame, inline style or button in the files: the script adds the buttons, and nothing a visitor types goes anywhere.
    for banned in ('form', 'iframe', 'style', 'object', 'embed', 'video', 'audio', 'input', 'button', 'base'):
        if banned in tagnames: bad(f'{rel}: <{banned}> present')   # in another project's released pages too, since their version of 15:57 (point 33)
    # The site's one script (frame v0.6, section 7): a file of the site's own, named in the head, with nothing written inside it, and no other script.
    scripts_ = [a for tag, a in pg.tags if tag == 'script']
    css_href_ = next((a.get('href') for tag, a in pg.tags if tag == 'link' and a.get('rel') == 'stylesheet'), None)
    if len(scripts_) != 1 or scripts_[0] != {'src': (css_href_ or '').replace('site.css', 'site.js')} or re.search(r'<script\b[^>]*>\s*(?!</script>)\S', t) or t.find('<script') > t.find('</head>'):
        bad(f'{rel}: the page must carry the site\'s one script, <script src="...assets/site.js"> in the head with nothing inside it, and no other')
    # Tables: only the ledger, with a header row naming its columns, inside a box that scrolls on its own, so that a wide table never widens the page.
    for (tag, a), anc in zip(pg.tags, pg.ancestors):
        if tag == 'table' and a.get('class') in ('pick', 'inset') and rel == 'materials/index.html': continue   # its two tables, which a narrow page stacks or shrinks; they never widen it
        if tag == 'table' and (a.get('class') != 'ledger' or not any('scroll' in k_ for x_, k_ in anc if x_ == 'div')): bad(f'{rel}: a table that is not <table class="ledger"> inside <div class="scroll">')
        if tag == 'th' and a.get('scope') != 'col' and not (a.get('scope') == 'row' and rel == 'materials/index.html'): bad(f'{rel}: a header cell without scope="col"')
    if tagnames.count('thead') != tagnames.count('table'): bad(f'{rel}: a table without a header row')
    # A heading holds words: a reader's tab and a link to a heading take their names from it (run 20, P11: the Reporters tab with no name).
    for m_ in re.finditer(r'<h([1-6])\b[^>]*>(.*?)</h\1>', t, flags=re.S):
        if not re.sub(r'\s+', '', html.unescape(re.sub(r'<svg\b.*?</svg>|<[^>]+>', '', m_.group(2), flags=re.S))): bad(f'{rel}: a heading with no words: an <h{m_.group(1)}> that holds {"an icon" if "<svg" in m_.group(2) else "nothing"} and no text')
    # An icon box holds its drawing and no words (its color is measured as a mark, not as text), and a numeral that is hidden from a screen reader has its twin.
    if len(re.findall(r'<span class="ico">', t)) != len(re.findall(r'<span class="ico"><svg\b[^>]*>(?:(?!</svg>).)*</svg></span>', t, flags=re.S)): bad(f'{rel}: an icon box that holds more than its drawing')
    twins_ = re.findall(r'<span class="fig" data-count="(\d+)"><span class="fig-n" aria-hidden="true">\1</span><span class="vh">\1</span></span>', t)
    if t.count('class="fig-n" aria-hidden="true"') != len(twins_): bad(f'{rel}: a counted figure whose hidden numeral is not followed by the same numeral for a screen reader')
    # Words the check reads but a reader is not shown (run 7, S1): the classes and attributes that hide words, only where the build
    # puts them: "vh" on a file's document name inside its link on a release page, "print-only" on the footer's lines for paper,
    # "skip" on the skip link, aria-hidden on the logo's drawing; never <template>, <noscript> or inert.
    for banned in ('template', 'noscript'):
        if banned in tagnames: bad(f'{rel}: <{banned}> present: words the check reads but a reader is not shown')
    for tag, a in pg.tags:
        cls_ = set((a.get('class') or '').split())
        if 'inert' in a: bad(f'{rel}: the inert attribute on <{tag}>: words a reader cannot reach')
        if 'aria-hidden' in a and not (tag == 'svg' or (tag == 'span' and cls_ == {'fig-n'}) or (tag == 'div' and cls_ == {'covers'} and rel == 'materials/index.html')): bad(f'{rel}: aria-hidden on <{tag}>: words a screen reader is not given')
        if 'skip' in cls_ and not (tag == 'a' and a.get('href') == '#main' and cls_ == {'skip'}): bad(f'{rel}: the class "skip" on <{tag} class="{a.get("class")}">; it belongs to the skip link only')
        if 'print-only' in cls_ and not (tag == 'p' and cls_ == {'print-only'}): bad(f'{rel}: the class "print-only" on <{tag} class="{a.get("class")}">; it belongs to the footer\'s lines for paper only')
        if 'vh' in cls_ and not (tag == 'span' and cls_ == {'vh'}): bad(f'{rel}: the class "vh" on <{tag} class="{a.get("class")}">; it belongs to a span that holds words for a screen reader only')
    footer_ = re.search(r'<footer\b.*?</footer>', t, flags=re.S)
    if t.count('class="print-only"') != (footer_.group(0).count('class="print-only"') if footer_ else -1) or t.count('class="print-only"') > 2: bad(f'{rel}: words for paper only outside the footer, or more than its two lines')
    if t.count('class="skip"') != 1: bad(f'{rel}: the skip link is not there once')
    # Words kept for a screen reader (class "vh") stand inside a link, to finish its name where the state or the kind stands beside it on the page; as a counted figure's twin; and as the word Yes beside a mark in the
    # table of what is in each set. The parsed page is read for this below.
    # Run 8, the build check, Should fix 1: the same rules read from the parsed page, so that no way of writing a tag escapes
    # them. Every attribute is written name="value" (the rules above that read the page as text expect it), a class has no stray
    # spaces, "print-only" stands only inside the footer and at most twice, "skip" once, and "vh" only inside a link.
    for (tag, a), raw_ in zip(pg.tags, pg.raw):
        for m_ in ATTR_FORM.finditer(raw_[len(tag) + 1:]):
            if m_.group(4) is not None and (m_.group(2) or m_.group(3) or not m_.group(4).startswith('"')): bad(f'{rel}: <{tag}> writes {m_.group(1)} another way than name="value": {raw_[:70]}')
        if a.get('class') is not None and a['class'] != ' '.join(a['class'].split()): bad(f'{rel}: <{tag}> has a class with stray spaces: "{a["class"]}"')
    marks_ = {k_: [anc for (tag, a), anc in zip(pg.tags, pg.ancestors) if k_ in (a.get('class') or '').split()] for k_ in ('print-only', 'skip', 'vh')}
    if len(marks_['print-only']) > 2 or any(not any(x == 'footer' for x, _ in anc) for anc in marks_['print-only']): bad(f'{rel}: words for paper only outside the footer, or more than its two lines (read from the parsed page)')
    if len(marks_['skip']) != 1: bad(f'{rel}: {len(marks_["skip"])} skip links, read from the parsed page; there is one')
    if any(not (any(x == 'a' for x, _ in anc) or any('fig' in k_ for x, k_ in anc if x == 'span') or any('inset' in k_ for x, k_ in anc if x == 'table')) for anc in marks_['vh']): bad(f'{rel}: words hidden from the eye outside a link or a counted figure (read from the parsed page)')
    # Run 19, M3: a disclosure in a page's main text is written open, with data-fold, which the script closes for the screen; so a reader without the script, and paper, have every word.
    shut_ = sum(1 for (tag, a), anc in zip(pg.tags, pg.ancestors) if tag == 'details' and any(x == 'main' for x, _ in anc) and not ('open' in a and 'data-fold' in a))
    if shut_: bad(f'{rel}: {shut_} disclosures in the main text are written closed, or without data-fold; the page writes each one open and the script closes it for the screen, so that paper and a reader without scripts have every word (run 19, M3)')
    # Run 8, Should fix 2: on a page of another project's released pages, words marked as another project's are those pages
    # alone, inside their one <div class="theirs released">; no other page has such a block.
    rb_ = frozenset({'theirs', 'released'}); n_rb_ = sum(1 for _, a in pg.tags if frozenset((a.get('class') or '').split()) == rb_)
    if n_rb_ != (1 if rel in RELEASED_PAGES else 0): bad(f'{rel}: {n_rb_} blocks of another project\'s released pages; {1 if rel in RELEASED_PAGES else 0} expected')
    if rel in RELEASED_PAGES:
        for (tag, a), anc in zip(pg.tags, pg.ancestors):
            c_ = frozenset((a.get('class') or '').split())
            if c_ & {'theirs', 'fixed'} and c_ != rb_ and rb_ not in {k_ for _, k_ in anc}: bad(f'{rel}: words marked as another project\'s outside the released pages it shows, on <{tag}> (run 8, Should fix 2)')
    # Run 8, Should fix 3: the three lists of links read from the parsed page, with their labels and in order, no loose words in them, and the page's own link marked as the build marks it.
    def norm_(h_): return h_ if re.match(r'[a-z]+:', h_) else re.sub(r'index\.html$', '', re.sub(r'^(?:\./|/)', '', h_.replace('../', '')))
    navs_ = [(n_['label'], [(norm_(h_), w_.strip()) for h_, w_, _, _ in n_['links']]) for n_ in pg.navs]
    if navs_ != NAVS: bad(f'{rel}: the header\'s lists of links, read from the parsed page, are {navs_}; the frame sets {NAVS} (run 8, Should fix 3)')
    here_ = '' if rel == 'index.html' else (rel[:-len('index.html')] if rel.endswith('/index.html') else rel)
    for n_ in pg.navs:
        if ''.join(n_['loose']).strip(): bad(f'{rel}: words in the menu that are not a link: "{"".join(n_["loose"]).strip()[:40]}"')
        for h_, w_, c_, cur_ in n_['links']:
            tgt_ = norm_(h_); want_ = 'page' if tgt_ == here_ else ('true' if tgt_ and not re.match(r'[a-z]+:', tgt_) and here_.startswith(tgt_) else None)
            if (cur_, c_) != (want_, 'on' if want_ else ''): bad(f'{rel}: the link "{w_.strip()}" is marked class "{c_}" and aria-current {cur_}; the page\'s own link carries class "on" and aria-current "page", the section it sits in "true", and no other link either')
    levels = [int(x[1]) for x in tagnames if re.fullmatch(r'h[1-6]', x)]
    if any(b - a > 1 for a, b in zip(levels, levels[1:])): bad(f'{rel}: a heading level is skipped')
    ids = [a['id'] for _, a in pg.tags if a.get('id')]
    if len(ids) != len(set(ids)): bad(f'{rel}: an id is used twice')
    # Paper (frame v0.6, section 8): a link to another page of the site, in the page's own words, prints with the address a reader of the paper can use; the style sheet prints data-url
    # for it and href for an absolute link. So each such link carries data-url, equal to its address on the site, and no other link carries one. Another project's released text is held
    # as it was released, and prints no addresses.
    for i_, (tag_, a_) in enumerate(pg.tags):
        if tag_ != 'a': continue
        href_ = a_.get('href') or ''; open_ = pg.ancestors[i_]
        relative_ = bool(href_) and not href_.startswith('#') and not re.match(r'[a-z][a-z0-9+.-]*:|//', href_)
        want_ = printed_address_(href_, rel) if (relative_ and any(x_ == 'main' for x_, _ in open_) and not any('released' in c_ or 'fullset' in c_ for _, c_ in open_)) else None
        if a_.get('data-url') != want_: bad(f'{rel}: the link {href_!r} carries data-url {a_.get("data-url")!r}; on paper it must show {want_!r}' if want_ else f'{rel}: the link {href_!r} carries data-url {a_.get("data-url")!r}, which only a link to another page of the site, in the page\'s own words, carries')
    for tag, a in pg.tags:
        if 'style' in a or any(k.startswith('on') for k in a): bad(f'{rel}: inline style or script on <{tag}>')
        if 'srcset' in a or 'ping' in a or ((a.get('http-equiv') or '').lower() == 'refresh' and rel not in LASTING): bad(f'{rel}: srcset, ping or refresh on <{tag}>')
        if 'hidden' in a: bad(f'{rel}: the hidden attribute on <{tag}>: words the check reads but a reader does not see (N7)')
        for k, v in a.items():
            if v and re.search(r'[a-z][a-z0-9+.-]*://|^//', v) and not (tag == 'a' and k in ('href', 'data-url')): bad(f'{rel}: an address in {k} of <{tag}>: {v[:60]}')
        if tag == 'svg' and a.get('aria-hidden') != 'true' and not (a.get('role') == 'img' and (a.get('aria-label') or '').strip()): bad(f'{rel}: a drawing that is neither labelled nor hidden')
        if tag == 'img':
            if a.get('alt') != '' or not (a.get('src') or '').endswith('assets/logo.svg'): bad(f'{rel}: an image other than the logo in the header and the footer, which carries no alt text (the name beside it says all it says)')
            if not (a.get('width') and a.get('height')): bad(f'{rel}: image without a size')
        # 2. Nothing loads from another host; every link resolves, to a page, a hosted file or a place in a page.
        for attr in ('src', 'href'):
            u = a.get(attr)
            if u is None: continue
            loads = tag in ('img', 'link', 'source', 'script')
            if u.startswith('mailto:'):
                if u != 'mailto:' + MAIL or loads: bad(f'{rel}: {u}')
            elif re.match(r'[a-z]+:|//', u):
                host = re.sub(r'^https://([^/]+).*$', r'\1', u)
                if loads: bad(f'{rel}: loads from another host: {u}')
                elif u in ALSO or (u in STUDIES and rel == 'after-20-years/index.html') or (u in LAW_PAGES and rel in LISTS): pass
                elif not u.startswith('https://') or host not in OUTSIDE: bad(f'{rel}: link to a host not on the list: {u}')
                elif host == 'doi.org' and u.removeprefix('https://doi.org/') not in dois: bad(f'{rel}: a DOI that is not in the saved lists: {u}')
            else:
                path, _, frag = u.partition('#')
                # The path as written: nothing resolves a link or a letter case before exact() compares the names (Windows would).
                target = p if not path else pathlib.Path(os.path.normpath((PUB / path.lstrip('/')) if path.startswith('/') else (p.parent / path)))
                if target.is_dir(): target = target / 'index.html'
                if (PUB != target and PUB not in target.parents) or not exact(target): bad(f'{rel}: broken link {u}')
                elif frag and f'id="{frag}"' not in target.read_text(encoding='utf-8'): bad(f'{rel}: no place "{frag}" in {target.relative_to(PUB).as_posix()}')
    for href, cls, words in pg.links:
        if not words.strip(): bad(f'{rel}: a link with no words: {href}')
        if href.startswith('https://doi.org/') and 'doi' in cls.split() and words.strip() != 'doi:' + href.removeprefix('https://doi.org/'): bad(f'{rel}: the DOI shown is not the DOI linked: {words.strip()}')
        if cls == 'brand' and re.sub(r'\s+', ' ', words).strip() != 'In-Kind Standard home page': bad(f'{rel}: the home link\'s name reads "{re.sub(chr(10), " ", words).strip()}"; it must read "In-Kind Standard home page"')
    if sum(1 for _, c_, _ in pg.links if c_ == 'brand') != 1: bad(f'{rel}: the home link is not there once')
    # 3. Every page carries the status line, the known gaps, its date and the skip link. The name appears once, on the home page.
    text = re.sub(r'\s+', ' ', ''.join(pg.all_text)); texts[rel] = text
    # What a reader also meets outside the text: an aria-label read aloud, a tooltip, an image's words and the description that
    # search results show. The rules on AI tools, two-step sign-in, the word list, telephone numbers and asks read it too (run 7, S5).
    said_ = ' '.join(v for _, a in pg.tags for k, v in a.items() if v and (k in ('aria-label', 'aria-description', 'title', 'alt') or (k == 'content' and a.get('name') == 'description')))
    heard_ = text + ' ' + said_
    # The policies' own pages are the rules themselves: the word list they set, what they say of gifts, of AI tools and of accounts. Their released words are held by their checksums;
    # the rules below are tried on this site's words beside them.
    if rel.startswith('policies/'): heard_ = re.sub(r'\s+', ' ', ''.join(pg_own.all_text)) + ' ' + said_
    for need in (STATUS, GAPS, 'Skip to the main text', MAIL, 'Who prepares this work', LICENSE):
        if need not in text: bad(f'{rel}: missing "{need[:40]}"')
    if t.count(LICENSE_HTML) != 1: bad(f'{rel}: the license line is not there once exactly as written, link and all')
    if re.search(AI_NAMED, heard_, flags=re.I) and not re.search(AI_LINE_RE, text): bad(f'{rel}: mentions AI tools without the words section 3.19 asks for: "{REVIEW}" or, of this site\'s pages, "the founder {AI_LINE}"')
    if not re.search(r'Page updated \d{1,2} [A-Z][a-z]+ 20\d\d\.', text): bad(f'{rel}: no page date')
    if not re.search(r'<title>[^<]*\S[^<]*</title>', t): bad(f'{rel}: empty title')
    # The name and the surname, in the HTML as written and in the text as shown (entities resolved, tags and line breaks set aside).
    own_text_ = re.sub(r'\s+', ' ', ''.join(pg_own.all_text))
    names[rel] = (own_html.count(NAME), own_text_.count(NAME), len(re.findall(rf'\b{SURNAME}\b', own_html)), len(re.findall(rf'\b{SURNAME}\b', own_text_)))
    if own_text_.count(BYLINE) != (1 if rel == 'about/index.html' else 0): bad(f'{rel}: the byline belongs once on the site, in the About page\'s section "Who prepares this work", and nowhere else')
    # An address in the HTML, its entities resolved (run 13, P8), or in what the page shows, where a tag such as <wbr> can split one (run 14, P3).
    for e in sorted(other_addresses(html.unescape(t) + '\n' + heard_)): bad(f'{rel}: another email address {e}')
    if re.search(r'\(\d{3}\)\s?\d{3}[-.\s]\d{4}|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b', heard_): bad(f'{rel}: something that looks like a telephone number')
    for pat in AVOID:
        if re.search(pat, heard_, flags=re.I): bad(f'{rel}: word list: {pat}')   # read without case (run 11, Should fix 3)
    if not PRIVACY_SAYS_TWO_STEP and re.search(r'two[- ]step|two[- ]factor|2[- ]step|\b2FA\b|multi[- ]factor|second factor', heard_, flags=re.I): bad(f'{rel}: speaks of two-step sign-in; only the privacy statement\'s own sentence may, once PRIVACY_SAYS_TWO_STEP is True')
    # 4. Word budgets: the site's own words in the main text, without the date line. Pieces of text are joined with a space,
    # so that the last word of one element and the first of the next count as two.
    asked_ = own_text_ + ' ' + said_ + ' ' + ('' if rel.startswith('policies/') else ' '.join(pg.their_text))
    if rel == 'what-your-town-gets/index.html': asked_ = asked_.replace('support the project in writing as that agreement asks', '')   # the company's project, which a community group may support in its own agreement: the approved words, and no gift to this project
    if rel in LISTS:   # a condition in the shared files' words, on gear a developer gives a public school: no gift to this project
        for x_ in SHARED_GIVEN: asked_ = asked_.replace(x_, '')
    for pat in ASK:
        if re.search(pat, asked_, flags=re.I): bad(f'{rel}: asks for gifts ({pat}): no page asks until the organization or its fiscal sponsor is registered (Gift Acceptance Policy, section 4.3)')
    if len(re.findall(r'Page updated', text)) != 1: bad(f'{rel}: "Page updated" is on the page {len(re.findall(r"Page updated", text))} times; only the date line says it (run 7, S2)')
    own = re.sub(DATE_LINE, '', re.sub(r'\s+', ' ', ' '.join(pg.own_text)), count=1)
    if rel in RELEASED_PAGES and rel != 'policies/index.html':   # the policies page has its own list, within its own budget
        own_line_ = re.sub(r'\s+', ' ', own).strip()
        if rel == 'when-we-publish/index.html': own_line_ = POLICIES_GAP if own_line_ == 'Governance' else own_line_   # its one line is the link back
        if own_line_ != POLICIES_GAP + (' All the policies' if rel.startswith('policies/') else ''): bad(f'{rel}: the site\'s own words here are "{own_line_[:90]}"; decision sheet 6 approved only the line "{POLICIES_GAP}"')
    n = len(re.findall(r"[A-Za-z0-9][\w'’.-]*", own)); counts[rel] = n
    every[rel] = len(re.findall(r"[A-Za-z0-9][\w'’.-]*", re.sub(r'\s+', ' ', ' '.join(pg.main_text))))
    if rel in AHEAD_WORDS: n -= AHEAD_WORDS[rel]; every[rel] -= AHEAD_WORDS[rel]; counts[rel] = n   # the band on what comes next is the same on every page and held once, above
    if rel in BUDGET and n > BUDGET[rel] * ROOM: bad(f'{rel}: {n} words of its own, budget {BUDGET[rel]}')
    if rel in CEILING and every[rel] > CEILING[rel]: bad(f'{rel}: {every[rel]} words in all, ceiling {CEILING[rel]}')
    if released_words is not None:
        beside_ = len(re.findall(r"[A-Za-z0-9][\w'’.-]*", re.sub(DATE_LINE, '', re.sub(r'\s+', ' ', ' '.join(pg.main_text)), count=1)))
        room_ = int(BUDGET.get(rel, 0) * ROOM)
        if beside_ > released_words + room_: bad(f'{rel}: {beside_} words beside its date line, more than the {released_words} of the released pages it shows and the {room_} its own budget allows')
    theirs[rel] = re.sub(r'\s+', ' ', ''.join(pg.their_text)).strip()   # joined as written: a link inside a quoted sentence does not split it
    texts_own[rel] = own_text_
    units_[rel] = pg.units
    # 5. The header and footer are the same on every page, the home page's and the not-found page's included (decision sheet 2,
    # E2 B). The not-found page's addresses start at the domain's root, and every other page's line "Printed from" names it.
    for part in ('header', 'footer'):
        m = re.search(rf'<{part}.*?</{part}>', t, flags=re.S)
        if not m: bad(f'{rel}: no <{part}>'); continue
        block = re.sub(r' aria-current="\w+"', '', re.sub(r'<p class="updated">[^<]*</p>\n', '', m.group(0).replace('../', '')).replace('src="/', 'src="')).replace(' class="on"', '').replace('href="./', 'href="').replace('href="/', 'href="')
        shared.setdefault(part, {})[rel] = re.sub(r'<p class="print-only">Printed from \S+</p>\n', '', block)
for part, blocks in shared.items():
    if len(set(blocks.values())) != 1: bad(f'the {part} differs between pages')
# Every footer carries the short line, and its link "Who prepares this work" lands on the home page's section (E2 B).
for rel, block in shared.get('footer', {}).items():
    if f'<p class="status">{unbroken(STATUS)}</p>' not in block: bad(f'{rel}: the footer does not carry the short line "{STATUS}"')
    foot_ = [(re.sub(r'<[^>]+>', '', h_), [(re.sub(r'index\.html$', '', a_), html.unescape(re.sub(r'<[^>]+>', '', w_))) for a_, w_ in re.findall(r'<li><a href="([^"]*)">(.*?)</a></li>', ul_)])
             for h_, ul_ in re.findall(r'<p class="fh">(.*?)</p><ul>(.*?)</ul>', block, flags=re.S)]
    if foot_ != FOOT: bad(f'{rel}: the footer\'s lists of links are {foot_}; the frame sets {FOOT}')
    if '<a href="about/#who">Who prepares this work</a>' not in block: bad(f'{rel}: the footer\'s link "Who prepares this work" does not lead to the home page\'s section #who')
# The byline is the first line of the home page's section "Who prepares this work", where every page's link lands (E2 B).
if not re.search(r'<h2 id="who">Who prepares this work</h2>\s*<div>\s*<p class="byline">' + re.escape(unbroken(BYLINE)) + r'</p>', (PUB / 'about' / 'index.html').read_text(encoding='utf-8') if (PUB / 'about' / 'index.html').is_file() else ''):
    bad('about/index.html: the byline is not the first line of the section "Who prepares this work"')
for i_, what_ in enumerate(('the name in the HTML', 'the name as shown', 'the surname in the HTML', 'the surname as shown')):
    if sum(v[i_] for v in names.values()):   # the founder's word of 18 November 2026, 16:26: his name is not in the byline; it is in the nonprofit project's pages the site hosts
        bad(f'{what_} is in the site\'s own words: {({k: v[i_] for k, v in names.items() if v[i_]})}')
if PRIVACY_SAYS_TWO_STEP and TWO_STEP not in texts.get('privacy/index.html', ''): bad('privacy: PRIVACY_SAYS_TWO_STEP is True, so the page must carry the TWO_STEP sentence word for word')
# Each edition is named by its public title on its own page (section 6), and Home and Model documents link to each edition's page.
for rel in ('about/index.html', 'materials/index.html'):
    h_ = (PUB / rel).read_text(encoding='utf-8') if (PUB / rel).is_file() else ''
    if rel == 'about/index.html' and max(len(PLACES), len(KINDS)) > 6:   # past six of either, Home links each place's page, which lists its sets
        for s_, p_ in PLACES:
            if f'could-receive/{p_}/' not in h_: bad(f'{rel}: no link to {s_}')
        continue
    for k_ in EDITION:
        if f'materials/{k_}/' not in h_.replace('href="2026.5/', 'href="materials/2026.5/'): bad(f'{rel}: no link to the edition {k_}')
# The home page's quotes from the funding statement are in the statement the site hosts, word for word (run 7, S4).
hosted_ = ' '.join(theirs.get(r_, '') for r_ in RELEASED_PAGES)
for need in (PAYS, AI_FULL):
    if need not in hosted_: bad(f'index.html quotes "{need[:50]}...", which the released pages the site hosts no longer say word for word')
# Every folder of another project's released pages in src/released/ is one a page shows: an old version would be published
# unchecked. An older version leaves src/released/ (the runbook, section 5; run 7, the build check, N8).
shown_ = {n_.rsplit('/', 1)[0] for names_ in RELEASED_PAGES.values() for n_ in names_}
for d_ in sorted({f_.parent for f_ in (ROOT / 'src' / 'released').rglob('*') if f_.is_file() and f_.name != 'desktop.ini'}) if (ROOT / 'src' / 'released').is_dir() else []:   # at any depth (run 8, Note 6)
    if d_.relative_to(ROOT / 'src' / 'released').as_posix() not in shown_: bad(f'src/released/{d_.relative_to(ROOT / "src" / "released").as_posix()}: no page shows it, so it would be published unchecked; move the older folder out of src/released/ (the runbook, section 5)')
# The home page states what the project is and its known gaps in the nonprofit project's released words.
home_text = texts.get('about/index.html', '')   # the words that say who prepares the work, moved to the About page on 18 December 2026
# The released words count what is published and what is planned, so they need that project's new version before a further place or kind is published.
PLAN_ = json.loads((ROOT / 'src' / 'next.json').read_text(encoding='utf-8')); N_WORD = {3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}
if f'{PLAN_["all_kinds"]} kinds of project' not in WORKS_PLAN or f'{N_WORD.get(len(PLACES), len(PLACES))} states and {N_WORD.get(len(KINDS), len(KINDS))} kinds are published' not in WORKS_PLAN: bad('the nonprofit project\'s released words on what is published and planned no longer match the places and kinds the site shows')
for need in [WORKS_IS, WORKS_PLAN, WORKS_WHO + ' ' + NOT_A, AI_SITE_FULL, PAYS] + HOME_GAPS:
    if need not in home_text: bad(f'index.html: not word for word as released: "{need[:50]}"')
for rel_ in ('index.html', 'about/index.html', 'governance/index.html', 'sponsors/index.html', 'how-it-works/index.html'):   # the four pages of the site's own that say who reviews the work; the funding page carries the statement's
    if REVIEW not in texts.get(rel_, ''): bad(f'{rel_}: the sentence on who decides the work is not there word for word')
if NOTICES['review']['sentence'] != REVIEW: bad('src/notices.json: its words are not the ones the founder approved, as this check holds them')
for rel_, t_ in texts_own.items():
    if EVERY_ITEM.search(t_) and rel_ not in READER_OF and rel_ != 'updates/index.html': bad(f'{rel_}: still says that every item is reviewed')
for rel_ in ('how-it-works/index.html', 'press/index.html'):   # How we work is a shared page too; its list of the main known gaps says what the records cover
    if not all(x_ in texts.get(rel_, '') for x_ in (WORKS_IS, WORKS_PLAN.removesuffix(RECORDS_SO_FAR) if rel_ == 'how-it-works/index.html' else WORKS_PLAN)): bad(f'{rel_}: the sentences that say what the project is are not there word for word')
if AI_SITE not in texts.get('accessibility/index.html', ''): bad('accessibility: the sentence on AI tools is not there word for word')
contact_text = texts.get('contact/index.html', '')
if f'"{COMPLAINTS_GAP}"' not in contact_text: bad('contact: the released known gap on complaints about the project\'s own work is not there word for word, in quotation marks')
# The home page's section "Who prepares this work" links to the funding page (decision sheet 4, H1 A), and every page's menu is the
# frame's, in its order, with only the pages that are live.
home_html_ = (PUB / 'about' / 'index.html').read_text(encoding='utf-8') if (PUB / 'about' / 'index.html').is_file() else ''
who_m_ = re.search(r'<h2 id="who">Who prepares this work</h2>(.*?)</section>', home_html_, flags=re.S); who_html_ = who_m_.group(1) if who_m_ else ''   # the section only
if not re.search(r'<a href="\.\./funding/(?:index\.html)?"(?: data-url="[^"]*")?>', who_html_): bad('index.html: the section "Who prepares this work" does not link to the funding page')
# The Screen is named by its title, word for word, in a link to its address (frame v0.6, section 5, row 5: the ledger's row). Its opening line, which the data center project gave
# for the link (note of 11 November 2026, point 3), is not on the home page in v0.6; the frame places the Screen's own words in section 2 (see the open choices on decision sheet 16).
screen = json_of((ROOT / 'src' / 'screen.json'))
home_page = (PUB / 'about' / 'index.html').read_text(encoding='utf-8') if (PUB / 'about' / 'index.html').is_file() else ''
plans_page = (PUB / 'plans' / 'index.html').read_text(encoding='utf-8') if (PUB / 'plans' / 'index.html').is_file() else ''   # where the work stands, since December 2026
if f'<a href="{screen["address"]}">{html.escape(screen["title"])}</a>' not in plans_page: bad('plans/index.html: the Screen is not named by its title, word for word, in a link to its address')
# Words marked as another project's are not counted against a budget, so each run of them must really be another project's: found, word for word, in what that project released, in
# what the site hosts of it, or in the saved data the build reads (frame v0.6, section 6; decision sheet 16). A sentence marked as theirs that is in none of these would let the page's
# own words go uncounted. A run ends at a block, a table cell, a list item or a line break; a capital that begins a sentence may be a small letter where it is quoted mid-sentence.
HIKSW_SHA = 'fbae879d1d398d67491bde797fa8fd4f41b12be9921962134f8ad26b555d6090'   # the nonprofit project's How In-Kind Standard Works, as saved in src/sources/nonprofit/
def squash_(s_): return re.sub(r'\s+', ' ', html.unescape(s_).replace('\u00a0', ' ').replace('\u202f', ' ').replace('\u200b', '')).strip()
def md_plain_(md_):
    md_ = re.sub(r'!\[([^\]]*)\]\([^)]*\)', r'\1', md_); md_ = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', md_)
    md_ = re.sub(r'`([^`]*)`', r'\1', md_); md_ = re.sub(r'(\*\*|__)(.+?)\1', r'\2', md_, flags=re.S)
    md_ = re.sub(r'(?<![\w*])([*_])(?=\S)(.+?)(?<=\S)\1(?![\w*])', r'\2', md_, flags=re.S)
    md_ = re.sub(r'(?m)^\s{0,3}#{1,6}\s+', '', md_); md_ = re.sub(r'(?m)^\s*(?:[-*+]|\d+[.)])\s+', '', md_); md_ = re.sub(r'(?m)^\s*>\s?', '', md_)
    return squash_(md_.replace('|', ' '))
def strings_of_(o_):
    if isinstance(o_, str): yield o_
    elif isinstance(o_, dict):
        for v_ in o_.values(): yield from strings_of_(v_)
    elif isinstance(o_, list):
        for v_ in o_: yield from strings_of_(v_)
    elif isinstance(o_, int) and not isinstance(o_, bool): yield str(o_)
hik_ = ROOT / 'src' / 'sources' / 'nonprofit' / 'How_In_Kind_Standard_Works.md'
if not hik_.is_file() or hashlib.sha256(hik_.read_bytes()).hexdigest() != HIKSW_SHA:
    bad('src/sources/nonprofit/How_In_Kind_Standard_Works.md: missing, or not the nonprofit project\'s released text; a new version also needs its checksum in HIKSW_SHA, with the founder\'s approval')
corpus_ = [md_plain_(hik_.read_text(encoding='utf-8'))] if hik_.is_file() else []
for names_ in RELEASED_PAGES.values():
    for n_ in names_: corpus_.append(block_text((ROOT / 'src' / 'released' / n_).read_text(encoding='utf-8')))
sv_ = json_of(ROOT / 'src' / 'screen_saved.json')
corpus_ += [squash_(x_) for x_ in strings_of_(sv_)] + [squash_(sv_['labels'][k_].format(**sv_['counts'])) for k_ in sv_['labels']] + [squash_(x_) for x_ in strings_of_(screen)]     + [squash_(f'{i_["evLabel"]} {i_["evStatus"]}') for i_ in sv_['items'] + [c_ for g_ in sv_.get('page', {}).get('groups', []) for c_ in g_['items']] if i_['evStatus']]
for f_ in sorted((ROOT / 'src' / 'releases').rglob('*.json')):
    if not f_.name.endswith('.zenodo.json'): corpus_ += [squash_(x_) for x_ in strings_of_(json_of(f_))]
for f_ in sorted((ROOT / 'src' / 'places').glob('*/items.json')): corpus_ += [squash_(x_) for x_ in strings_of_(json_of(f_))]   # a place's items, from its register
for f_ in sorted((PUB / 'files').rglob('*')):
    if f_.is_file() and f_.suffix in ('.md', '.txt'): corpus_.append(md_plain_(f_.read_text(encoding='utf-8')))
corpus_ += [squash_(x_) for x_ in [WORKS_IS, WORKS_PLAN, NOT_A, PAYS, AI_FULL, AI_SITE_FULL, REVIEW, REVIEW_RELEASED, COMPLAINTS_GAP, GAPS, 'Known gaps: ' + GAPS, FURTHER] + HOME_GAPS]
for n_ in ('funding-statement', 'how-in-kind-standard-works'):   # the day each released text last changed, as the table on What comes next gives it, from the text's own line
    fv_ = re.search(r'Last changed (\d{1,2} [A-Z][a-z]+ 20\d\d)', block_text(next((ROOT / 'src' / 'released' / 'nonprofit').glob(f'*/{n_}.html')).read_text(encoding='utf-8')))
    if fv_: corpus_.append(f'Last changed {fv_.group(1)}')
corpus_text_ = ' | '.join(corpus_)
# Run 19, M2 and N1 (decision sheet 15, X2 A and X3 A: each card is closed to its name, verdict, home and condition; "a label and its note sit on separate lines, exactly as the record has them";
# "no character added to the record's words"): each card holds the saved record's words, all of them and only them, in this order: its section, its name, its verdict, its homes, its condition and its
# home note (a line each, whichever the record has), the title of its disclosure, what it would do, the label with its status, and the record's note on a line of its own.
def pieces_(h_): return [squash_(x_) for x_ in re.split(r'<[^>]+>', h_) if squash_(x_)]
if '<article class="item"' in home_page: bad('index.html: a card from one state\'s record is back; the cards stand on that state\'s own page (the founder, 17 December 2026)')
# Run 21, Should fix 1 and 2, and run 22, Should fix 1 and Note 1: rows of the ledger had cut the nonprofit project's sentence short ("drafts the founder has approved", without "; no organization has adopted
# them, and no lawyer has reviewed them"; "A live online course", without "paid", beside "Not yet scheduled", which is not that project's wording; the course without who may attend and the free recording;
# the committee without "and to review the founder's earlier decisions on them"; the open designs without "and would be dropped if an independent evaluation found that it does not lower costs"). A run of
# another project's words is held  to be found word for word in its source, and a cut sentence is still found there, so these cells are held to the whole sentence the source gives (the open designs' cell in the site's own words since v0.21, whose sentence now also speaks of a cost measure).
for want_ in ('<span class="note theirs">Its policies are drafts that only the founder has approved, and no lawyer has reviewed them</span>',
              '<span class="what theirs">An unpaid advisory committee</span><span class="note theirs">to decide complaints about the founder and questions about the founder\'s own ties, and to review the founder\'s earlier decisions on them</span>',
              '<span class="what theirs">Open designs and kits</span></td><td>At first, each would need, among other conditions, a gift for that purpose and a fiscal sponsor that agrees to run it before it could start, and would be dropped if an independent evaluation found that it does not lower costs</td>',
              '<span class="what">One free hour online each year for planners</span></td><td class="theirs">Once there is money for the staff time and a fiscal sponsor agrees</td>'):
    if want_ not in plans_page: bad(f'plans/index.html: the ledger does not carry the nonprofit project\'s sentence whole: {want_[want_.index(">") + 1:][:90]}... (run 21, Should fix 1 and 2; run 22, Should fix 1)')
if '<p class="law">' in home_page: bad('index.html: the line on what State law does not allow is back; the site shows what is allowed (the founder\'s request of 18 November 2026, 16:03)')
# The two story pages carry the approved words, all of them and only them, in their order. Set aside: the line on who prepared the page (the footer has it), the page's trail and list of contents, the word
# "Who" over the first column, the numbers beside a list, and the words "makes this easier", which name the arrow in the drawing's own label.
def story_words_(t_): return re.findall(r'[a-z0-9]+|[$%£€]', html.unescape(t_).lower())
for x_, sha_ in STORIES.items():
    f_ = ROOT / 'src' / 'stories' / f'{x_}.md'
    if hashlib.sha256(f_.read_bytes()).hexdigest() != sha_: bad(f'src/stories/{x_}.md: not the words the founder approved; a new version also needs its checksum in STORIES')
    m_ = re.sub(r'^\*Prepared by In-Kind Standard .*$|^\|[-|]+\|$|^\| This \| makes this easier \|$', '', f_.read_text(encoding='utf-8'), flags=re.M); m_ = re.sub(r'^\d+\. ', '', m_, flags=re.M)
    h_ = (PUB / x_ / 'index.html').read_text(encoding='utf-8'); h_ = AHEAD_RE.sub('', h_[h_.index('<main'):h_.index('</main')])   # the site's own band on what comes next stands after the approved words
    h_ = re.sub(r'<p class="crumbs">.*?</p>|<div class="side">.*?</div>|<th scope="col">Who</th>|<b>\d</b>|<svg\b.*?</svg>', ' ', h_, flags=re.S)
    want_, got_ = story_words_(m_), story_words_(re.sub(r'<[^>]+>', ' ', re.sub(r'</?(?:strong|em|a|wbr)\b[^>]*>', '', h_)))
    if want_ != got_:
        i_ = next((n_ for n_, (a_, b_) in enumerate(zip(want_, got_)) if a_ != b_), min(len(want_), len(got_)))
        bad(f'{x_}/index.html: not the approved words, in their order: "{" ".join(want_[i_:i_ + 8])}" against "{" ".join(got_[i_:i_ + 8])}"')
    # Each number in brackets leads to its own source, each address shown is the address it opens, and each arrow is named as the approved table names it.
    for n_, l_, w_ in re.findall(r'<a class="cite" href="#source-(\d+)" aria-label="([^"]*)">(.*?)</a>', h_):
        if w_ != f'[{n_}]' or l_ != f'Source [{n_}]': bad(f'{x_}/index.html: the note {w_} leads to source {n_}')
    if len(re.findall(r'class="cite"', h_)) != len(re.findall(r'\[\d+\]', f_.read_text(encoding='utf-8'))): bad(f'{x_}/index.html: a note in brackets is not a link to its source')
    for u_, w_ in re.findall(r'<a href="(https://[^"]+)"[^>]*>(.*?)</a>', h_):
        if html.unescape(u_) != html.unescape(w_.replace('<wbr>', '')): bad(f'{x_}/index.html: the address shown is not the address linked: {u_}')
    if x_ == 'what-your-town-gets' and set(re.findall(r'<svg class="to"[^>]*aria-label="([^"]*)"', (PUB / x_ / 'index.html').read_text(encoding='utf-8'))) != {'makes this easier:'}: bad(f'{x_}/index.html: an arrow is not named "makes this easier"')
# No kind of project is shown in another way than the others (the founder, 18 December 2026): on each state's page every kind has the same parts, in alphabetical order, and its items come from src/shared/.
for s_, p_ in PLACES:
    want_k = [n_ for n_, set_, _ in KINDS if any(k_ == f'2026.5/{p_}-{set_}' for k_, _, _ in EDITIONS)]
    h_ = (PUB / 'could-receive' / p_ / 'index.html').read_text(encoding='utf-8')
    sets_k = re.findall(r'<div class="kind-set">(.*?)\n</div>', h_, flags=re.S)
    heads_ = [squash_(re.sub(r'<[^>]+>', '', re.search(r'<h3 class="kind-h">(.*?)</h3>', s_, flags=re.S).group(1))) for s_ in sets_k]
    if heads_ != want_k: bad(f'could-receive/{p_}/index.html: the kinds of project shown are {heads_}')
    shape_ = [re.findall(r'<(h3|ul|details|table|svg|div|section)\b', s_) for s_ in sets_k]
    if any(x_ != shape_[0] for x_ in shape_): bad(f'could-receive/{p_}/index.html: the kinds of project do not have the same parts: {shape_}')
# The lists say what the shared files say, and nothing else. This reads the files and the pages apart from the build: every item that is read for a place and kind is on its full list, with
# each way to ask, each answer, each condition, each law and each pointer to model text; every item with model text is on the short list, with the same standing; and no other item is on either.
SH_ = ROOT / 'src' / 'shared'
sums_ = dict(reversed(l_.split()) for l_ in (SH_ / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines() if l_.strip())
for f_ in sorted(SH_.glob('*.json')):
    if sums_.get(f_.name) != hashlib.sha256(f_.read_bytes()).hexdigest(): bad(f'src/shared/{f_.name}: not the file its checksum list names')
if json_of(SH_ / 'copy.json') != {'preview': False}: bad('src/shared/copy.json: not a public copy')
sh_place = {x_['key']: x_ for x_ in json_of(SH_ / 'places.json')}; sh_item = {x_['slug']: x_ for x_ in json_of(SH_ / 'items.json')}
sh_doc = {x_['key']: x_ for x_ in json_of(SH_ / 'documents.json')}; sh_by = {}
for a_ in json_of(SH_ / 'answers.json'): sh_by.setdefault((sh_place[a_['place']]['slug'], a_['kind']), {}).setdefault(a_['item'], []).append(a_)
plain_ = lambda h__: squash_(re.sub(r'<[^>]+>', ' ', h__))
WAY_ = {'standard': 'Standards', 'mitigation': 'Fee or agreement', 'lease': 'Public land lease', 'private': 'Private agreement', 'incentive': 'Condition of an incentive'}
def way_(a__, p__): return {'mitigation': 'County purchase' if a__.get('purchase') else WAY_['mitigation'], 'own': "The county's own purchase or lease"}.get(a__['route'], WAY_.get(a__['route'])).replace('County', next(x_ for x_ in sh_place.values() if x_['slug'] == p__)['words']['local_government'].capitalize()).replace('county', next(x_ for x_ in sh_place.values() if x_['slug'] == p__)['words']['local_government'])
def stands_(aa__):
    s__ = ''.join(sorted({a__['status'] for a__ in aa__} - {'N'}))
    return {'': '', 'A': 'Allowed', 'C': 'Allowed, one time only', 'O': 'Not settled', 'B': 'Barred by law'}.get(s__, 'Depends on the form')
lines_ = 0
for rel_, (p_, k_) in LISTS.items():
    if not (PUB / rel_).is_file(): bad(f'{rel_}: there is no full list for this place and kind of project'); continue
    h_ = (PUB / rel_).read_text(encoding='utf-8'); want_ = sh_by.get((p_, k_), {})
    got_ = dict(re.findall(r'<li><details id="([a-z0-9-]+)"[^>]*>(.*?)</details></li>', h_, flags=re.S))
    if set(got_) != set(want_): bad(f'{rel_}: its items are not the ones read: {sorted(set(got_) ^ set(want_))[:5]}')
    for i_ in set(got_) & set(want_):
        aa_ = want_[i_]; b_ = got_[i_]; t_ = plain_(b_); hrefs_ = {html.unescape(u_) for u_ in re.findall(r'href="([^"]+)"', b_)}
        for x_ in [sh_item[i_]['short'], sh_item[i_]['public_line']]:
            if squash_(x_) not in t_: bad(f'{rel_}#{i_}: not there word for word: {x_[:60]}')
        rows_ = {plain_(d_): plain_(x_) for d_, x_ in re.findall(r'<div><dt>(.*?)</dt><dd>(.*?)</dd></div>', b_, flags=re.S)}
        by_ = {}
        for a_ in aa_: by_.setdefault(way_(a_, p_), []).append(a_)
        if set(rows_) != set(by_): bad(f'{rel_}#{i_}: its ways to ask are {sorted(rows_)}, not {sorted(by_)}')
        sums_line = {plain_(x_): plain_(y_) for x_, y_ in re.findall(r'<span class="ln"><b[^>]*>(.*?)</b> <span>(.*?)</span></span>', b_, flags=re.S)}
        for w_, these_ in by_.items():
            lines_ += 1; r_ = rows_.get(w_, '')
            said_w = {x_ for x_ in ('Allowed, one time only', 'Allowed', 'Not settled here', 'Barred by law', 'Not this kind of instrument here') if re.search(rf'{x_}(?!, one)', r_)}
            if said_w != {a_['words'][0].upper() + a_['words'][1:] for a_ in these_}: bad(f'{rel_}#{i_}, {w_}: it says {sorted(said_w)}')
            if len({a_['words'] for a_ in these_}) > 1 and not all(squash_(a_['option']) in r_ for a_ in these_): bad(f'{rel_}#{i_}, {w_}: the answers differ and a form is not named')
            for x_ in [a_['condition'] for a_ in these_ if a_.get('condition')] + [a_['model']['limits'] for a_ in these_ if a_['model'].get('limits')]:
                if squash_(x_) not in r_: bad(f'{rel_}#{i_}, {w_}: not there word for word: {x_[:60]}')
            opened_ = set(re.findall(r'/(?:instruments|guide)/([a-z0-9._-]+)/"', next(x_ for d_, x_ in re.findall(r'<div><dt>(.*?)</dt><dd>(.*?)</dd></div>', b_, flags=re.S) if plain_(d_) == w_)))
            want_docs = {reader_slug_(sh_doc[d_]['file']) for a_ in these_ if a_['model']['state'] == 'in' for d_ in a_['model']['documents']}
            if opened_ != want_docs: bad(f'{rel_}#{i_}, {w_}: its links open {sorted(opened_ ^ want_docs)[:3]}, or fail to')
            s_ = stands_(these_)
            if s_ and (w_[0].lower() + w_[1:]) not in sums_line.get(s_, ''): bad(f'{rel_}#{i_}, {w_}: its line does not say {s_}')
            for a_ in these_:
                if a_['model']['state'] == 'in' and squash_(a_['model']['where']).replace('; ', ' ; ') not in r_.replace(' ;', ';').replace('; ', ' ; '): bad(f'{rel_}#{i_}, {w_}: the pointer to model text is not there: {a_["model"]["where"][:60]}')
        law_ = {}
        for a_ in aa_:
            for x_ in a_['law']: law_[squash_(x_['cite']), x_['link']] = law_.get((squash_(x_['cite']), x_['link']), False) or a_['status'] in 'AC'
        for head_, first_ in (('Law behind what is allowed', True), ('Also cited', False)):   # each law under its own heading, and no other
            p__ = re.search(rf'<p class="src"><b>{head_}:</b> (.*?)</p>', b_, flags=re.S)
            said_l = {(squash_(plain_(w__)), html.unescape(u_)) for u_, w__ in re.findall(r'<a href="([^"]+)">(.*?)</a>', p__.group(1), flags=re.S)} if p__ else set()
            want_l = {}
            for (c_, u_), f__ in sorted(law_.items()):
                if f__ is first_: want_l.setdefault(u_, []).append(c_)
            if said_l != {(', '.join(cs_), u_) for u_, cs_ in want_l.items()}: bad(f'{rel_}#{i_}: the laws under "{head_}" are not the shared files\'')
        asked_q = {}
        for a_ in aa_:
            for q_ in a_.get('questions', []): asked_q.setdefault(reader_slug_(sh_doc[q_['document']]['file']), set()).add(q_['number'])
        q__ = re.search(r'<p class="src"><b>Open Legal Questions:</b> (.*?)</p>', b_, flags=re.S)
        if {u_: set(n_.replace(';', '').replace(' ', '').split(',')) for u_, n_ in re.findall(r'<a href="[^"]*/guide/([a-z0-9._-]+)/">.*?</a>([^<]*)', q__.group(1) if q__ else '', flags=re.S)} != asked_q: bad(f'{rel_}#{i_}: its published questions are not the shared files\'')
    m_ = re.search(rf'<div class="kind-set">\s*<h3 class="kind-h">(?:<svg.*?</svg>){re.escape(own_json_(ROOT / "src" / "kinds" / f"{k_}.json")["name"])}</h3>(.*?)\n</div>', (PUB / 'could-receive' / p_ / 'index.html').read_text(encoding='utf-8'), flags=re.S)
    on_ = {i_: (plain_(n_), plain_(l_), {plain_(x_) for x_ in re.findall(r'<span class="p\d">(.*?)</span>', w_, flags=re.S)}) for i_, n_, l_, w_ in re.findall(r'<li><h4><a href="[^"#]*#([a-z0-9-]+)"[^>]*>(.*?)</a></h4><p>(.*?)</p><p class="where-to">(.*?)</p></li>', m_.group(1) if m_ else '', flags=re.S)}
    short_ = {}
    for i_, aa_ in want_.items():
        by_ = {}
        for a_ in aa_: by_.setdefault(a_['route'], []).append(a_)
        tags_ = {way_(x_[0], p_) + {'Allowed': '', 'Allowed, one time only': ' (one time only)', 'Not settled': ' (law not settled)', 'Depends on the form': ' (depends on the form)'}[stands_(x_)]
                 for r_, x_ in by_.items() if r_ in ('standard', 'mitigation', 'lease', 'private') and any(a_['model']['state'] == 'in' and a_['status'] in 'ACO' for a_ in x_)}
        if tags_: short_[i_] = (squash_(sh_item[i_]['short']), squash_(sh_item[i_]['public_line']), tags_)
    if on_ != short_: bad(f'could-receive/{p_}/index.html, {k_}: the short list is not what the shared files give: {[i_ for i_ in set(on_) | set(short_) if on_.get(i_) != short_.get(i_)][:5]}')
if not lines_: bad('no full list was compared with the shared files')
# No place is shown in another way than the others: a page that one place has, every place has, with the same parts in the same order and the same headings. What one set alone holds (its annotated copies) is listed after everything else, in a fold.
def place_parts_(rel_):
    h_ = (PUB / rel_).read_text(encoding='utf-8'); h_ = h_[h_.index('<main'):h_.index('</main')]
    h_ = re.sub(r'<details class="full" open data-fold>\s*<summary>Annotated copies</summary>.*?</details>', '', h_, flags=re.S)
    parts_ = re.findall(r'<(section|h1|h2|h3|h4|details|table|svg|figure|ol)\b', h_)
    return parts_, [squash_(re.sub(r'<[^>]+>', '', x_)) for x_ in re.findall(r'<h2\b[^>]*>(.*?)</h2>', h_, flags=re.S)]
slugs_ = [p_ for _, p_ in PLACES]
for base_ in (PUB / 'could-receive', PUB / 'materials' / EDITIONS[0][0].split('/')[0], PUB / 'records'):
    groups_ = {}
    for q_ in base_.rglob('index.html'):
        rel_ = q_.relative_to(PUB).as_posix(); hit_ = next((s_ for s_ in slugs_ if re.search(rf'/{s_}(?=[-/])', '/' + rel_)), None)
        if hit_: groups_.setdefault(rel_.replace(hit_, '*', 1), {})[hit_] = place_parts_(rel_)
    for name_, by_ in groups_.items():
        if set(by_) != set(slugs_): bad(f'{name_}: only {sorted(by_)} have this page; a page for one place is made for every place')
        first_ = by_[min(by_)]
        for s_, x_ in by_.items():
            if x_ != first_: bad(f'{name_}: {s_} does not have the same parts and headings as {min(by_)}')
# Run 19, M1 (Neutrality Test, gate 3, for items built on the 3.18 template): the headline says what the page shows; the page says that it does not weigh the benefits against costs, and that the
# project chose the three cards as examples, not as a ranking. Run 22 (gate 3 passed) asked that it also say that all three pass the test, and where the model documents' standards
# are; the founder chose those words on 18 November 2026, 08:46 (decision sheet 16, S3 C), and at 09:41 that the line name the test, as run 24 asked,
# with the Screen's own name for it, "the In-Kind test" (S6 A). A change of these words needs his answer.
# No state and no kind of project is the default (the founder, 17 December 2026): on a shared page each is named as often as the others, within one, document names and the Public records line left out.
EVEN = ('index.html', 'about/index.html', 'funders/index.html', 'could-receive/index.html', 'records/index.html', 'materials/index.html', 'sponsors/index.html', 'plans/index.html', 'how-it-works/index.html')
EVEN_OUT = (screen['title'], "County records are in Florida's guide so far, for data centers only.")   # what exists so far for one state and one kind
PLAIN_ = {'automated manufacturing': ('a factory', 'factories', 'manufacturing plant'), 'logistics': ('a warehouse', 'warehouses')}   # the plain names the home page, the briefings and the funders' page use, and the words for what the documents cover, "manufacturing plants, automated or not"
for rel_ in EVEN:
    m_ = re.search(r'<main\b.*?</main>', (PUB / rel_).read_text(encoding='utf-8'), flags=re.S)
    b_ = re.sub(r'<div class="sheet">.*?</div>|<div class="covers"[^>]*>.*?</div>\n</div>', ' ', m_.group(0).replace('&shy;', ''), flags=re.S)   # a document's own title and text
    if len(EDITIONS) < len(PLACES) * len(SET_NAME):   # a place has fewer sets than another, so the lists of sets name it less often; the words around them are still held
        b_ = re.sub(r'<table class="pick">.*?</table>|<div class="pane">.*?</div>|<li\b(?:(?!</li>).)*?\bmaterials/2026\.5/.*?</li>|<table\b(?:(?!</table>).)*?doi.*?</table>', ' ', b_, flags=re.S)
    t_ = squash_(re.sub(r'<[^>]+>', ' ', re.sub(r'<(?:script|style)\b.*?</(?:script|style)>', ' ', b_, flags=re.S)))
    for x_ in EVEN_OUT: t_ = t_.replace(x_, ' ')
    t_ = re.sub(r'County records are published for data centers in Florida ?\.', ' ', t_).lower().replace('automated manufacturing plant', 'automated manufacturing')   # one name, counted once
    for what_, names_ in (('state', [s_.lower() for s_, _ in PLACES]), ('kind of project', [n_.lower().removesuffix('s') if n_.endswith('ers') else n_.lower() for n_, _, _ in KINDS])):
        n_ = {x_: t_.count(x_) + sum(t_.count(w_) for w_ in PLAIN_.get(x_, ())) for x_ in names_}
        if max(n_.values()) - min(n_.values()) > 1: bad(f'{rel_}: one {what_} is named more than another: {n_}')
HOME_H1 = 'About the project'
h1s_ = re.findall(r'<h1\b[^>]*>(.*?)</h1>', home_page, flags=re.S)
if [squash_(re.sub(r'<[^>]+>', '', x_)) for x_ in h1s_] != [HOME_H1]: bad(f'index.html: the headline is {[squash_(re.sub(chr(60) + "[^>]+>", "", x_)) for x_ in h1s_]!r}; it reads "{HOME_H1}" (the layout the founder approved on 18 December 2026)')
# The four figures on the page for sponsors each carry a link to where they come from.
sponsors_page = (PUB / 'sponsors' / 'index.html').read_text(encoding='utf-8') if (PUB / 'sponsors' / 'index.html').is_file() else ''
figs_ = re.findall(r'<li><b>(\d+)</b><a href="[^"]+"[^>]*>([^<]+)</a></li>', sponsors_page)
figs_want_ = [str(sum(count_docs_ for count_docs_ in (sum(1 for r_ in ('instruments', 'guide') for d_ in json_of(ROOT / 'src' / 'releases' / f'{k_}.json')[r_] if d_['version']) for k_, _, _ in EDITIONS))), str(len(PLACES)), str(len(KINDS)), '0']
if [n_ for n_, _ in figs_] != figs_want_: bad(f'sponsors/index.html: the figures are {[n_ for n_, _ in figs_]}; they are {figs_want_}')
# The samples on Home are the model documents' own words, whole and unchanged: each is found in a hosted file of the current release.
hosted_text_ = [squash_(f_.read_text(encoding='utf-8')) for f_ in sorted((PUB / 'files' / '2026.5').rglob('*')) if f_.suffix in ('.md', '.txt')]
samples_ = re.findall(r'<div class="sheet"><h3>[^<]+</h3><p><b>([^<]+)</b> <span>(.*?)</span></p></div>', home_page, flags=re.S)
if len(samples_) != 3: bad(f'index.html: {len(samples_)} samples of the model documents; there are three, one for each state and each kind of project')
for h_, x_ in samples_:
    w_ = squash_(html.unescape(re.sub(r'<[^>]+>', '', x_)))
    if not any(w_ in t_ for t_ in hosted_text_): bad(f'index.html: the sample "{h_}" is not in any hosted file word for word')
def found_(u_):
    u_ = squash_(u_).strip('"“”')   # quotation marks around a quoted sentence are the page's own
    if not re.search(r'[A-Za-z0-9]', u_): return True
    def one_(x_):
        x_ = x_.strip()
        if not x_: return True
        forms_ = [x_, x_[0].swapcase() + x_[1:]]; forms_ += [y_.rstrip('.;:,') for y_ in forms_ if y_.rstrip('.;:,') != y_]
        return any(y_ and y_ in corpus_text_ for y_ in forms_)
    if one_(u_): return True
    parts_ = re.split(r'(?<=[.!?])\s+(?=["\u201c]?[A-Z])', u_)   # a run may join sentences that the other project keeps apart
    return len(parts_) > 1 and all(one_(x_) for x_ in parts_)
for rel, us_ in units_.items():
    if rel in RELEASED_PAGES or release_page(rel): continue   # a release's page is tested against the release's own files in section 6
    for u_ in us_:
        if not found_(u_): bad(f'{rel}: words marked as another project\'s that are in none of its released texts or saved data: "{u_[:80]}"')
for rel in ('privacy/index.html', 'accessibility/index.html'):
    if f'"{screen["title"]}"' not in texts.get(rel, ''): bad(f'{rel}: the Screen is not named by its title')
for rel_, t_ in texts_own.items():   # another project's released words keep their own form (the funding statement v0.4 used the older one)
    if 'What Florida Counties Can Do' in t_: bad(f'{rel_}: names the Screen in another form than src/screen.json gives')
# The privacy statement names each case in which details are shared.
privacy_page = (PUB / 'privacy' / 'index.html').read_text(encoding='utf-8') if (PUB / 'privacy' / 'index.html').is_file() else ''
# Tags are read in either case, as a browser reads them: <LI> is a list item too.
m_ = re.search(r'only in these cases:</p>\s*<ul>(.*?)</ul>', privacy_page, flags=re.S | re.I)
listed = [html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(r'<li\b[^>]*>(.*?)</li>', m_.group(1), flags=re.S | re.I)] if m_ else []
if listed != CASES: bad(f'privacy: the cases of sharing are not the seven the policy allows, one for one: {[x for x in listed if x not in CASES] or [x for x in CASES if x not in listed]}')
# The seven cases are the only list in the statement's main text: a second list could add a case the reading above does not see.
main_ = re.search(r'<main\b.*?</main>', privacy_page, flags=re.S | re.I)
if len(re.findall(r'<li\b', main_.group(0) if main_ else '', flags=re.I)) != len(CASES): bad('privacy: its main text holds a list item other than the seven cases of sharing')
if SERVICE not in texts.get('privacy/index.html', ''): bad('privacy: the sentence on a service that holds details is missing')
# A hold covers a claim, audit or investigation that is pending or expected (the policy's section 3.1); a rewording once dropped "or expected".
if 'pending or expected claim, audit or investigation' not in texts.get('privacy/index.html', ''): bad('privacy: the words "pending or expected claim, audit or investigation" are missing')

# 6. Hosted release files: exactly Zenodo's list, each the same size and MD5; the release page uses the release's own words.
MONTHS_ = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
materials_html_ = (PUB / 'materials' / 'index.html').read_text(encoding='utf-8') if (PUB / 'materials' / 'index.html').is_file() else ''
materials_bt_ = block_text(materials_html_)   # the page's words with a space at every block tag, so that a line can be tested across the cells and lists it is set in
hosted = 0; expected = {'.nojekyll', 'favicon.ico', 'CNAME'} | set(BUDGET)
found_assets_ = {f.relative_to(ROOT / 'src' / 'assets').as_posix() for f in (ROOT / 'src' / 'assets').rglob('*') if f.is_file() and f.name != 'desktop.ini'}
for x_ in sorted(found_assets_ - ASSETS): bad(f'src/assets/{x_}: not one of the site\'s asset files; everything in src/assets/ is published')
for x_ in sorted(ASSETS - found_assets_): bad(f'src/assets/{x_} is missing')
expected |= {'assets/' + x_ for x_ in ASSETS} | {'sitemap.xml', 'robots.txt'}
# Each Word copy has a text file of its name, the same words as that file (without a personal name, as on the reading pages), and a link on that file's page and on its set's page; no other file is there.
sys.path.insert(0, str(ROOT / 'tools'))
import word_copies
for x_ in word_copies.faults(): bad(x_)
for q_ in sorted((PUB / 'word').rglob('*')):
    if not q_.is_file() or q_.name == 'desktop.ini': continue
    r_ = q_.relative_to(PUB).as_posix(); expected.add(r_)
    with zipfile.ZipFile(q_) as z_:
        if any(NAME.encode() in z_.read(n_) for n_ in z_.namelist()): bad(f'{r_}: a personal name')
        if any(b'TargetMode="External"' in z_.read(n_) and re.search(rb'Target="(?!https://|mailto:contact@inkindstandard\.org)[^"]*" TargetMode="External"', z_.read(n_)) for n_ in z_.namelist() if n_.endswith('.rels')): bad(f'{r_}: loads or links something outside')
    m_ = re.match(r'word/(\d{4}\.\d+/[a-z-]+)/(\w+)/(.+)\.docx$', r_)
    text_ = word_copies.text_of(q_)
    if not m_ or text_ is None: continue
    if f'{r_}"' not in (PUB / 'materials' / m_.group(1) / 'index.html').read_text(encoding='utf-8') and text_.name not in {f_['file'] for d_ in json_of(ROOT / 'src' / 'releases' / f'{m_.group(1)}.json')['shared'] for f_ in d_['files']}: bad(f'{r_}: no link on its set\'s page')
# The list of pages for search engines names every page but the not-found page and the lasting addresses, and nothing else.
want_ = sorted('https://inkindstandard.org/' + x_.removesuffix('index.html') for x_ in BUDGET if x_ != '404.html' and x_ not in LASTING)
if sorted(re.findall(r'<loc>([^<]+)</loc>', (PUB / 'sitemap.xml').read_text(encoding='utf-8'))) != want_: bad('sitemap.xml: not the site\'s pages')
# A lasting address opens the current release's model private agreement for its own place and kind of project, by itself and by its button.
for rel_, (p_, k_) in LASTING.items():
    if not (PUB / rel_).is_file(): bad(f'{rel_}: no lasting address'); continue
    h_ = (PUB / rel_).read_text(encoding='utf-8'); go_ = re.findall(r'http-equiv="refresh" content="0; url=([^"]+)"', h_); btn_ = re.findall(r'<a class="btn" href="([^"]+)"', h_)
    set_ = own_json_(ROOT / 'src' / 'kinds' / f'{k_}.json')['set']
    if go_ != btn_ or len(go_) != 1 or not re.fullmatch(rf'(?:\.\./){{3}}read/2026\.5/{p_}-{set_}/instruments/model-community-benefits-agreement-[a-z0-9.-]+/', go_[0]) or 'annotated' in go_[0] or not (PUB / go_[0].replace('../', '') / 'index.html').is_file() or (set_ != k_ and ('manufacturing' if 'manufacturing' in k_ else k_) not in go_[0].rsplit('/', 2)[1]): bad(f'{rel_}: opens {go_}')
for rel_id, z in zlists.items():
    md5 = {}
    for key, r in z['records'].items():
        folder = PUB / 'files' / rel_id / key
        want = {f['name'] for f in r['files']}; got = {q.name for q in folder.iterdir() if q.name != 'desktop.ini'} if folder.is_dir() else set()   # Windows adds desktop.ini; it is not part of the site
        if want != got: bad(f'files/{rel_id}/{key}: missing {sorted(want - got)}, extra {sorted(got - want)}')
        if sum(f['size'] for f in r['files']) != r['total']: bad(f'{rel_id}: sizes of {key} do not add up to Zenodo\'s total')
        for f in r['files']:
            expected.add(f'files/{rel_id}/{key}/{f["name"]}')
            q = folder / f['name']
            if not q.is_file(): continue
            b = q.read_bytes(); hosted += 1; md5[(key, f['name'])] = f['md5']
            if len(b) != f['size'] or hashlib.md5(b).hexdigest() != f['md5']: bad(f'files/{rel_id}/{key}/{f["name"]} differs from the copy at Zenodo')
    data_file = ROOT / 'src' / 'releases' / f'{rel_id}.json'
    data = json_of(data_file)
    if PUB == ROOT / 'docs':   # the saved data is exactly what the tool makes from the release's own files
        if rel_id in EDITION: r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_edition_data.py'), '2026.5', '--check'], capture_output=True) if rel_id == EDITIONS[0][0] else None   # one run holds all six
        else: r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_release_data.py'), rel_id, '--print'], capture_output=True)
        if r is not None and (r.returncode or (rel_id not in EDITION and r.stdout != data_file.read_bytes())): bad(f'{rel_id}: src/releases/{rel_id}.json is not what its tool makes: {(r.stderr.decode("utf-8", "replace") or "it differs").strip()[-200:]}')
    def words_of(name):
        for key in z['records']:
            q = PUB / 'files' / rel_id / key / name
            if q.is_file(): return q.read_text(encoding='utf-8')
        return ''
    page_file = PUB / 'materials' / rel_id / 'index.html'
    page = re.sub(r'<!--.*?-->', '', page_file.read_text(encoding='utf-8'), flags=re.S) if page_file.is_file() else ''   # a link inside a comment is not a link
    page_text = texts.get(f'materials/{rel_id}/index.html', '')
    read_ = re.search(r'\d{1,2} [A-Z][a-z]+ 20\d\d', z['read'])
    if not read_ or f"against Zenodo's own list, read on {read_.group(0)}" not in page_text: bad(f'{rel_id}: the page does not say that a program checks each file against Zenodo\'s own list, read on the day the saved list gives ({z["read"]}) (run 19, N4)')
    both = set.intersection(*({f['name'] for f in r['files']} for r in z['records'].values()))
    if {f['file'] for d in data['shared'] for f in d['files']} != both: bad(f'{rel_id}: the files listed as in both records are not the files in both records')
    for d in data['instruments'] + data['guide'] + data['shared']:
        for f in d['files']:
            stem = f['file'].rsplit('.', 1)[0]
            if ('annotated copy' in f['label'].lower()) != stem.endswith('_annotated') or ('clean copy' in f['label'].lower()) != stem.endswith('_clean') or (rel_id in EDITION and ('City edition' in f['label']) != bool(re.search(r'^City_|_City(?=_)', stem))): bad(f'{rel_id}: the label "{f["label"]}" is on {f["file"]}')
        if not d['about']: continue
        needle = d.get('quote') or d['about']
        if needle.lower() not in words_of(d['source']).lower() or d['about'].lower() != needle.lower(): bad(f'{rel_id}: "{needle[:50]}" is not word for word in {d["source"]}')
        if html.escape(d['about']) not in page: bad(f'{rel_id}: the description of {d["name"]} is not on the release page')
    start, manifest = words_of('000_START_HERE.md'), re.sub(r'\s+', ' ', words_of('002_MANIFEST.txt'))
    for b in data['begin']:
        if 'text' in b:   # an edition's step: the start-here file's own words, each file's name replaced by its document's
            said_b_ = re.sub(r'\{(\d)\}', lambda m_: b['files'][int(m_.group(1))]['file'], b['text']).rstrip('.')
            if said_b_ not in re.sub(r'[`*]', '', start) or squash_(re.sub(r'\{(\d)\}', lambda m_: b['files'][int(m_.group(1))]['name'], b['text'])) not in page_text: bad(f'{rel_id}: "{b["text"][:60]}" is not word for word in 000_START_HERE.md, or not on the page')
        elif b['quote'] not in start: bad(f'{rel_id}: "{b["quote"][:50]}" is not word for word in 000_START_HERE.md')
    if data['gaps'] not in manifest or data['gaps'].removeprefix('Known gaps: ') not in page_text: bad(f'{rel_id}: the known gaps are not word for word in the release, or not on the page')
    for r in data['records']:
        zr = z['records'][r['key']]
        if r['contents'] not in start or r['doi'] not in start: bad(f'{rel_id}: the line for {r["label"]} is not as in 000_START_HERE.md')
        for note in r['notes']:
            if note['text'] not in re.sub(r'\s+', ' ', words_of(note['source'])) or note['text'] not in page_text: bad(f'{rel_id}: "{note["text"][:50]}" is not word for word in {note["source"]}, or not on the page')
        if r['credit']:
            c = r['credit']
            if c['text'] not in page_text or f'read/{rel_id}/{SHARED_IN_.get((rel_id, c["file"]), r["key"])}/{reader_slug_(c["file"])}/">{c["link"]}</a>' not in page or c['file'] not in {f['name'] for f in zr['files']}: bad(f'{rel_id}: the line on crediting {r["label"]} is missing or does not link its license file')
        if zr['doi'] != r['doi'] or zr['license'] != r['license']: bad(f'{rel_id}: DOI or license of {r["key"]} differs from Zenodo\'s')
        if rel_id in EDITION and f'{r["label"].split(":")[0]} is under {zr["license"]}, {GLOSS[zr["license"]]}' not in materials_bt_ or f'License: {zr["license"]}' not in page_text: bad(f'{rel_id}: the license of {r["key"]} is not shown as Zenodo has it')
    for k_, n_ in NOTICES['corrections'].get(rel_id, {}).items():
        if n_ not in page_text: bad(f'{rel_id}: the correction notice on its record for {k_} is not on the page word for word')
    if (rel_id not in EDITION and data['title'] != TITLE) or data['title'] not in page_text: bad(f'{rel_id}: the public title is missing from the release page')
    by_slug_ = {(k, reader_slug_(n)): n for k, n in md5}
    linked = {md5.get((k, n)) for k, n in re.findall(r'href="(?:\.\./)*files/' + re.escape(rel_id) + r'/(\w+)/([^"]+)"', page)} | \
             {md5.get((k, by_slug_.get((k, n)))) for k, n in re.findall(r'href="(?:\.\./)*read/' + re.escape(rel_id) + r'/(\w+)/([\w.-]+)/(?:index\.html)?"', page)}
    unlinked = sorted(n for (k, n), m in md5.items() if m not in linked)
    if unlinked: bad(f'{rel_id}: hosted but not linked from the release page: {unlinked}')
materials = texts.get('materials/index.html', '')
# An edition's page gives the two DOIs that always lead to its newest release, each beside its record's number, as its own saved list has them.
for k_ in EDITION:
    if k_ not in zlists: continue
    f_ = PUB / 'materials' / k_ / 'index.html'; x_ = block_text(f_.read_text(encoding='utf-8')) if f_.is_file() else ''
    want_ = ' and '.join(f'doi:{zlists[k_]["records"][r_]["conceptdoi"]} (Record {n_})' for n_, r_ in enumerate(('instruments', 'guide'), 1))
    if x_.count(want_) != 1: bad(f'materials/{k_}: the two DOIs that always lead to the newest release do not read "{want_}"')
# The table of releases on Materials (frame v0.6, section 5): a row for each release, the newest first, each with its date and the DOIs of its two records, as the saved lists give them.
# It is read from the parsed table, row by row, so that a date or a DOI cannot stand in another release's row.
def day_of_(d_): return f'{int(d_[8:])} {MONTHS_[int(d_[5:7]) - 1]} {d_[:4]}'
cur_days_ = {r_['published'] for k_ in EDITION for r_ in zlists.get(k_, {'records': {}})['records'].values()}
if len(cur_days_) != 1: bad(f'src/releases/2026.5: the twelve records have the dates {sorted(cur_days_)}')
rows_want_ = [('2026.5', day_of_(sorted(cur_days_)[0]), 'Twelve records, two for each edition: the table above')] + [(e['release'], day_of_(e['published']), f'doi:{e["instruments"]} · doi:{e["guide"]}') for e in earlier]
rows_want_.sort(key=lambda r: [int(x) for x in re.findall(r'\d+', r[0])], reverse=True)
rows_got_ = [tuple(block_text(c_) for c_ in re.findall(r'<td\b[^>]*>(.*?)</td>', r_, flags=re.S)) for r_ in re.findall(r'<tr\b[^>]*>(.*?)</tr>', (re.search(r'<section class="sec" id="releases">.*?</section>', materials_html_, flags=re.S) or [''])[0], flags=re.S)]
rows_got_ = [r_ for r_ in rows_got_ if r_]
if rows_got_ != rows_want_: bad(f'materials: the table of releases reads {rows_got_}; it must read {rows_want_}: the newest first, each with its date and the DOIs of its two records')
# The table of editions: a row for each, in the frame's order, with its count of documents and its own two DOIs; and the table of three states by three kinds, each cell linked to its edition.
def table_(id_): return [tuple(block_text(c_) for c_ in re.findall(r'<td\b[^>]*>(.*?)</td>', r_, flags=re.S)) for r_ in re.findall(r'<tr>(.*?)</tr>', (re.search(rf'<section class="[^"]*" id="{id_}">.*?</section>', materials_html_, flags=re.S) or [''])[0], flags=re.S) if '<td' in r_]
def count_(k_): return sum(1 for r_ in ('instruments', 'guide') for d_ in json_of(ROOT / 'src' / 'releases' / f'{k_}.json')[r_] if d_['version'])
eds_want_ = [(f'{s_}: {n_} {count_(k_)} documents', *(f'doi:{zlists[k_]["records"][r_]["doi"]}' for r_ in ('instruments', 'guide'))) for k_, s_, n_ in EDITIONS if k_ in zlists]
if table_('editions') != eds_want_: bad(f'materials: the table of editions reads {table_("editions")}; it must read {eds_want_}')
choose_ = (re.search(r'<section class="band cream" id="choose">.*?</section>', materials_html_, flags=re.S) or [''])[0]
if max(len(PLACES), len(KINDS)) <= 6:   # the table of places by kinds; past six of either, a link to each place's page
    grid_ = re.findall(r'href="(?:\.\./materials/)?(2026\.5/[a-z0-9-]+)/(?:index\.html)?(#[\w-]+)?"', choose_)
    grid_want_ = [(f'2026.5/{p_}-{s_}', '#' + a_ if a_ else '') for _, p_ in PLACES for _, s_, a_ in KINDS if any(k_ == f'2026.5/{p_}-{s_}' for k_, _, _ in EDITIONS)]
else:
    grid_ = re.findall(r'href="\.\./could-receive/([a-z0-9-]+)/', choose_); grid_want_ = [p_ for _, p_ in PLACES]
if grid_ != grid_want_: bad(f'materials: the table of states and kinds links {grid_}')
# The mark and the icon are the approved ones, and no built page carries a comment (run 9, the build check, Should fix 2).
if '-->\n' not in (ROOT / 'src' / 'logo.inc').read_text(encoding='utf-8'): bad('src/logo.inc: its note at the top is missing; the build takes the mark from after it')
elif hashlib.sha256((ROOT / 'src' / 'logo.inc').read_text(encoding='utf-8').split('-->\n', 1)[1].strip().encode('utf-8')).hexdigest() != MARK_SHA:
    bad('src/logo.inc: the mark differs from the approved one; a new mark also needs MARK_SHA in this check, with the founder\'s approval (the runbook, section 6)')
for p_ in (ROOT / 'src' / 'assets' / 'favicon.ico', PUB / 'favicon.ico', PUB / 'assets' / 'favicon.ico'):
    if not p_.is_file() or hashlib.sha256(p_.read_bytes()).hexdigest() != ICON_SHA:
        bad(f'{p_.relative_to(ROOT).as_posix()}: the browser icon is missing or differs from the approved one; a new icon also needs ICON_SHA in this check, with the founder\'s approval (the runbook, section 6)')
for p_ in sorted(PUB.rglob('*.html')):
    if p_.relative_to(PUB).parts[0] != 'files' and '<!--' in p_.read_text(encoding='utf-8'):
        bad(f'{p_.relative_to(PUB).as_posix()}: a comment in a built page; a published page carries none, so take it out of src/')
# Nothing else is in the folder: no stray file, no image file. (Windows adds desktop.ini to folders; it never reaches the repository.)
for f in PUB.rglob('*'):
    if not f.is_file() or f.name == 'desktop.ini': continue
    rel = f.relative_to(PUB).as_posix()
    if f.suffix.lower() in ('.png', '.svg', '.jpg', '.jpeg', '.gif', '.webp'):
        if rel not in LOGO_FILES or hashlib.sha256(f.read_bytes()).hexdigest() != LOGO_FILES[rel]: bad(f'image file {rel}: the site keeps the two approved logo files and no other image file; a new one needs its checksum in LOGO_FILES, with the founder\'s approval (the workspace the drafts are made in adds a provenance record to each PNG and SVG file it hands over, which changes the file)')
    elif rel not in expected: bad(f'a file that is not part of the site: {rel}')

# 7. Colors, paint and motion (frame v0.6, sections 7 to 9; decision sheet 15, X1 A and X4 A). Every color is named in one of four sets: the light set (:root), the dark
# set the switch gives (:root[data-theme="dark"]), the same dark set for a device that asks for dark unless the switch says light, and the print set. A rule uses a color only
# through a name. In each theme text reaches 7 to 1 and every mark that must be seen reaches 3 to 1 (the same pairs as the design's own tool, tools/contrast.py, which the
# founder's decision sheet 15 reports); the browser check (look_check.py) measures what the pages really show in both themes besides.
css = (PUB / 'assets' / 'site.css').read_text(encoding='utf-8')
plain_ = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
if re.search(r'url\(\s*["\']?(?:[a-z]+:|//)', css) or '@import' in css: bad('site.css loads from another host')
for f in re.findall(r'url\("([^"]+)"\)', css):
    if not (PUB / 'assets' / f).is_file(): bad(f'site.css: missing {f}')
def css_rules(sheet):
    """Each rule as (enclosing at-rules, selector, declarations). The first is '' outside an at-rule; a rule inside @keyframes inside @media is under
    '@media ... > @keyframes ...'. Selectors have their white space collapsed. The braces must balance."""
    text_, out_, stack_, start_ = re.sub(r'/\*.*?\*/', '', sheet, flags=re.S), [], [], 0
    for m_ in re.finditer(r'[{}]', text_):
        if m_.group() == '{':
            stack_.append(re.sub(r'\s+', ' ', text_[start_:m_.start()].strip())); start_ = m_.end()
        else:
            if not stack_: raise SystemExit('site.css: a } with no {')
            body_, head_ = text_[start_:m_.start()], stack_.pop()
            if body_.strip(): out_.append((' > '.join(h for h in stack_ if h.startswith('@')), head_, [(d.split(':', 1)[0].strip(), d.split(':', 1)[1].strip()) for d in body_.split(';') if ':' in d]))
            start_ = m_.end()
    if stack_: raise SystemExit('site.css: a { with no }')
    return out_

SETS = {('', ':root'): 'light', ('', ':root[data-theme="dark"]'): 'dark', ('@media (prefers-color-scheme:dark)', ':root:not([data-theme="light"])'): 'auto',
        ('@media print', ':root,:root[data-theme],:root:not([data-theme="light"])'): 'print'}
sheet_rules = css_rules(css)
sets_ = {SETS[(m_, s_)]: {k_[2:]: v_ for k_, v_ in d_ if k_.startswith('--')} for m_, s_, d_ in sheet_rules if (m_, s_) in SETS}   # names without their two hyphens
if set(sets_) != set(SETS.values()) or sum(1 for m_, s_, d_ in sheet_rules if (m_, s_) in SETS) != 4:
    bad('site.css: the colors are not named in exactly four sets (light, dark, dark for a device that asks, print)')
    sets_ = {k_: sets_.get(k_, {}) for k_ in SETS.values()}
if sets_['auto'] != sets_['dark']: bad('site.css: the dark set for a device that asks for dark differs from the dark set the switch gives')
if sets_['print'] != sets_['light']: bad('site.css: the print set differs from the light set')
THEME = {'light': dict(sets_['light']), 'dark': {**sets_['light'], **sets_['dark']}}   # the dark theme is the light set with the dark set laid over it
HEX6 = re.compile(r'#[0-9A-Fa-f]{6}')
RGBA = re.compile(r'rgba\((\d{1,3}),(\d{1,3}),(\d{1,3}),(\.\d+|1|0)\)')
for sname_, st_ in sets_.items():
    for n_, v_ in st_.items():
        if HEX6.fullmatch(v_) or RGBA.fullmatch(v_): continue
        if n_ == 'band-rule' and re.fullmatch(r'linear-gradient\(90deg(?:,#[0-9A-Fa-f]{6}){4}\)', v_): continue   # the four colors blend (the founder's request of 18 November 2026, 16:03)
        if n_ in ('sans', 'mono') and v_.startswith('"Atkinson Hyperlegible'): continue
        if (n_, v_) in (('link', 'var(--accent)'), ('focus', 'var(--focus-base)')): continue
        if n_ == 'wm-o' and re.fullmatch(r'\.\d+', v_): continue
        if n_ in ('r', 'r-s') and re.fullmatch(r'\d+px', v_): continue
        if n_.startswith('sh-') and re.fullmatch(r'0 [-\dpx ]+rgba\([\d,.]+\)(?:,0 [-\dpx ]+rgba\([\d,.]+\))*', v_): continue
        bad(f'site.css: --{n_} in the {sname_} set is "{v_}"; a named color is #RRGGBB, with rgba only for the lines, rings, soft fills and shadows this check lists')
def lum(hex_):
    c_ = [int(hex_[i_:i_ + 2], 16) / 255 for i_ in (1, 3, 5)]
    c_ = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in c_]
    return .2126 * c_[0] + .7152 * c_[1] + .0722 * c_[2]
def over(fg_, bg_):
    """The color a (maybe see-through) foreground shows on a solid ground, as #RRGGBB."""
    m_ = RGBA.fullmatch(fg_)
    if not m_: return fg_
    a_ = float(m_.group(4)); b_ = [int(bg_[i_:i_ + 2], 16) for i_ in (1, 3, 5)]
    return '#' + ''.join(f'{round(int(m_.group(k_ + 1)) * a_ + b_[k_] * (1 - a_)):02X}' for k_ in range(3))
def ratio(fg_, bg_):
    bg_ = bg_ if HEX6.fullmatch(bg_) else over(bg_, '#FFFFFF')
    fg_ = over(fg_, bg_)
    hi_, lo_ = sorted((lum(fg_), lum(bg_)), reverse=True)
    return (hi_ + .05) / (lo_ + .05)
def tokens(t, *pairs):
    """Each pair of names as (fg, bg) values in theme t; a name beginning # is a color as written."""
    return [(a, b, t[a] if not a.startswith('#') else a, t[b] if not b.startswith('#') else b) for a, b in pairs]
def text_pairs(t):
    P = [(fg, bg) for fg in ('ink', 'ink2', 'accent') for bg in ('bg', 'card', 'tray', 'tint')]
    P += [('mast-ink', 'mast'), ('mast', '#FFFFFF'),   # the last: the pressed theme button, the header's color on white
          ('btn-ink', 'btn'), ('btn-ink', 'btn-hover'), ('pub-ink', 'pub-bg')]
    P += [(f'v-{v}', f'v-{v}-bg') for v in ('ok', 'prov', 'cond', 'no', 'na')]
    return tokens(t, *P)
def page_pairs(t):
    """The December 2026 design: words on a brand color, on a section's ground, on white paper. Measured at 4.5 to 1, WCAG 2.2 AA; the rest of the site keeps 7."""
    P = [(f'a{n}-ink', f'a{n}') for n in (1, 2, 3, 4)] + [('st-ink', 'st'), ('deep-ink', 'deep'), ('page-ink', 'page'), ('hl-ink', 'hl'), ('hl-ink', 'gold-hover'), ('ink', 'pane'), ('bg', 'ink'), ('mast-ink', 'mast'),
        ('seci', 'sec'), ('gi', 'g2'), ('gi', 'g3'), ('gi', 'g5'), ('page', 'g1'), ('e1', 'g1'), ('e2', 'g2'), ('e3', 'g3'), ('e4', 'g3'), ('e5', 'g5'), ('focus-base', 'sec')]   # the colored words of the home page's sentence, and a choice that is pressed (18 December 2026)
    return tokens(t, *P)
def mark_pairs(t):
    P = [('ctl', bg) for bg in ('bg', 'card', 'tray')] + [('focus-base', bg) for bg in ('bg', 'card', 'tray', 'tint')]
    P += [('gold', 'mast'), ('mast-ring', 'mast'), ('mark', 'bg'), ('mark', 'tray'), ('mark', 'card'), ('gaps-top', 'card'), ('ico-ink', 'ico-bg')]
    P += [(f'h-{h}-ink', f'h-{h}-bg') for h in ('std', 'item', 'lease', 'priv')]
    P += [('v-ok-line' if v == 'ok' else f'v-{v}', 'card') for v in ('ok', 'prov', 'cond', 'no', 'na')]
    return tokens(t, *P)
lowest = {7.0: 99, 4.5: 99, 3.0: 99}; n_pairs = 0; named_ = set()
for tname_, t_ in THEME.items():
    for pairs_, floor_ in ((text_pairs, 7.0), (page_pairs, 4.5), (mark_pairs, 3.0)):
        try: got_ = pairs_(t_)
        except KeyError as e_:
            bad(f'{tname_}: the color --{e_.args[0]} this check measures is not named'); continue
        for a_, b_, fa_, fb_ in got_:
            named_ |= {a_, b_}; n_pairs += 1
            c_ = ratio(fa_, fb_); lowest[floor_] = min(lowest[floor_], c_)
            if c_ < floor_: bad(f'{tname_}: {a_} on {b_} is {c_:.2f} to 1, under {floor_:g}')
# Every name the two style sheets use is one the sheet gives; a name that is not given would show no color at all.
for f_ in ('site.css', 'read.css', 'brief.css', 'story.css', 'ahead.css', 'list.css'):
    for n_ in sorted(set(re.findall(r'var\(--([\w-]+)', (ROOT / 'src' / 'assets' / f_).read_text(encoding='utf-8'))) - set(THEME['light']) - {'i', 'p', 'gut'}): bad(f'{f_} uses --{n_}, which no set names')
# Every named #RRGGBB color is measured in some pair, or is listed here as a line that only separates; a new color cannot be added and used unchecked.
DECOR = {f'c{n}' for n in range(1, 9)} | {'m-paused', 'm-ban', 'm-pending', 'm-none', 'm-pat', 'deep-line', 'rule', 'rule2', 'accent', 'focus-base', 'btn-line', 'tab-on'}   # the star's petals carry no meaning, and the map's colors are told apart by pattern and counted in the list beside it; accent and focus-base are measured as text and mark above; the rest only separate or underline
for n_ in sorted({n for st_ in sets_.values() for n, v in st_.items() if HEX6.fullmatch(v)} - named_ - DECOR): bad(f'site.css: --{n_} is a named color this check does not measure')
for n_ in sorted(n for n in named_ if not n.startswith('#') and n not in THEME['light']): bad(f'check_site.py names --{n_}, which site.css does not')   # a name that begins with # is a plain white, written as it is
# A color is used only through its name: none written outside the sets; a name set elsewhere only points at a name measured above, or is a plain step number.
if re.search(r'#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(', re.sub(r':root[^{}]*\{[^{}]*\}', '', plain_)): bad('site.css: a color is written outside the named sets')
POINTS = {'--gut': {'max(4rem,calc((100vw - 82rem)/2))', '2rem', '1.25rem', '0rem'}, '--link': {'var(--gi)', 'var(--seci)', 'var(--page)', 'var(--ink)', 'var(--ink)!important', 'var(--deep-ink)', 'var(--st-ink)', 'var(--a1-ink)', 'var(--a2-ink)', 'var(--accent)', 'var(--mast-ink)', 'var(--band-link)', 'var(--nums-link)'}, '--focus': {'var(--gi)', 'var(--page)', 'var(--st-ink)', 'var(--a1-ink)', 'var(--a2-ink)', 'var(--focus-base)', 'var(--gold)', 'var(--band-focus)', 'var(--nums-focus)'},
          '--mark': {'var(--mark)', 'var(--band-mark)', 'var(--nums-mark)'}}
for media_, sel_, decls_ in sheet_rules:
    if (media_, sel_) in SETS: continue
    for p_, v_ in decls_:
        if p_.startswith('--') and not (v_ in POINTS.get(p_, ()) or (p_ == '--i' and re.fullmatch(r'\d', v_))): bad(f'site.css: {sel_} sets {p_}: {v_}; outside the four sets only the step number and the pointers this check lists may be set')
class NamesOnly(dict):
    def __missing__(self, k): return '#000000'   # only the names are used below
TEXT_NAMES = {a for f_ in (text_pairs, page_pairs) for a, _, _, _ in f_(NamesOnly(THEME['light']))} | {'link'}
ICON_INKS = {'ico-ink'} | {f'h-{h}-ink' for h in ('std', 'item', 'lease', 'priv')}   # the icons' colors, measured as marks
WORDS = {'solid', 'dashed', 'dotted', 'none', 'transparent', 'currentColor', 'inherit', 'Canvas', 'CanvasText', 'LinkText', 'ButtonText', 'inset', 'important', 'px', 'rem', 'em', 'separate', 'collapse'}
PAINT = ('color', 'background', 'background-color', 'background-image', 'outline', 'outline-color', 'fill', 'stroke', 'text-decoration-color', 'box-shadow', 'caret-color', 'accent-color', 'column-rule')
for media_, sel_, decls_ in sheet_rules:
    if (media_, sel_) in SETS or sel_.startswith('@font-face'): continue
    for prop, value in decls_:
        if prop in ('filter', 'backdrop-filter', 'mix-blend-mode', '-webkit-text-fill-color', '-webkit-text-stroke', '-webkit-text-stroke-color', 'forced-color-adjust') or 'color-mix(' in value: bad(f'site.css: {sel_} changes a color with {prop}')
        if prop == 'color' and 'transparent' in value: bad(f'site.css: {sel_} makes text transparent')
        if prop == 'outline-color': bad(f'site.css: {sel_} changes the focus outline\'s color; the focus color is the name --focus, pointed at a measured name where the ground changes')
        if prop in PAINT or prop.startswith('border'):
            for word in re.findall(r'(?<![\w(-])[A-Za-z][A-Za-z-]*(?![\w(-])', re.sub(r'var\(--[\w-]+\)', ' ', value)):
                if word not in WORDS: bad(f'site.css: {sel_} sets {prop} with the word "{word}"; a color is used only through its name')
        if prop == 'color':
            for n in re.findall(r'var\(--([\w-]+)\)', value):
                if n not in TEXT_NAMES and not (n in ICON_INKS and sel_.endswith('.ico')): bad(f'site.css: {sel_} uses --{n} as a text color; it is not measured as one')   # an icon's ink is measured as a mark (3 to 1); the page rule keeps words out of .ico
        if prop.startswith('outline') and re.fullmatch(r'0|none|0 none|none 0', value): bad(f'site.css: {sel_} removes the focus outline')
top = {s_: dict(d_) for m_, s_, d_ in sheet_rules if not m_}
if top.get('a', {}).get('text-decoration') != 'underline': bad('site.css: links are not underlined (the rule for "a")')
if top.get('a:focus-visible,button:focus-visible,summary:focus-visible', {}).get('outline') != '4px solid var(--focus)': bad('site.css: missing the focus rule "outline:4px solid var(--focus)" for links, buttons and summaries')
if any('class="vh"' in q.read_text(encoding='utf-8') for q in pages) and top.get('.vh', {}).get('clip-path') != 'inset(50%)': bad('site.css: the rule that hides words kept for screen readers (.vh) is missing')
if top.get('[hidden]', {}).get('display') != 'none!important': bad('site.css: the rule that keeps a hidden element hidden ([hidden]) is missing')
# Paint is held as it is (C4-06): "all" is not used; generated content, underlines, focus outlines and opacity exactly as listed, by media block and selector. A deliberate
# change to these is made here too. Every opacity below is a still or a motion step that sits inside the media block for devices that have not asked for reduced motion,
# except the watermark's own (a fixed figure from the named set) and the diagram's dimming while a home is hovered, which dims other lines and labels, never text a reader needs.
HELD_PAINT = {
    ('', 'a', 'text-decoration'): 'underline',
    ('', 'a', 'text-decoration-thickness'): '.08em',
    ('', 'a', 'text-underline-offset'): '.18em',
    ('', 'a:hover', 'text-decoration-thickness'): '.16em',
    ('', 'a:focus-visible,button:focus-visible,summary:focus-visible', 'outline'): '4px solid var(--focus)',
    ('', 'a:focus-visible,button:focus-visible,summary:focus-visible', 'outline-offset'): '3px',
    ('', '.brand', 'text-decoration'): 'none',
    ('', '.nav a', 'text-decoration'): 'none',
    ('', '.nav a:hover,.nav a.on', 'text-decoration'): 'underline',
    ('', '.nav a:hover,.nav a.on', 'text-decoration-thickness'): '3px',
    ('', '.nav a:hover,.nav a.on', 'text-underline-offset'): '.5em',
    ('', '.theme button:hover', 'text-decoration'): 'underline',
    ('', '.mnav li a', 'text-decoration'): 'none',
    ('', '.btn', 'text-decoration'): 'none',
    ('', '.btn:hover', 'text-decoration'): 'underline',
    ('', '.vd::before', 'content'): '""',
    ('', '.stepper::before', 'content'): '""',
    ('', '.stepper>li::before', 'content'): 'counter(st)',
    ('', '.stepper>li::after', 'content'): '""',
    ('', '.stepper summary::after', 'content'): '""',
    ('@media (prefers-reduced-motion:no-preference)', '.fx-wait', 'opacity'): '0',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes rise', 'from', 'opacity'): '.35',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes rise', 'to', 'opacity'): '1',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes reveal', 'from', 'opacity'): '0',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes reveal', 'to', 'opacity'): '1',
    ('@media (max-width:860px)', '.ledger td[data-label]::before', 'content'): 'attr(data-label) ": "',
    ('', '.more summary::before', 'content'): '""',
    ('', '.where:has(.home[data-h="std"]:hover) .dg-line:not([data-h="std"]),.where:has(.home[data-h="item"]:hover) .dg-line:not([data-h="item"]),.where:has(.home[data-h="lease"]:hover) .dg-line:not([data-h="lease"]),.where:has(.home[data-h="priv"]:hover) .dg-line:not([data-h="priv"])', 'opacity'): '.22',
    ('', '.where:has(.home[data-h="std"]:hover) .dg-lab:not([data-h="std"]),.where:has(.home[data-h="item"]:hover) .dg-lab:not([data-h="item"]),.where:has(.home[data-h="lease"]:hover) .dg-lab:not([data-h="lease"]),.where:has(.home[data-h="priv"]:hover) .dg-lab:not([data-h="priv"])', 'opacity'): '.3',
    ('@media (prefers-reduced-motion:no-preference)', '.dg-wait .ah', 'opacity'): '0',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes show', 'from', 'opacity'): '0',
    ('@media (prefers-reduced-motion:no-preference) > @keyframes show', 'to', 'opacity'): '1',
    ('', 'a.pane', 'text-decoration'): 'none',
    ('', 'a.pane span', 'text-decoration'): 'underline',
    ('', 'a.pane span', 'text-decoration-thickness'): '.08em',
    ('', 'a.pane span', 'text-underline-offset'): '.25em',
    ('', 'a.pane:hover span', 'text-decoration-thickness'): '.16em',
    ('', '.covers>div::after', 'content'): '""',
    ('', '.order:not(.plain)>li::before', 'content'): 'counter(o)',
    ('', '.mail a', 'text-decoration-thickness'): '3px',
    ('', '.where-to span::before', 'content'): '""',
    ('', '.full>summary::after', 'content'): '""',
    ('', '.fold>summary::after', 'content'): '""',
    ('@media print', '.fx-wait', 'opacity'): '1!important',
    ('@media print', 'main a[href^="http"]:not(.doi)::after', 'content'): '" (" attr(href) ")"',
    ('@media print', 'main a[data-url]::after', 'content'): '" (" attr(data-url) ")"',
    ('@media print', 'main .released a[href]::after', 'content'): 'none'}
seen_ = set()
for media_, sel_, decls_ in sheet_rules:
    for prop_, value_ in decls_:
        if prop_ == 'all': bad(f'site.css: {sel_} uses "all", which resets every property at once')
        elif prop_ in ('content', 'opacity') or prop_.startswith(('text-decoration', 'text-underline', 'outline')):
            seen_.add((media_, sel_, prop_))
            if HELD_PAINT.get((media_, sel_, prop_)) != value_: bad(f'site.css: {(media_ + " ") if media_ else ""}{sel_} sets {prop_}: {value_}; underlines, focus outlines, generated content and opacity are held as this check lists them')
for k_ in sorted(HELD_PAINT.keys() - seen_): bad(f'site.css: {k_[1]} no longer sets {k_[2]}: {HELD_PAINT[k_]}')
# Motion (frame section 7): everything that moves or changes is inside the media block for devices that have not asked for reduced motion; the print rule shows the
# still version; no step runs over the limits the frame gives (a reveal 400 ms and 16 px, the drawing 1.5 s, a switch 200 ms, five seconds in all).
NO_PREF = '@media (prefers-reduced-motion:no-preference)'
STEP_MAX = 3   # the largest step number the rules give (--i)
def seconds(t_): return float(t_[:-2]) / 1000 if t_.endswith('ms') else float(t_[:-1])
def delay_of(v_):
    m_ = re.fullmatch(r'calc\((?:(?P<a>[\d.]+m?s) ?\+ ?)?var\(--i,0\)\*(?P<b>[\d.]+m?s)\)', v_)
    if m_: return (seconds(m_.group('a')) if m_.group('a') else 0) + STEP_MAX * seconds(m_.group('b'))
    return seconds(v_) if re.fullmatch(r'[\d.]+m?s', v_) else None
ends = {}
for media_, sel_, decls_ in sheet_rules:
    d_ = dict(decls_)
    for prop_, value_ in decls_:
        v0_ = value_.replace('!important', '').strip()   # a declaration that takes motion away may carry !important (the print rule, run 21, Must fix 1)
        if prop_.startswith(('animation', 'transition', 'scroll-behavior')) and v0_ not in ('none', 'auto') and media_ != NO_PREF:
            bad(f'site.css: {sel_} sets {prop_} outside the media block for devices that have not asked for reduced motion')
        if prop_ == 'animation' and media_ == NO_PREF:
            if v0_ == 'none': continue   # a section waiting to be revealed has no animation yet
            m_ = re.match(r'(\w+) ([\d.]+m?s)\b', value_)
            if not m_: bad(f'site.css: {sel_} sets animation: {value_}, which this check cannot read'); continue
            name_, dur_ = m_.group(1), seconds(m_.group(2)); delay_ = delay_of(d_.get('animation-delay', '0s'))
            if delay_ is None: bad(f'site.css: {sel_} sets animation-delay: {d_["animation-delay"]}, which this check cannot read'); continue
            ends.setdefault(name_, []).append((sel_, dur_, delay_ + dur_))
        if prop_ == 'transition' and v0_ != 'none':
            for part_ in value_.split(','):
                m_ = re.search(r'\s([\d.]+m?s)\b', part_)
                if not m_ or seconds(m_.group(1)) > .2: bad(f'site.css: {sel_} sets transition: {part_.strip()}; a switch takes at most 200 ms')
LIMITS = {'rise': (.5, .8), 'reveal': (.4, .7), 'draw': (.6, 1.5), 'show': (.2, 1.5)}   # name: (longest single step, latest end counting the largest step delay); the tab switch, .2 s, is the "reveal" keyframes
for name_, rows_ in ends.items():
    if name_ not in LIMITS: bad(f'site.css: an animation named {name_} that this check does not know'); continue
    for sel_, dur_, end_ in rows_:
        if (name_ == 'reveal' and '.tabpanel' in sel_ and dur_ > .2) or dur_ > LIMITS[name_][0] or end_ > LIMITS[name_][1] or end_ > 5: bad(f'site.css: {sel_} runs the {name_} animation for {dur_:g} s, ending at {end_:g} s, over its limit')
for media_, sel_, decls_ in sheet_rules:
    if '@keyframes' in media_:
        for p_, v_ in decls_:
            if p_ == 'transform' and v_ != 'none' and not re.fullmatch(r'translateY\((\d+)px\)', v_): bad(f'site.css: a keyframe moves with {v_}; only a rise of at most 16 px is allowed')
            m_ = re.fullmatch(r'translateY\((\d+)px\)', v_)
            if m_ and int(m_.group(1)) > 16: bad(f'site.css: a keyframe moves {m_.group(1)} px; the limit is 16')
            if p_ not in ('opacity', 'transform', 'stroke-dashoffset'): bad(f'site.css: a keyframe sets {p_}; only opacity, a short rise and the drawing\'s dash may change')
if not any(m_ == '@media print' and s_ == '.fx-wait' and dict(d_).get('opacity') == '1!important' for m_, s_, d_ in sheet_rules): bad('site.css: the print rule that shows a section waiting to be revealed is missing')
# Paper shows every word (run 21, Must fix 1): the browser takes its copy as it switches to print, so nothing may be animating then (an animation that starts with the switch is at its first
# frame, with its words faded out), and a heading the script has put away with [hidden] must still print (a rule without !important loses to the one for [hidden]).
if not any(m_ == '@media print' and s_ == '*,*::before,*::after' and dict(d_).get('animation') == 'none!important' and dict(d_).get('transition') == 'none!important' for m_, s_, d_ in sheet_rules): bad('site.css: the print rule that stops every animation and transition on paper is missing (run 21, Must fix 1)')
# Paper keeps every link (run 22, Should fix 2): a button is a link, and a link prints with its address (frame v0.6, section 8), so the print rules do not put a group of buttons away. Each prints as a plain link:
# dark text and no fill, because a fill is not printed unless the reader asks for background graphics, and the band's light text on it would vanish.
for m_, s_, d_ in sheet_rules:
    if m_ == '@media print' and dict(d_).get('display', '').startswith('none') and any(re.search(r'(?:^|[\s>+~])(?:\.actions|\.btn)$', x_.strip()) for x_ in s_.split(',')):
        bad(f'site.css: the print rule {s_} puts the buttons away; they are links, and a link prints with its address (run 22, Should fix 2)')
if not any(m_ == '@media print' and s_ == 'main .actions .btn' and dict(d_).get('background') == 'none' and dict(d_).get('border') == '0' and dict(d_).get('color') == 'var(--ink)' for m_, s_, d_ in sheet_rules):
    bad('site.css: the print rule that prints each button as a plain link (dark text, no fill, no border) is missing (run 22, Should fix 2)')
fonts = [f for f in (PUB / 'assets' / 'fonts').glob('*.woff')] if (PUB / 'assets' / 'fonts').is_dir() else []
if not fonts or not (PUB / 'assets' / 'fonts' / 'OFL-AtkinsonHyperlegible.txt').is_file(): bad('the font files or their license file are missing')
# No DOI is typed by hand on a page: the build places each one from src/releases/.
for f in sorted((ROOT / 'src' / 'pages').glob('*.html')) + [ROOT / 'src' / 'layout.html']:
    if 'zenodo.' in f.read_text(encoding='utf-8'): bad(f'src/{f.relative_to(ROOT / "src").as_posix()}: a DOI typed by hand; use {{{{doi:...}}}}, {{{{alldoi:...}}}} or {{{{earlier}}}}')
    if re.search(DATE_TYPED, re.sub(DATE_ALLOWED, '', f.read_text(encoding='utf-8').replace('Until 1 October 2027 in every county and city', '') if f.name == 'guide.html' else f.read_text(encoding='utf-8'))):   # the day Ch. 2025-190, s. 28, itself sets: a date in a law, not a release's
        bad(f'src/{f.relative_to(ROOT / "src").as_posix()}: a date typed by hand; a release\'s date is placed with {{{{published:...}}}}, and a dated note begins '
            '"Automated checks,", "By hand," or "Correction," and gives the day, the month in full and the year')
# Each record's line reads as the release's own data gives it (frame v0.6, section 5): its contents, the count of its documents that have a version, its own DOI and its license; on
# Home and Materials the license's plain words follow (run 19, S5). A DOI or a license cannot stand beside the wrong record while both are on the page (the build check of candidate 4, C4-07).
cur = {k_: zlists[k_]['records'] for k_ in EDITION if k_ in zlists}
read_n_ = {m_.group(0) for k_ in cur for m_ in [re.search(r'\d{1,2} [A-Z][a-z]+ 20\d\d', zlists[k_]['read'])] if m_}
if len(read_n_) != 1 or f"checked against Zenodo's own list, read on {next(iter(read_n_))}" not in materials_bt_: bad(f'materials: the page does not say that the copies are checked against Zenodo\'s own list, read on the day the saved lists give ({read_n_}) (run 19, N4)')
# An edition's own DOIs stand on Model documents and on its own page; on a page of another project's released texts they are that project's; Release 2026.4's correction notices name two.
for q in pages:
    rel_ = q.relative_to(PUB).as_posix()
    if rel_ == 'materials/index.html' or rel_ in RELEASED_PAGES: continue
    h_ = reader_text_(rel_, q.read_text(encoding='utf-8')) if rel_ in READER_OF else q.read_text(encoding='utf-8')
    for n_ in NOTICES['corrections'].get('2026.4', {}).values() if rel_ == 'materials/2026.4/index.html' else (): h_ = h_.replace(html.escape(n_, quote=False), '')
    if rel_ == 'after-20-years/index.html' and all(any(r_['doi'] in h_ for r_ in recs_.values()) for recs_ in cur.values()): continue   # the evidence page's approved words cite every edition, so that no state or kind is put first
    for k_, recs_ in cur.items():
        if rel_ == f'materials/{k_}/index.html': continue
        for rec_ in recs_.values():
            if rec_['doi'] in h_ and rel_ != f'materials/{k_}/index.html' and not any(rec_['doi'] in d_['about'] for r_ in ('instruments', 'guide') for d_ in (json_of(ROOT / 'src' / 'releases' / f'{RELEASE_OF[rel_]}.json')[r_] if rel_ in RELEASE_OF else [])): bad(f'{rel_}: the DOI {rec_["doi"]} belongs to the edition {k_}, on its own page and Model documents only')
# Each release's page names its own release in its heading, its trail and its opening line, gives its own date, and links only its
# own files; the home page's and Materials' buttons lead to the newest release, in those words (C4-12).
MONTHS_ = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
def words_in(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()
for rel_id, z in zlists.items():
    rp_ = PUB / 'materials' / rel_id / 'index.html'
    if not rp_.is_file(): bad(f'materials/{rel_id}: the release has no page'); continue
    h_ = re.sub(r'<!--.*?-->', '', rp_.read_text(encoding='utf-8'), flags=re.S)
    h1_, trail_, lead_ = (re.search(x, h_, flags=re.S) for x in (r'<h1\b[^>]*>(.*?)</h1>', r'<p class="crumbs">(.*?)</p>', r'<p class="lead">(.*?)</p>'))
    days_ = {r['published'] for r in z['records'].values()}
    day_ = (lambda y, m, d: f'{int(d)} {MONTHS_[int(m) - 1]} {y}')(*days_.pop().split('-')) if len(days_) == 1 else None
    title_ = json_of(ROOT / 'src' / 'releases' / f'{rel_id}.json')['title']; num_ = rel_id.split('/')[0]
    name_ = f'{EDITION[rel_id][0]}: {EDITION[rel_id][1]}' if rel_id in EDITION else f'Release {rel_id}'
    if not h1_ or words_in(h1_.group(1)) != name_: bad(f'materials/{rel_id}: its heading does not read "{name_}"')
    if not trail_ or not words_in(trail_.group(1)).endswith(f'/ {name_}') or f'Release {num_}' not in words_in(trail_.group(1)): bad(f'materials/{rel_id}: its trail does not end with "{name_}"')
    if not lead_ or not words_in(lead_.group(1)).startswith(f'Release {num_} of "{title_}", published on {day_}.'): bad(f'materials/{rel_id}: its opening line does not name its own release and date')
    for href_ in re.findall(r'href="([^"]*files/[^"]*)"', h_):
        if f'files/{rel_id}/' not in href_: bad(f'materials/{rel_id}: a link to another release\'s files: {href_}')
if not re.search(r'<a class="btn gold" href="\.\./materials/(?:index\.html)?"(?: data-url="[^"]*")?>Open the model documents</a>', home_html_): bad('about/index.html: its button does not lead to Model documents')
# Every page but the home page and the not-found page is linked from another page.
linked_pages = set()
for q in pages:
    if q.relative_to(PUB).as_posix() == '404.html': continue   # a link from the not-found page alone does not count; nor does one inside a comment
    for href in re.findall(r'<a [^>]*href="([^"#:]+)(?:#[^"]*)?"', re.sub(r'<!--.*?-->', '', q.read_text(encoding='utf-8'), flags=re.S)):
        target = pathlib.Path(os.path.normpath((PUB / href.lstrip('/')) if href.startswith('/') else (q.parent / href)))
        if target.is_dir(): target = target / 'index.html'
        if target != q and target.suffix == '.html' and (PUB in target.parents): linked_pages.add(target.relative_to(PUB).as_posix())
for q in pages:
    rel_ = q.relative_to(PUB).as_posix()
    if rel_ not in ('index.html', '404.html') and rel_ not in linked_pages and rel_ not in LASTING: bad(f'{rel_}: no other page links to it')

# 8. The script, the sizes and the addresses (frame v0.6, section 7, "Speed" and "Motion"; decision sheet 15, X1 A). The site's one script is its own file: no network, no cookie, no library,
# no timer and no address. It keeps one choice, the color theme, in the browser's own storage under one name; the count-up runs 1.2 seconds; every other number in it is a fraction or a step.
js_ = (ROOT / 'src' / 'assets' / 'site.js').read_text(encoding='utf-8')
def js_code_of_(js):
    """The script's code with its comments taken out and its strings kept, read through once so that a "/*" inside a string is not taken for a comment. None where it cannot be read
    that way: a double quote, a backtick or a string left open (the script is written with single quotes only; run 20)."""
    out, i, n = [], 0, len(js)
    while i < n:
        c = js[i]
        if c == "'":
            j = i + 1
            while j < n and js[j] != "'":
                if js[j] == '\\': j += 1
                if j < n and js[j] == '\n': return None
                j += 1
            if j >= n: return None
            out.append(js[i:j + 1]); i = j + 1
        elif js.startswith('/*', i):
            j = js.find('*/', i + 2)
            if j < 0: return None
            out.append(' '); i = j + 2
        elif js.startswith('//', i):
            j = js.find('\n', i); i = n if j < 0 else j
        elif c in '"`': return None
        else: out.append(c); i += 1
    return ''.join(out)
js_code_ = js_code_of_(js_)
if js_code_ is None:
    bad("src/assets/site.js: a double quote, a backtick or a string left open; the script's text is written with single quotes only, so that these rules can read it")
    js_code_ = re.sub(r'(?m)^\s*//.*$', '', re.sub(r'/\*.*?\*/', '', js_, flags=re.S))
# The one exception (founder's choice of 24 November 2026, "1 for now": the theme choice is carried in links between the site and the Screen, with no cookie). The script may read
# the address's # part once, take a #theme= mark off the address once with history.replaceState, and write the choice after the # of a link to the Screen once (a.hash), and nothing more.
CARRY_ = [r"var\s+carried\s*=\s*window\s*\.\s*location\s*\.\s*hash\s*;",
          r"window\s*\.\s*history\s*\.\s*replaceState\s*\(\s*null\s*,\s*''\s*,\s*window\s*\.\s*location\s*\.\s*pathname\s*\+\s*window\s*\.\s*location\s*\.\s*search\s*\+\s*carried\s*\.\s*slice\s*\(\s*0\s*,\s*at\s*>\s*1\s*\?\s*at\s*-\s*1\s*:\s*0\s*\)\s*\)",
          r"a\s*\.\s*hash\s*=\s*\(\s*h\s*\?\s*h\s*\.\s*slice\s*\(\s*1\s*\)\s*\+\s*'&'\s*:\s*''\s*\)\s*\+\s*'theme='\s*\+\s*\(\s*saved\s*\(\s*\)\s*\|\|\s*'device'\s*\)"]
for c_ in CARRY_:
    if len(re.findall(c_, js_code_)) != 1: bad('src/assets/site.js: the theme carry to the Screen must appear exactly once, as written (founder\'s choice of 24 November 2026)')
    js_code_ = re.sub(c_, ' ', js_code_)
if re.search(r'\bhistory\b|\.\s*hash\s*=(?!=)', js_code_): bad('src/assets/site.js: an address changed outside the one theme carry to the Screen; frame v0.6, section 7')
for pat_, why_ in ((r'\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts|Worker|SharedWorker|serviceWorker|indexedDB|openDatabase)\b', 'a call to the network, a worker or a database'),
                   (r'\bdocument\s*\.\s*cookie\b', 'a cookie'), (r'\b(?:eval|Function)\s*\(', 'code made from text'), (r'\bdocument\s*\.\s*write', 'document.write'),
                   (r'\bsetInterval\b', 'a timer that repeats'), (r'\bsetTimeout\b', 'a timer'), (r'\bimport\b|\brequire\s*\(', 'a library'), (r'https?:|//[A-Za-z]', 'an address'),
                   (r'\binnerHTML\b|\bouterHTML\b|\binsertAdjacentHTML\b|\bcreateContextualFragment\b|\bparseFromString\b|\bsrcdoc\b', 'markup made from text'), (r'\bsessionStorage\b', 'session storage'), (r'\bnavigator\b', 'the navigator object'),
                   (r'\blocation\s*[.=]|\bwindow\s*\.\s*open\b', 'a move to another page'), (r'\bpostMessage\b', 'a message to another window')):
    if re.search(pat_, js_code_): bad(f'src/assets/site.js: {why_}; the site\'s script has no network, cookie, library, timer, address or move to another page (frame v0.6, section 7)')
if re.findall(r"\bKEY\s*=\s*'([^']*)'", js_code_) != ['iks-theme']: bad('src/assets/site.js: the one storage key must be "iks-theme", and the only one')
if len(re.findall(r'localStorage', js_code_)) != len(re.findall(r'window\s*\.\s*localStorage\s*\.\s*(?:getItem|setItem|removeItem)\s*\(\s*KEY\s*[,)]', js_code_)): bad('src/assets/site.js: browser storage is used for something other than the one theme key')
# The words above are a list of what the script may not use, and a list of words lets through what it does not name (run 20, the build check: a picture loaded from the site's own address, a name made from
# text, a second key built from the first). These hold the script to what it does: it makes elements only through its one helper and only as divs and buttons, loads no file and sets no address, makes no
# object but the reveal's observer and looks up no name made from text. What no rule on the text can settle (a name put together from pieces) the look check settles by what the pages do: no cookie, no
# request for a file the site does not hold, no storage but the one key, nothing that moves at rest.
LOADS_ = 'a file or an address loaded or set by the script'
LOADING_ATTRS_ = {'src', 'srcset', 'href', 'action', 'formaction', 'data', 'poster', 'ping', 'background', 'style', 'srcdoc', 'xlink:href'}
js_plain_ = re.sub(r"'(?:[^'\\\n]|\\.)*'", "''", js_code_)   # the code with every string emptied, so that a bracket inside a string is not read as a name
for m_ in re.finditer(r'\bnew\s+([A-Za-z_$][\w$]*)', js_plain_):
    if m_.group(1) != 'IntersectionObserver': bad(f"src/assets/site.js: {LOADS_} (an object made with new {m_.group(1)}; the script makes only the reveal's observer); frame v0.6, section 7")
if re.search(r'\.\s*(?:src|srcset|href|action|formAction|data|poster|ping|srcdoc|cssText)\s*=(?!=)', js_plain_): bad(f"src/assets/site.js: {LOADS_} (an address or a style written to an element); frame v0.6, section 7")
if re.search(r'\burl\s*\(', js_code_): bad(f"src/assets/site.js: {LOADS_} (url(); the style sheet draws, the script does not); frame v0.6, section 7")
GIVEN_ = re.compile(r'class|role|type|id|hidden|open|data-[a-z-]+|aria-[a-z-]+')   # the attributes the script gives, written out
def attr_(name_, what_):
    if name_.lower() in LOADING_ATTRS_: bad(f"src/assets/site.js: {LOADS_} ({what_}); frame v0.6, section 7")
    elif not GIVEN_.fullmatch(name_): bad(f"src/assets/site.js: an attribute the script does not give ({what_}; the script gives class, role, type, id, hidden, open, data- and aria- attributes); frame v0.6, section 7")
for m_ in re.finditer(r"\bsetAttribute\s*\(\s*'([^']*)'", js_code_): attr_(m_.group(1), f'setAttribute of {m_.group(1)}')
if [(a_, b_.strip()) for a_, b_ in re.findall(r"\b(\w+)\s*\.\s*setAttribute\s*\(\s*(?!')([^,)]*)", js_code_)] != [('n', 'k')]: bad(f"src/assets/site.js: {LOADS_} (setAttribute with a name that is not written out, anywhere but in the one helper); frame v0.6, section 7")
for m_ in re.finditer(r"(?<!function )(?<![\w$.])el\s*\(\s*([^,)]*)(,\s*\{([^}]*)\})?", js_code_):
    if m_.group(1).strip() not in ("'div'", "'button'"): bad(f"src/assets/site.js: an element that loads or sends (el({m_.group(1).strip()}); the script makes a div and a button and no other element); frame v0.6, section 7")
    for k_ in re.findall(r"(?:^|,)\s*'?([A-Za-z][\w:-]*)'?\s*:", m_.group(3) or ''): attr_(k_, f'the attribute {k_} given to an element')
if len(re.findall(r'\bcreateElement\w*\s*\(', js_code_)) != 1 or not re.search(r'function\s+el\s*\(\s*tag\s*,\s*attrs\s*,\s*text\s*\)\s*\{\s*var\s+n\s*=\s*document\s*\.\s*createElement\s*\(\s*tag\s*\)', js_code_):
    bad("src/assets/site.js: an element made outside the one helper (el); frame v0.6, section 7")
for m_ in re.finditer(r'\[', js_plain_):   # a name looked up in square brackets is allowed on the script's own lists, by a plain index, and on nothing else
    before_ = js_plain_[:m_.start()].rstrip()
    if not before_ or not (before_[-1] in ")]'$_" or before_[-1].isalnum()) or re.search(r'(?<![\w$.])(?:return|typeof|in|of|case|else|do|new|void|delete|yield|await|throw)$', before_): continue   # an array written out, not a name looked up
    if not (re.search(r'(?<![\w$.])(?:attrs|o|panels|tabs)$', before_) and re.match(r'\[\s*(?:[A-Za-z_]\w*|\d+)\s*\]', js_plain_[m_.start():])):
        bad("src/assets/site.js: a name made from text (a name looked up in square brackets on anything but the script's own lists, such as window or document); frame v0.6, section 7"); break
if re.findall(r'(?<![\w.])(\d{3,})(?![\w.])', js_code_): bad('src/assets/site.js: it gives a duration; the count-up, the only one, came out in December 2026')
css_b_, js_b_ = (PUB / 'assets' / 'site.css').stat().st_size, (PUB / 'assets' / 'site.js').stat().st_size
if css_b_ > 50000: bad(f'assets/site.css is {css_b_} bytes; the limit is 50 KB since the design of December 2026, 40 KB before it (frame v0.6, section 7, "Speed")')
if js_b_ > 30000: bad(f'assets/site.js is {js_b_} bytes; the frame\'s limit is 30 KB (frame v0.6, section 7, "Speed")')
fonts_b_ = sum(f_.stat().st_size for f_ in (PUB / 'assets' / 'fonts').glob('*.woff')); logo_b_ = max(f_.stat().st_size for f_ in (PUB / 'assets').glob('logo*.svg'))
for q in pages:   # a first visit: the page, the style sheet, the script, every font the style sheet names, the largest logo where the page holds one and the icon (hosted documents are not pages)
    rq_ = q.relative_to(PUB).as_posix()
    own_b_ = len(reader_text_(rq_, q.read_text(encoding='utf-8')).encode('utf-8')) + (PUB / 'assets' / 'read.css').stat().st_size if rq_ in READER_OF else q.stat().st_size
    w_ = own_b_ + css_b_ + js_b_ + fonts_b_ + (logo_b_ if '<img ' in q.read_text(encoding='utf-8') else 0) + (PUB / 'favicon.ico').stat().st_size
    if w_ > 350000: bad(f'{q.relative_to(PUB).as_posix()}: a first visit loads up to {w_} bytes; the frame\'s limit is 350 KB (frame v0.6, section 7, "Speed")')

# The repository's own documents, README.md and NOTICE.md (the frame for the repository's files, approved 13 November
# 2026; run 9, the build check, Should fix 6): the byline as the third line, the known gaps and a dated last line; the line on
# AI tools wherever a document names AI tools (Political Neutrality Policy, section 3.19); no address but the contact address,
# no telephone number, nothing hidden from readers and no key in a form services give; the site's word list; tables whose
# rows agree; and the frame's word budgets. LICENSE is Creative Commons' CC0 1.0 legal code, held by its checksum.
DOC_BUDGET = {'README.md': (465, 610), 'NOTICE.md': (365, 365)}   # (own words, all words); the notice's 300 was approved on 18 November 2026 (decision sheet 16, S2 A); the README's 451 since the byline's "In-Kind Standard" counts one word more than the founder's name (18 November 2026, 16:26)
LICENSE_SHA = 'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499'
def doc_words(t):
    t = re.sub(r'`[^`]*`', ' x ', t); t = re.sub(r'https?://\S+', ' x ', t); t = re.sub(r'[|#*>\-]+', ' ', t)   # a file name, a command or a link counts as one word
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'.,:;()/@?!\"]*", t))
MONTHS_ = '(January|February|March|April|May|June|July|August|September|October|November|December)'
# Only rules that test exact forms are kept here (decision sheet 10, A, 13 November 2026). Whether a sentence gives away a
# secret, a private place or name, or a protection that is missing is for the privacy sweep, a full read of every public file
# before each publication (the runbook, section 3).
# A key in the form a service gives it: a GitHub token, a Google API key, a Porkbun key (pk1_ and sk1_: Porkbun's "Getting
# Started with the Porkbun API", read 13 November 2026), or a private key's usual first line, PEM, OpenPGP, PuTTY or SSH2 (runs 13 and 14).
TOKEN_ = (r'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,}|AIza[0-9A-Za-z_-]{35}|[ps]k1_[A-Za-z0-9]{16,})'
          r'|-----BEGIN [A-Z0-9 ]*PRIVATE KEY[A-Z ]*-----|PuTTY-User-Key-File-\d+:|---- BEGIN SSH2 [A-Z ]*PRIVATE KEY ----')
def code_like(t):
    """A code in a form services give: an authenticator's setup key, whole (16 or more of A to Z, or of a to z with a digit
    from 2 to 7) or in groups of four with a digit (runs 12 and 13); a code of three or more groups of 4 to 6 letters and
    digits, mixed, joined by hyphens (runs 10 and 13), or of two groups of five of 0 to 9 and a to f, with both, so that a
    word such as IPv6-only is not one (run 14, C5); or a run of 12 or more letters, digits and the marks ! # $ % ^ & * + = ~,
    with small and capital letters and a digit, so that a password broken by any other mark, such as @ or a dot, is not one
    (run 15, Must fix 3)."""
    return bool(re.search(r'\b[A-Z2-7]{16,}\b', t) or re.search(r'\b(?=[a-z2-7]*[2-7])[a-z2-7]{16,}\b', t)
                or re.search(r'\b(?=[A-Z2-7 ]*[2-7])[A-Z2-7]{4}(?: [A-Z2-7]{4}){3,}\b', t)
                or re.search(r'\b(?=[a-z2-7 ]*[2-7])[a-z2-7]{4}(?: [a-z2-7]{4}){3,}\b', t)
                or re.search(r'\b(?=[0-9a-f-]*[a-f])(?=[0-9a-f-]*\d)[0-9a-f]{5}-[0-9a-f]{5}\b', t)
                or re.search(r'\b(?=[A-Za-z0-9-]*[A-Za-z])(?=[A-Za-z0-9-]*\d)[A-Za-z0-9]{4,6}(?:-[A-Za-z0-9]{4,6}){2,}\b', t)
                or any(re.search(r'[a-z]', w_) and re.search(r'[A-Z]', w_) and re.search(r'\d', w_) for w_ in re.findall(r'[A-Za-z0-9!#$%^&*+=~]{12,}', t)))
def hidden(t):
    """Two forms in which a document can hide words from the readers of its page (runs 12 to 15): HTML, and a link or footnote
    definition, a line that begins, after any marks of a quotation or a list, with a label in brackets and a colon. The check
    reads all of a document for them, code included: telling code from text as GitHub does is where its rules failed in runs
    12 to 14. For HTML it takes any "<" before "!" or "?", which at a line's start can open a comment, a declaration or a
    processing instruction even where an autolink seems to begin (run 15, Must fix 1), and any "<" before a letter or "/"
    outside an autolink, such as <https://example.org>. So these documents use no HTML, no "<" before a letter, even in code,
    and no footnotes. Other forms, such as a link's title, are for the read before each publication (the runbook, section 3)."""
    if re.search(r'<[!?]', t): return 'a "<" before "!" or "?" (code included), which can open a comment that hides words'
    t = re.sub(r'<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*>|<[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
               r'(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*>', ' ', t)   # autolinks
    if re.search(r'<[A-Za-z/]', t): return 'a "<" before a letter or "/" (code included), which the check reads as HTML; these documents use none'
    if re.search(r'(?m)^(?:[ \t]*>|[ \t]*(?:[-*+]|\d{1,9}[.)])(?=[ \t]))*[ \t]*\[(?:[^\]\\]|\\.)+\]:', t):
        return 'a link or footnote definition, which GitHub can hide; these documents use none'
    return ''
for name_, (own_max, all_max) in DOC_BUDGET.items():
    p_ = ROOT / name_
    if not p_.is_file(): bad(f'{name_}: missing'); continue
    t_ = p_.read_text(encoding='utf-8'); lines_ = t_.splitlines()
    if len(lines_) < 3 or lines_[2] != BYLINE or t_.count(BYLINE) != 1: bad(f'{name_}: the byline is not its third line, once, word for word')
    if t_.count('Known gaps: ' + GAPS) != 1: bad(f'{name_}: the known gaps are not there once, word for word')
    if not re.search(r'\nUpdated \d{1,2} ' + MONTHS_ + r' \d{4}\.\s*$', t_): bad(f'{name_}: its last line is not "Updated" and a date')
    if hidden(t_): bad(f'{name_}: {hidden(t_)}')
    if (name_ != 'NOTICE.md' or re.search(AI_NAMED, t_, flags=re.I)) and t_.count(AI_SITE) != 1:
        bad(f'{name_}: the line on AI tools is not there once, word for word (Political Neutrality Policy, section 3.19)')
    if other_addresses(html.unescape(t_)): bad(f'{name_}: an email address other than contact@inkindstandard.org')   # &#64; shows as @ (run 14, P2)
    if re.search(r'\(\d{3}\)\s?\d{3}[-.\s]\d{4}|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b', t_): bad(f'{name_}: something that looks like a telephone number')   # the pages' rule
    if re.search(TOKEN_, t_) or code_like(t_): bad(f'{name_}: something in the form of a password, a code or a key')
    code_free_ = re.sub(r'`[^`]*`', ' ', t_)   # a command such as cp is not a word of the text
    for pat_ in AVOID:   # read without case; the dash counts inside a code span too (run 11, Should fix 3)
        for m_ in re.finditer(pat_, t_ if pat_ == '\u2014' else code_free_, flags=re.I): bad(f'{name_}: "{m_.group(0)}" is on the site\'s word list')
    if '\u2013' in t_: bad(f'{name_}: an en dash')
    for i_ in range(1, len(lines_)):
        if lines_[i_].startswith('|') and lines_[i_ - 1].startswith('|') and lines_[i_].count('|') != lines_[i_ - 1].count('|'): bad(f'{name_}: line {i_ + 1}, a table row with another number of cells than the row before')
    all_ = doc_words(t_); own_ = all_ - (doc_words(WORKS_WHAT) if WORKS_WHAT in t_ else 0)
    if own_ > own_max or all_ > all_max: bad(f'{name_}: {own_} words of its own and {all_} in all; the budget is {own_max} and {all_max}')
    if name_ == 'NOTICE.md':   # each file and folder directly under src/ has its license stated here (run 20, Should fix 3: the icons, the saved words of the Screen and the nonprofit's source text were left out)
        for e_ in sorted((ROOT / 'src').iterdir()):
            if e_.name not in ('__pycache__', 'desktop.ini') and f'src/{e_.name}' not in t_: bad(f'NOTICE.md: src/{e_.name} is not named; each file and folder under src/ needs its license stated here')
# Every file of the repository that the check can read as text, code included, but the hosted release files, which their
# checksums hold (decision sheet 10, A; runs 12 and 13): no email address but the contact address, and no key in a form a
# service gives. A file with no mark of UTF-16 or UTF-32 that holds a zero byte is taken for a font, an icon or another file
# that is not text. The check reads .gitignore for one thing only: that it keeps the released folders' READMEs, notes to this
# project, out of the repository (the runbook, section 5), in the one form readme_kept_out() knows. It then leaves those READMEs
# unread, and reads every other file, whatever .gitignore says: telling what Git leaves out is where its rules failed in runs 14
# to 16.
def readme_kept_out():
    """Why Git might add a released folder's README.md, or '' when it cannot (run 16). The top .gitignore must hold the line
    src/released/**/README.md, or /src/released/**/README.md, as Git reads lines: each ends at a line feed, and a carriage
    return just before it and the spaces after the line are dropped. No carriage return may stand anywhere else, since Git then
    reads the lines on either side as one (run 16, P1); no line may begin with !, which can take a README back in, whatever its
    capitals (run 14, P6; run 16, P2); and no .gitignore may stand below the top folder, since Git reads that too (run 15, P3)."""
    g_ = ROOT / '.gitignore'
    lines_ = [l_[:-1] if l_.endswith(b'\r') else l_ for l_ in (g_.read_bytes() if g_.is_file() else b'').split(b'\n')]
    if any(b'\r' in l_ for l_ in lines_): return 'a carriage return that does not end a line, so Git reads two lines as one'
    lines_ = [l_.rstrip(b' ') for l_ in lines_]
    if any(l_.startswith(b'!') for l_ in lines_): return 'a line that begins with !, which can take a README back in'
    if not {b'src/released/**/README.md', b'/src/released/**/README.md'} & set(lines_): return 'no line src/released/**/README.md'
    below_ = [h_.relative_to(ROOT).as_posix() for h_ in sorted(ROOT.rglob('.gitignore')) if h_ != g_ and '.git' not in h_.relative_to(ROOT).parts]
    return f'{below_[0]}, a .gitignore below the top folder, which Git reads too' if below_ else ''
WHY_ = readme_kept_out()
if WHY_: bad(f'.gitignore: does not keep the released folders\' READMEs out of the repository in the one form the check knows (the runbook, section 5): {WHY_}')
for f_ in sorted(ROOT.rglob('*')):
    rel_ = f_.relative_to(ROOT).as_posix()
    if not f_.is_file() or rel_.startswith(('docs/files/', '.git/')): continue
    if not WHY_ and rel_.startswith('src/released/') and f_.name == 'README.md': continue
    b_ = f_.read_bytes()
    if b_.startswith((b'\xff\xfe\x00\x00', b'\x00\x00\xfe\xff')): t_ = b_.decode('utf-32', errors='replace')
    elif b_.startswith((b'\xff\xfe', b'\xfe\xff')): t_ = b_.decode('utf-16', errors='replace')
    elif b'\x00' in b_: continue
    else: t_ = b_.decode('utf-8', errors='replace')
    if other_addresses(html.unescape(t_)): bad(f'{rel_}: an email address other than contact@inkindstandard.org; the repository is public')
    if re.search(TOKEN_, t_): bad(f'{rel_}: a key in a form a service gives; the repository is public')
if (ROOT / 'README.md').is_file():
    readme_ = (ROOT / 'README.md').read_text(encoding='utf-8')
    if 'contact@inkindstandard.org' not in readme_: bad('README.md: does not give contact@inkindstandard.org for reports')
    if f'"{WORKS_WHAT}"' not in readme_: bad('README.md: the project\'s own words on what it is are not quoted word for word')
if not (ROOT / 'LICENSE').is_file() or hashlib.sha256((ROOT / 'LICENSE').read_bytes()).hexdigest() != LICENSE_SHA:
    bad('LICENSE: missing, or not Creative Commons\' CC0 1.0 legal code byte for byte')
print('pages', len(pages), '· own words (all words)', ', '.join(f'{k.rsplit("/index.html", 1)[0] or k} {v} ({every[k]})' for k, v in counts.items()),
      f'· hosted files {hosted} · lowest text contrast {lowest[7.0]:.2f}, lowest mark contrast {lowest[3.0]:.2f}')
if problems:
    print('PROBLEMS:'); [print(' -', x) for x in problems]; sys.exit(1)
print('PASS')
