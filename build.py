#!/usr/bin/env python3
"""Assembles inkindstandard.org: joins each page's text (src/pages) to the one header and footer
(src/layout.html) and writes plain files to docs/, the folder GitHub Pages publishes from the main branch
(decision sheet 2, E5 A, 12 November 2026; until then the folder was public/). Standard library only.

  python3 build.py            write docs/
  python3 build.py --check    fail if docs/ differs from what this script would write
  python3 build.py --local    write a copy into local/ with links as folder/index.html, for opening from a disk

Needs Python 3.10 or later, and nothing else.
docs/files/ holds the hosted release files. This script never writes or removes them;
checks/check_site.py checks each one against Zenodo's checksum. It also leaves a CNAME file alone,
which GitHub Pages adds to the published folder for a custom domain.
The pages are written to a temporary folder first and put in place only when every page has been made,
so an error in one page leaves docs/ as it was.
"""
import datetime, filecmp, hashlib, html, json, pathlib, re, shutil, sys, tempfile, urllib.parse
import briefs
import lists
import stories
def _stopped(kind, value, tb, _here=str(pathlib.Path(__file__).resolve())):   # the file's path, kept: Python 3.13 removes __file__ before the hook runs
    """When the build refuses or breaks, say why in one plain line, not a traceback (the build check of candidate 4, C4-22)."""
    import traceback, os.path
    frames_ = traceback.extract_tb(tb) if tb else []
    own_ = [f for f in frames_ if str(pathlib.Path(f.filename).resolve()) == _here]   # this file's line, not the library's (run 7, S7)
    where = (own_ or frames_ or [None])[-1]
    print(f'The build stopped{f" at line {where.lineno} of {os.path.basename(where.filename)}" if where else ""}: {kind.__name__}: {value}', file=sys.stderr)
sys.excepthook = _stopped

ROOT = pathlib.Path(__file__).resolve().parent
SRC, PUB = ROOT / 'src', ROOT / 'docs'
PUB_FILES = PUB / 'files'   # the hosted release files, which the reader pages show
SITE = 'https://inkindstandard.org/'
CURRENT = '2026.5'   # the release the pages show as current; a new release changes this line and the words that name it (the runbook)
# Since Release 2026.5 a release has editions, one for each state and kind of project it was deposited by, each in two records of its own. An edition is named everywhere by its
# release and its own key, "2026.5/florida-data-centers": its files are in docs/files/2026.5/florida-data-centers/, its data in src/releases/2026.5/. Release 2026.4 has none and keeps its
# name and every address. The order is the frame's (17 December 2026, section 3): states, then kinds of project, each in alphabetical order, so that no state or kind is put first.
EDITIONED = ['2026.5']   # every release with editions that this site hosts; a new one is added here and stays here, so that the older ones keep their pages when CURRENT moves on


def data_of(*parts):
    """One of the data files under src/."""
    return json.loads(SRC.joinpath(*parts).read_text(encoding='utf-8'))


# Every place and every kind of project the site knows, from files alone (the founder's approval of 18 December 2026): a folder in src/places/ for each place, a file in src/kinds/ for each kind.
# Adding one adds files and changes no code. A place or kind is shown only once the current release holds a set for it. Always in alphabetical order by name.
ALL_PLACES = sorted(((d.name, data_of('places', d.name, 'place.json')) for d in (SRC / 'places').iterdir() if d.is_dir()), key=lambda x: x[1]['name'])
ALL_KINDS = sorted(({'key': f.stem, **data_of('kinds', f.name)} for f in (SRC / 'kinds').glob('*.json') if f.stem != 'documents'), key=lambda k: k['name'])


def lower(name):
    return name[0].lower() + name[1:]


def listed(names, word='and'):
    names = list(names)
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + f' {word} {names[-1]}'


SETS = {}   # each set of documents and the kinds of project it serves: some kinds share one
for k_ in ALL_KINDS: SETS.setdefault(k_['set'], []).append(k_)
ALL_EDITIONS = [(f'{r}/{key}-{s}', p['name'], listed(lower(k['name']) for k in ks)) for r in EDITIONED for key, p in ALL_PLACES for s, ks in SETS.items()
                if (SRC / 'releases' / r / f'{key}-{s}.json').is_file()]
EDITIONS = [x for x in ALL_EDITIONS if x[0].startswith(CURRENT + '/')]   # the current release's
EDITION = {key: (state, kinds) for key, state, kinds in ALL_EDITIONS}
HOSTED = ['2026.4'] + [key for key, _, _ in ALL_EDITIONS]   # every release or edition whose files this site hosts, each with a page and reading pages
REL = r'\d{4}\.\d+(?:/[a-z0-9-]+)?'   # how a release, or an edition of one, is named in a placeholder or an address


def release_name(rel):
    """A release or an edition in words: "Release 2026.4"; "Release 2026.5, Florida: data centers"."""
    return f'Release {rel}' if rel not in EDITION else f'Release {rel.split("/")[0]}, {EDITION[rel][0]}: {EDITION[rel][1]}'


NOTICES = json.loads((SRC / 'notices.json').read_text(encoding='utf-8'))
REVIEW = NOTICES['review']   # who decides the work, in one place
READ_FIXES = {p: [c for c in reversed(NOTICES['reader_corrections']) if p in c['pages']] for q in NOTICES['reader_corrections'] for p in q['pages']}   # a correction shown above a released text, which stays as it was released


def day_words(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def zenodo_list(name):
    """A release's saved Zenodo list, read with the keys the build uses; a list that lacks one stops the build with the file's name, not a bare KeyError (run 20, Note 2)."""
    z = json.loads((SRC / 'releases' / f'{name}.zenodo.json').read_text(encoding='utf-8'))
    ok = (isinstance(z, dict) and 'release' in z and isinstance(z.get('records'), dict) and {'instruments', 'guide'} <= set(z['records'])
          and all(isinstance(r, dict) and {'doi', 'conceptdoi', 'total', 'published', 'files'} <= set(r) and isinstance(r['files'], list)
                  and all(isinstance(f, dict) and {'name', 'size'} <= set(f) for f in r['files']) for r in z['records'].values()))
    if not ok:
        sys.exit(f'src/releases/{name}.zenodo.json: the saved list lacks "release" or "records", or a record in it lacks "doi", "conceptdoi", "total", "published" or "files" with names and sizes; save Zenodo\'s list of the release\'s files there again (the runbook, section 4)')
    return z
# The menu, in the frame's order (frame v0.6, section 4). A page is listed here only once it is live. "@screen" is the Screen's own page,
# at the address in src/screen.json ("Public records" in the menu). The reader links stand above the menu, and the footer has three lists.
NAV = [('about/', 'About us')]   # everything about the project sits behind one link (the layout the founder approved on 18 December 2026); the rest is in the footer and the phone menu. Before it: the approved design of 17 December 2026; the rest of the menu is in the footer and in the phone menu. Before it: frame v0.6, section 4; the whole menu since the founder's request of 18 November 2026, 16:03
READERS = [('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('@screen', 'What a large project could bring, by state'), ('records/', 'Public records'), ('what-your-town-gets/', 'When the machines do the work'), ('after-20-years/', 'What is left after 20 years?'), ('how-it-works/', 'How we work'), ('funders/', 'For funders'), ('governance/', 'Governance'), ('plans/', 'What comes next'), ('press/', 'Press'), ('contact/', 'Contact')]
FOOT = {'The work': [('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('@screen', 'What a large project could bring, by state'), ('records/', 'Public records')],
        'Why we do this': [('what-your-town-gets/', 'When the machines do the work'), ('after-20-years/', 'What is left after 20 years?')],
        'The project': [('how-it-works/', 'How we work'), ('governance/', 'Governance'), ('plans/', 'What comes next'), ('funding/', 'Who pays for the work'), ('updates/', 'Updates and corrections')],
        'This site': [('funders/', 'For funders'), ('press/', 'Press and citation'), ('contact/', 'Contact'), ('privacy/', 'Privacy statement'), ('accessibility/', 'Accessibility statement')]}
KEYS = {'title', 'tab', 'path', 'description', 'updated', 'budget', 'ceiling', 'release', 'nav', 'theirs'}
KEPT = {'files', 'word', 'CNAME'}
# The byline appears once on the site: the first line of the home page's section "Who prepares this work", placed there
# with {{byline}} (decision sheet 2, E2 B, 12 November 2026). Every page's footer carries the status line.
BYLINE = 'Prepared by In-Kind Standard · Citizen-prepared working draft · Not legal advice'   # the project's name in place of the founder's (the Core's sheet CO-6, decision 2, 17 November 2026), brought forward at his word of 18 November 2026, 16:26
STATUS = 'Citizen-prepared working draft · Not legal advice'
FORMATS = {'.txt': 'plain text', '.md': 'Markdown text'}
# The known gaps, in the same words wherever they appear. A page places this notice with {{gaps}}.
GAPS = 'no county or city has adopted the model documents, no lawyer has reviewed them, and there is no organization yet.'
GAPS_NOTICE = f'<p class="notice fixed"><strong>Known gaps:</strong> {GAPS}</p>'


def unbroken(line):
    """The byline or status line with each of its parts in a span, so that where there is room a line ends
    after a dot between parts and not inside "Citizen-prepared". The words are unchanged."""
    parts = line.split(' · ')
    return ' '.join(f'<span class="nb">{html.escape(p)}{" ·" if i < len(parts) - 1 else ""}</span>' for i, p in enumerate(parts))


def screen_words():
    """The title and opening line of the Screen, as given for the link
    (src/screen.json). A page places them with {{screen:title}}, {{screen:opening}} and {{screen:address}}."""
    return json.loads((SRC / 'screen.json').read_text(encoding='utf-8'))


def file_note(release, record, name):
    """The format and size of a hosted file, as the release page shows them: "(Markdown, 33 KB)"."""
    zen = zenodo_list(release)
    size = {f['name']: f['size'] for f in zen['records'][record]['files']}[name]
    return f'({FORMATS[pathlib.PurePosixPath(name).suffix]}, {max(1, round(size / 1000))} KB)'


# Each license in plain words, as the Materials page gives it (the build check of candidate 3, C3-08): the license's own name, then what it lets a reader do.
GLOSS = {'CC0 1.0': 'free to use without credit', 'CC BY 4.0': 'free to use with credit and a note of any changes'}


def doi_link(doi):
    return f'<a class="doi" href="https://doi.org/{html.escape(doi)}">doi:{html.escape(doi).replace("/", "/<wbr>")}</a>'   # a line may break after the slash, never inside the number


def zenodo_read(release):
    """The day the saved copy of Zenodo's list was read, from the list's own note, so that a page says how old the check's reference is (run 19, N4)."""
    zen = zenodo_list(release)
    m = re.search(r'\d{1,2} [A-Z][a-z]+ 20\d\d', zen['read'])
    assert m, f'{release}: the saved Zenodo list gives no day it was read'
    return m.group(0)


def record_doi(release, record, which='doi'):
    """A record's DOI from Zenodo's saved list: its own ('doi'), or the one that always leads to the newest release ('conceptdoi')."""
    zen = zenodo_list(release)
    return doi_link(zen['records'][record][which])


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def published(release):
    """The day a release was published, in words, from Zenodo's saved list: no release date is typed by hand on a page."""
    zen = zenodo_list(release)
    days = {r['published'] for r in zen['records'].values()}
    assert len(days) == 1, f'{release}: its two records have different dates'
    y, m, d = days.pop().split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


ICONS = json.loads((SRC / 'icons.json').read_text(encoding='utf-8'))['icons']
HOME_ICON = {'std': 'STD', 'item': 'ITEM', 'lease': 'LEASE', 'priv': 'PRIV'}
VERDICT = {'Works': 'ok', 'Works with a condition': 'cond', 'Fits provisionally': 'prov', 'Not settled yet': 'prov', 'Not this kind of benefit': 'na',
           'State law does not allow this': 'no'}   # the class of each of the Screen's verdicts; any other verdict stops the build until its class is chosen


def release_json(rel):
    return json.loads((SRC / 'releases' / f'{rel}.json').read_text(encoding='utf-8'))


def earlier_json():
    return json.loads((SRC / 'releases' / 'earlier.json').read_text(encoding='utf-8'))['releases']


def icon(name):
    """A line icon from src/icons.json, drawn for the site; it names a thing and is hidden from a screen reader."""
    return f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'


def mark_inner():
    return (SRC / 'logo.inc').read_text(encoding='utf-8').split('-->\n', 1)[1].strip()


def mark_svg(cls=''):
    """The logo's mark from src/logo.inc: small in the page header, large and faint in a page's head."""
    attr = f' class="{cls}"' if cls else ''
    return f'<svg{attr} viewBox="497 502 1005 995" aria-hidden="true" focusable="false">{mark_inner()}</svg>'


def saved_screen():
    """The Screen's words and counts as saved on the day read (src/screen_saved.json). The home page quotes them, and the check holds every quoted word to them."""
    return json.loads((SRC / 'screen_saved.json').read_text(encoding='utf-8'))


def day_short(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]}'


def versioned(data):
    """The documents of a release that show a version: the release's own list, without its About, start-here, change-log, manifest and license files."""
    return [d for d in data['instruments'] + data['guide'] if d['version']]


def guide_name(rel, kind=None):
    """The file of an edition's Plain Language Guide; where the edition has one for each kind of project, the kind's."""
    want = 'Plain Language Guide' + (kind['guide_suffix'] if kind else '')
    return next(d['files'][0]['file'] for d in release_json(rel)['guide'] if d['name'] == want)


def guide_links(root, index, kind):
    """Every place's full guide for one kind of project."""
    return ' · '.join(f'<a href="{root}files/{k}/guide/{guide_name(k, kind)}">{s}<span class="vh">: {lower(kind["name"])}</span></a>' for k, s in ((set_key(s, kind), s) for s, _ in STATES) if k)


def versions_in(rel):
    """How many documents an edition holds that show a version; a county text and its city edition count once."""
    return len(versioned(release_json(rel)))


def edition_link(root, index, key, text, anchor='', more=''):
    """`more` is for anyone who hears or lists the links without the state's name beside them."""
    return f'<a href="{root}materials/{key}/{index}{anchor}">{html.escape(text)}' + (f'<span class="vh">{html.escape(more)}</span>' if more else '') + '</a>'


def current_day():
    """The day the current release was published: the same for its six editions."""
    days = {published(k) for k, _, _ in EDITIONS}
    assert len(days) == 1, f'Release {CURRENT}: its editions have different dates'
    return days.pop()


def editions_records(root, index):
    """The two records of each edition at Zenodo, each by its own DOI, with its license, from the saved lists."""
    rows = []
    for k, state, name in EDITIONS:
        z = zenodo_list(k)['records']
        rows.append(f'<tr><td>{edition_link(root, index, k, f"{state}: {name}")} <span class="note">{versions_in(k)} documents</span></td>'
                    f'<td class="mono">{doi_link(z["instruments"]["doi"])}</td><td class="mono">{doi_link(z["guide"]["doi"])}</td></tr>')
    lic = {r: {zenodo_list(k)['records'][r]['license'] for k, _, _ in EDITIONS} for r in ('instruments', 'guide')}
    assert all(len(v) == 1 for v in lic.values()), 'the editions\' records do not share their licenses'
    a, b = lic['instruments'].pop(), lic['guide'].pop()
    return ('<div class="scroll wide"><table class="ledger"><thead><tr><th scope="col">Edition</th><th scope="col">Record 1: the instruments</th><th scope="col">Record 2: the guides, questions and tests</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="muted">Record 1 is under {a}, {GLOSS[a]}; Record 2 is under {b}, {GLOSS[b]}. The copies on this site are checked against Zenodo\'s own list, read on {zenodo_read(EDITIONS[0][0])}.</p>')


def item_card(it, page=False):
    """One of the Screen's cards, closed to its section, name, verdict, homes and condition, with what it would do in a fold and how far its model text has got
    under it (decision sheet 15, X2 A and X3 A). On the page What communities could receive (page=True), the fold's title is marked as the Screen's own label,
    the status lines appear only where the card has them, and the card adds the Screen's line "Tried elsewhere?" (frame v0.6, section 6.1)."""
    e = html.escape
    conds = ''.join(f'<p class="cond theirs">{e(x)}</p>' for x in (it['vsub'], it['hnote']) if x)   # the condition and the home note, each on a line of its own, as the record has them (run 19, N1)
    chips = ''.join(f'<span class="chip theirs">{e(c)}</span>' for c in it['chips'])
    meta = [f'<p class="ev theirs">{e(it["evLabel"])} {e(it["evStatus"])}</p><p class="evnote theirs">{e(it["evText"])}</p>'] if it['evStatus'] or not page else []
    if page and it.get('tried'):
        meta.append(f'<p class="evnote theirs">{e(it["tried"])}</p>')
    summary = '<summary class="theirs">What it would do</summary>' if page else '<summary>What it would do</summary>'
    h = 'h4' if page else 'h3'   # on the page, a card's name sits under its group's heading (run 27, Note 10)
    return ('<article class="item" data-reveal>'
            f'<p class="kick theirs">{e(it["sec"])}</p><{h} class="theirs">{e(it["name"])}</{h}>'
            f'<div class="tags"><span class="vd {VERDICT[it["verdict"]]} theirs">{e(it["verdict"])}</span>{chips}</div>'
            f'{conds}'
            f'<details class="more" open data-fold>{summary}<p class="theirs">{e(it["lead"])}</p></details>'
            + (f'<div class="meta">{"".join(meta)}</div>' if meta else '') + '</article>')


def published_iso(release):
    zen = zenodo_list(release)
    days = {r['published'] for r in zen['records'].values()}
    assert len(days) == 1, f'{release}: its two records have different dates'
    return days.pop()


NUMWORD = {1: 'One', 2: 'Two', 3: 'Three', 4: 'Four', 5: 'Five', 6: 'Six', 7: 'Seven', 8: 'Eight', 9: 'Nine'}


PASSING = ('Works', 'Works with a condition', 'Fits provisionally')   # the Screen's labels for an item that passes its test (in its source, "Passes" and "Passes with proviso"); Home's line on its cards says all of them pass


def releases_heading(root, index):
    days = sorted([r['published'] for r in earlier_json()] + [published_iso(EDITIONS[0][0])])
    return f'<h2>{NUMWORD[len(days)]} releases since {MONTHS[int(days[0].split("-")[1]) - 1]}</h2>'


def releases_table(root, index):
    """Every release, newest first. The current one's twelve records are in the table of editions; each earlier one's two DOIs stand here in full, from src/releases/earlier.json."""
    pre = '10.5281/zenodo.'
    rows = []
    for r in earlier_json():
        y, m, d = r['published'].split('-')
        rows.append((r['release'], f'{int(d)} {MONTHS[int(m) - 1]} {y}', r['instruments'], r['guide']))
    for r in rows:
        assert r[2].startswith(pre) and r[3].startswith(pre), r
    body = ''.join(f'<tr><td class="mono">{a}</td><td>{b}</td><td class="mono">{doi_link(c)} · {doi_link(d)}</td></tr>' for a, b, c, d in rows)
    body = f'<tr><td class="mono">{CURRENT}</td><td>{current_day()}</td><td>Twelve records, two for each edition: <a href="#editions">the table above</a></td></tr>' + body
    return ('<div class="scroll"><table class="ledger"><thead><tr><th scope="col">Release</th><th scope="col">Published</th><th scope="col">Record 1 · Record 2</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


# The page What communities could receive (frame v0.6, sections 4 and 6.1; decision sheet 17, T4): the Screen's words as saved by tools/save_screen_words.py
# under the key "page" of src/screen_saved.json, in the Screen's own order. The check holds every quoted word to that copy.
PETAL = 'M62.27 -163.35L0 -320.97L-62.27 -163.35L-8.65 -27.64L0 -46.18L8.65 -27.64Z'   # one petal of the mark, as in the brand kit
STATES = [(p['name'], key) for key, p in ALL_PLACES if any(s == p['name'] for _, s, _ in EDITIONS)]   # the places the current release covers
KINDS = [k for k in ALL_KINDS if any(e.endswith('-' + k['set']) for e, _, _ in EDITIONS)]
PLACE = dict(ALL_PLACES)
CARDS, TILES = 6, 20   # how many places are shown as cards, and then as small tiles; above that, a list by name (the founder's approval of 18 December 2026)
SMALL = ('no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')


def number(n):
    return SMALL[n] if n < len(SMALL) else str(n)


def place_word():
    return 'states' if all(PLACE[k]['type'] == 'state' for _, k in STATES) else 'places'


def in_words(what, how):
    """The sentences that name every place, kind or set, or count them: by name up to six, by number after that. {{places:and}}, {{places:or}}, {{places:n}}, {{places:counted}}, and so on."""
    if what == 'sets' and how == 'documents': return str(documents())
    if what == 'sets':
        return number(len(EDITIONS)) if how == 'n' else number(len(EDITIONS)).capitalize()
    if what == 'samples':
        return f'One sample from each {place_word()[:-1]}, and from each kind of project.' if len(STATES) == len(KINDS) == 3 else f'Three samples. Each release shows the next three {place_word()}, in alphabetical order.'
    if what == 'kinds' and how == 'shared':   # which kinds share a set of documents, and whether they do in every place
        share = [ks for ks in SETS.values() if len(ks) > 1 and all(k in KINDS for k in ks)]
        everywhere = lambda ks: f' in each {place_word()[:-1]}' if all(set_key(s, ks[0]) for s, _ in STATES) else ''
        return ' '.join(f'{ks[0]["name"]} and {listed(lower(k["name"]) for k in ks[1:])} share one set{everywhere(ks)}.' for ks in share)
    if what == 'kinds':
        n, many = len(KINDS), len(KINDS) > CARDS
        if how == 'n': return number(n)
        if how == 'N': return number(n).capitalize()
        if how == 'one-or': return 'a large project' if many else listed((k['one'] for k in KINDS), 'or')
        return f'{n} kinds of project' if many else listed(k['many'] if how == 'many' else lower(k['name']) for k in KINDS)   # {{kinds:many}} in a sentence that says what the documents cover; {{kinds:and}} where the kinds are only named (the Core's note of 18 December 2026)
    if how == 'figure': return str(len(STATES))
    if how in ('one', 'One'): return place_word()[:-1] if how == 'one' else place_word()[:-1].capitalize()
    n, many, word = len(STATES), len(STATES) > CARDS, place_word()
    if how == 'n': return f'{number(n)} {word}'
    if how in ('and', 'or'): return (f'{n} {word}' if how == 'and' else f'any of {n} {word}') if many else listed((s for s, _ in STATES), how)
    return f'{number(n)} {word}' + ('' if many else f': {listed(s for s, _ in STATES)}' if how == 'counted' else f' ({listed(s for s, _ in STATES)})')


def filled(text):
    return re.sub(r'\{\{(places|kinds|sets|samples):([\w-]+)\}\}', lambda m: in_words(m.group(1), m.group(2)), text)


def outline(slug):
    return data_of('places', slug, 'outline.json')


def star(cls, colored=False):
    """The eight petals: each in its own brand color on the home page's opening, in the text color elsewhere. The colors carry no meaning."""
    return f'<svg class="{cls}" viewBox="-325 -325 650 650" aria-hidden="true" focusable="false">' + ''.join(
        f'<path{f""" class="c{i + 1}" """.rstrip() if colored else ""} d="{PETAL}" transform="rotate({i * 45})"/>' for i in range(8)) + '</svg>'


def state_shape(slug, small=False):
    s = outline(slug)
    if small:
        box = ' '.join(str(round(float(n) / TILE_STEP, 1)) for n in s['box'].split())
        return f'<svg class="shape" viewBox="{box}" aria-hidden="true" focusable="false"><path d="{"".join(light(p) for p in s["paths"])}"/></svg>'
    return f'<svg class="shape" viewBox="{s["box"]}" aria-hidden="true" focusable="false"><path d="{"".join(s["paths"])}"/></svg>'


TILE_STEP = 8   # a small tile's map is drawn on a grid of eighths, about a pixel at that size


def light(path):
    """A county's outline for a small tile, on the coarse grid and in short steps from corner to corner. Neighbors share corners, so they still meet. Keeps a page of many places quick to load."""
    out = []
    for ring in re.findall(r'M([^MZ]*)Z', path):
        at = [tuple(round(float(n) / TILE_STEP) for n in c.split(',')) for c in ring.split('L')]
        at = [c for i, c in enumerate(at) if i == 0 or c != at[i - 1]]
        if at[-1] == at[0]: at = at[:-1]
        if len(at) > 2: out.append(f'M{at[0][0]},{at[0][1]}l' + ' '.join(f'{x - a},{y - c}' for (a, c), (x, y) in zip(at, at[1:])).replace(' -', '-').replace(',-', '-') + 'z')
    return ''.join(out)


def set_key(state, kind):
    """The set a place has for a kind of project, or nothing where it has none yet."""
    key = next(k for s, k in STATES if s == state)
    return next((e for e, s, _ in EDITIONS if s == state and e == f'{CURRENT}/{key}-{kind["set"]}'), None)


def kinds_in(state):
    return [k for k in KINDS if set_key(state, k)]


def part_of(kind):
    return '#' + kind['part'] if kind['part'] else ''


def set_link(root, index, state, kind, text=None):
    """A link to one place's set for one kind of project. Kinds that share a set are each at their own heading."""
    more = f', {state}' if not text else f': {kind["name"]}, {state}'
    return f'<a href="{root}materials/{set_key(state, kind)}/{index}{part_of(kind)}">{text or kind["name"]}<span class="vh">{more}</span></a>'


def place_list(root, index):
    return '<ul class="names">' + ''.join(f'<li><a href="{root}could-receive/{slug}/{index}">{state}</a></li>' for state, slug in STATES) + '</ul>'


def place_tiles(root, index, say):
    return '<div class="g3 tiles">' + '\n'.join(
        f'<a class="pane tile" href="{root}could-receive/{slug}/{index}">{state_shape(slug, small=True)}<b>{state}</b><span>{say(state)}</span></a>' for state, slug in STATES) + '</div>'


def count_of_kinds(state):
    n = len(kinds_in(state))
    return f'{n} kind{"" if n == 1 else "s"} of project'


def state_cards(root, index):
    """Every place at one size, in alphabetical order: cards up to six, small tiles up to twenty, then a list by name."""
    if len(STATES) > TILES: return place_list(root, index)
    if len(STATES) > CARDS or len(KINDS) > CARDS: return place_tiles(root, index, count_of_kinds)
    return f'<div class="g3{" by2" if len(STATES) == 4 else ""}">' + '\n'.join(
        f'<div class="pane">{state_shape(slug)}<h3>{state}</h3>' + ''.join(set_link(root, index, state, k) for k in kinds_in(state))
        + f'<a class="last" href="{root}could-receive/{slug}/{index}">What a community could receive<span class="vh"> in {state}</span></a></div>' for state, slug in STATES) + '</div>'


def state_doors(root, index, word):
    if len(STATES) > TILES: return place_list(root, index)
    if len(STATES) > CARDS: return place_tiles(root, index, lambda s: word)
    return f'<div class="g3{" by2" if len(STATES) == 4 else ""} doors">' + '\n'.join(
        f'<a class="pane" href="{root}could-receive/{slug}/{index}">{state_shape(slug)}<b>{state}</b><span>{word}</span></a>' for state, slug in STATES) + '</div>'


def state_guides(root, index):
    """Every place at one size, as on the other pages, each opening its own page on the Screen."""
    cards = state_doors(root, index, 'Open the guide')
    for _, slug in STATES: cards = cards.replace(f'href="{root}could-receive/{slug}/{index}"', f'href="{screen_words()["address"]}{slug}/"')
    assert 'could-receive/' not in cards
    return cards


def plan_cards(root, index):
    """What is published, what is next and the whole plan, side by side (the founder, 22 December 2026). Counts and names come from what is published and src/next.json."""
    d = data_of('next.json'); low = lambda x: x[0].lower() + x[1:]
    and_ = lambda x: listed(x) if not any(' and ' in y for y in x) else ', '.join(x[:-1]) + ', and ' + x[-1]
    cards = [('So far', f'{len(STATES)} states, {len(KINDS)} kinds of project', f'Model documents for {listed(s for s, _ in STATES)}, for {listed(low(k["name"]) for k in KINDS)}.'),
             ('Next', 'More states, then more kinds', f'First in line: {and_(d["places"])}, then others. New kinds after that: {and_([low(k["name"]) for k in d["kinds"]])}. Before that, for the published states: updated and shorter documents, free starter pages, and more public records.'),
             ('The whole plan', f'Every state, {d["all_kinds"]} kinds of project', 'Also the District of Columbia and the five inhabited U.S. territories. Free designs and step-by-step kits, such as small homes and repair shops. More model terms for benefits that last, such as land held for homes.')]
    return '<ul class="g3 share">' + '\n'.join(f'<li><em>{a}</em><h3>{b}</h3><p>{c}</p></li>' for a, b, c in cards) + '</ul>'


def cost_cards(root, index):
    """One cost for each kind of project, from the kind's own file. Each figure stands with its source on What is left after 20 years."""
    return '<ul class="g3 share">' + '\n'.join(f'<li>{kind_icon(k)}<em>{k["name"]}</em><h3>{k["cost"]["name"]}</h3><p>{k["cost"]["line"]}</p></li>' for k in KINDS if k.get('cost')) + '</ul>'


def share_cards(root, index):
    """One example for each kind of project, from the kind's own file. The model text for each is in every place's set (the note to the Core of 17 December 2026)."""
    return '<ul class="g3 share">' + '\n'.join(f'<li>{kind_icon(k)}<em>{k["name"]}</em><h3>{k["share"]["name"]}</h3><p>{k["share"]["line"]}</p></li>' for k in KINDS if k.get('share')) + '</ul>'


def kind_icon(kind):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">{kind["icon"]}</svg>'


PLACES = [('STD', 'Standards', 'Rules every project must meet, in the county\'s or city\'s own code. Never traded for anything.'), ('ITEM', 'Fee or agreement', 'Pays for an impact that the county\'s own study measures.'),
          ('LEASE', 'Public land lease', 'Full cash rent first. Some rent in kind can come on top.'), ('PRIV', 'Private agreement', 'Between a developer and a community group. The county is not a party.')]


def places(root, index):
    return '<ul class="places">' + '\n'.join(f'<li><span>{icon(k)}</span><h3>{a}</h3><p>{b}</p></li>' for k, a, b in PLACES) + '</ul>'


def samples(root, index):
    """Three passages of the model documents (src/samples.json), cut from the hosted files word for word. Each release takes the next three places in alphabetical order."""
    out = []
    for title, file, head, first, last in ((s['title'], s['file'], s['heading'], s['first'], s['last']) for s in data_of('samples.json')):
        t = (PUB_FILES / CURRENT / file).read_text(encoding='utf-8')
        assert t.count(first) == 1, f'{file}: the sample\'s first words are there {t.count(first)} times'
        i = t.index(first); j = t.index(last, i) + len(last)
        assert j - i < 900, f'{file}: the sample runs {j - i} characters'
        words = re.sub(r'(\[[^\]]*\])', r'<mark>\1</mark>', html.escape(' '.join(t[i:j].split()), quote=False))
        out.append(f'<div class="sheet"><h3>{title}</h3><p><b>{head}</b> <span>{words}</span></p></div>')
    return '<div class="g3">' + '\n'.join(out) + '</div>'


def pick_table(root, index):
    """Places by kinds of project, each cell a link; a place with no set for a kind says so. Past six of either, the places alone: each place's page lists its kinds."""
    if max(len(STATES), len(KINDS)) > CARDS: return state_cards(root, index)
    def cell(state, kind):
        key = set_key(state, kind)
        if not key: return '<td>Not yet</td>'
        shared = len(SETS[kind['set']])
        return f'<td>{set_link(root, index, state, kind)}<span>{versions_in(key)} documents{"" if shared == 1 else ", one set for both" if shared == 2 else f", one set for {number(shared)} kinds"}</span></td>'
    return (f'<table class="pick"><thead><tr><th scope="col">{place_word()[:-1].capitalize()}</th>' + ''.join(f'<th scope="col">{k["name"]}</th>' for k in KINDS) + '</tr></thead><tbody>'
            + '\n'.join(f'<tr><th scope="row">{state_shape(slug)}{state}</th>' + ''.join(cell(state, k) for k in KINDS) + '</tr>' for state, slug in STATES) + '</tbody></table>')


def set_table(root, index):
    """What each set holds, by kind of project (src/kinds/). Stops if a set's own list does not hold what the table says it holds, or holds what the table says it does not."""
    docs = data_of('kinds', 'documents.json')
    for key, state, _ in EDITIONS:
        have = ' | '.join(d['name'] for d in versioned(release_json(key)))
        served = next(ks for s, ks in SETS.items() if key.endswith('-' + s))
        for d in docs:
            want = any(d['name'] in k['documents'] for k in served)
            assert (d['word'] in have) == want, f'{key}: the table of what is in each set says {d["name"]!r} is {"in" if want else "not in"} it'
    if len(KINDS) > CARDS: sys.exit(f'{len(KINDS)} kinds of project: the table of what is in each set holds {CARDS}; draw its next form first (Plans/Any_Place_2026-12-18)')
    yes = star('yes') + '<span class="vh">Yes</span>'
    rows = ''.join(f'<tr><th scope="row">{d["name"].replace("Development", "Develop&shy;ment")}<span>{d["line"]}</span></th>' + ''.join(f'<td>{yes if d["name"] in k["documents"] else "None"}</td>' for k in KINDS) + '</tr>' for d in docs)
    return ('<table class="inset"><thead><tr><th scope="col">Document</th>' + ''.join(f'<th scope="col">{k["name"].replace("Automated manufacturing", "Auto&shy;mated manu&shy;facturing")}</th>' for k in KINDS)
            + f'</tr></thead><tbody>{rows}</tbody></table>')


def releases_list(root, index):
    days = [(CURRENT, current_day())] + [(r['release'], f'{day_short(r["published"])} {r["published"][:4]}') for r in sorted(earlier_json(), key=lambda r: r['published'], reverse=True)]
    return '<dl class="rels">' + ''.join(f'<dt>{a}</dt><dd>{b}</dd>' for a, b in days) + '</dl>'


def documents():
    """How many documents the current release holds: a county's text and its city edition count once."""
    return sum(versions_in(k) for k, _, _ in EDITIONS)


def big_numbers(root, index):
    """The same for every state and kind: what exists, in four figures, each with its source."""
    n = sum(versions_in(k) for k, _, _ in EDITIONS)
    figs = [(n, f'documents in Release {CURRENT}, published {current_day()}', f'materials/{index}'), (len(STATES), in_words('places', 'counted').split(' ', 1)[1], f'materials/{index}'),
            (len(KINDS), 'kinds of project so far' + ('' if len(KINDS) > CARDS else ': ' + in_words('kinds', 'and')), f'materials/{index}'), (0, 'gifts, grants or fees received so far', f'funding/{index}')]
    return '<ul class="big">' + ''.join(f'<li><b>{n}</b><a href="{root}{h}">{t}</a></li>' for n, t, h in figs) + '</ul>'


def kind_cards(root, index, state):
    """One place's sets, a card for each kind of project it has one for. Past six kinds, small cards; past twenty, a list."""
    mine = kinds_in(state)
    if len(mine) > TILES: return '<ul class="names">' + ''.join(f'<li>{set_link(root, index, state, k)}</li>' for k in mine) + '</ul>'
    def line(kind):
        n = versions_in(set_key(state, kind))
        others = [lower(k['name']) for k in SETS[kind['set']] if k is not kind]
        return f'{kind["holds_in_words"]}, in a set of {n} documents{f" shared with {listed(others)}" if others else ""}.'
    small = len(mine) > CARDS
    return f'<ul class="g3 kinds{" small" if small else ""}">' + '\n'.join(f'<li>{kind_icon(k)}<h3>{k["name"]}</h3>' + ('' if small else f'<p>{line(k)}</p>') + f'{set_link(root, index, state, k, "Open the set")}</li>' for k in mine) + '</ul>'


def next_in_line(root, index):
    """The next few places and kinds of project (src/next.json). The build stops when one of them is already published, so the list is changed as each set goes out."""
    d = data_of('next.json'); e = html.escape
    gone = {p['name'] for _, p in ALL_PLACES} & set(d['places']) | {k['name'] for k in ALL_KINDS} & {k['name'] for k in d['kinds']}
    assert not gone, f'src/next.json: already published, so no longer next: {sorted(gone)}'
    assert d['places'] == sorted(d['places']) and [k['name'] for k in d['kinds']] == sorted(k['name'] for k in d['kinds']), 'src/next.json: not in alphabetical order'
    return ('<div class="grid-2">\n<div class="card">\n<h3>States</h3>\n<ul class="rows">' + ''.join(f'<li>{e(p)}</li>' for p in d['places']) + '</ul>\n</div>\n'
            '<div class="card">\n<h3>Kinds of project</h3>\n<ul class="rows">' + ''.join(f'<li>{e(k["name"])}<p>{e(k["line"])}</p></li>' for k in d['kinds']) + '</ul>\n</div>\n</div>')


def kind_rows(root, index):
    """Where the work stands: a row for each kind of project with published model documents."""
    return '\n'.join(f'<tr><td><span class="pill p-pub">Published</span></td><td><span class="what"><a href="{root}materials/{index}">Model documents for {lower(k["name"])}</a></span>'
                     f'<span class="note">{in_words("places", "and")} · Release {CURRENT}</span></td><td>{current_day()}</td></tr>' for k in KINDS)


def guide_kinds(root, index):
    """The guide's card for each kind of project, from the kind's own file."""
    return '\n'.join('<div class="card">\n<span class="pill p-pub">Published</span>\n' + f'<h3>{k["name"]}</h3>\n' + ''.join(f'<p class="muted">{x}</p>\n' for x in k['guide'])
                     + f'<p class="small">Full guides: {guide_links(root, index, k)}</p>\n</div>' for k in KINDS)


def explainers(root, index):
    """Every explainer for residents, by kind of project and place; a kind that has none says so."""
    def of(k):
        found = [(s, set_key(s, k), n) for s, _ in STATES if set_key(s, k) for (r, n), (doc, _, _) in reader_docs(set_key(s, k)).items() if r == 'guide' and doc.startswith('Explainer for Residents') and doc.endswith(k['guide_suffix'] or 'Residents')]
        return ' · '.join(f'<a href="{root}{reader_path(key, "guide", n)}{index}">{s}<span class="vh">: {lower(k["name"])}</span></a>' for s, key, n in found) or 'None yet.'
    return '<ul class="list">\n' + '\n'.join(f'<li><strong>{k["name"]}:</strong> {of(k)}</li>' for k in KINDS) + '\n</ul>'


def limits(root, index, slug):
    """What the law does not let a place's local governments do: the same questions for every place (limit_questions.json), each with the place's own answer. tools/law_open.py checks each against its Open Legal Questions."""
    asks = data_of('places', 'limit_questions.json'); said = PLACE[slug]['limits']; e = html.escape
    assert len(asks) == len(said), f'src/places/{slug}: {len(said)} limits for {len(asks)} questions'
    return ('<div class="scroll">\n<table class="ledger">\n<thead><tr><th scope="col">Question</th><th scope="col">Answer</th></tr></thead>\n<tbody>\n'
            + '\n'.join(f'<tr><td class="what">{e(q, quote=False)}</td><td><b>{e(a["answer"], quote=False)}</b> {e(a["why"], quote=False)}'.rstrip() + '</td></tr>' for q, a in zip(asks, said)) + '\n</tbody>\n</table>\n</div>')


def guide_states(root, index):
    """Where the places differ: a column for each, or, past three, a row for each under its question."""
    asks = data_of('places', 'guide_questions.json'); get = lambda slug, i: PLACE[slug]['guide_answers'][i]
    if len(STATES) <= 3:
        return ('<table class="ledger">\n<thead><tr><th scope="col">Question</th>' + ''.join(f'<th scope="col">{s}</th>' for s, _ in STATES) + '</tr></thead>\n<tbody>\n'
                + '\n'.join(f'<tr><td class="what">{q}</td>' + ''.join(f'<td>{get(slug, i)}</td>' for _, slug in STATES) + '</tr>' for i, q in enumerate(asks)) + '\n</tbody>\n</table>')
    return ('<table class="ledger">\n<thead><tr><th scope="col">Question</th><th scope="col">Place</th><th scope="col">Answer</th></tr></thead>\n<tbody>\n'
            + '\n'.join(f'<tr><td class="what">{q}</td><td>{s}</td><td>{get(slug, i)}</td></tr>' for i, q in enumerate(asks) for s, slug in STATES) + '\n</tbody>\n</table>')


def kind_head(key):
    k = next(x for x in ALL_KINDS if x['key'] == key)
    return f'<h3 class="kind-h">{kind_icon(k)}{k["name"]}</h3>'


def item_lists(root, index, slug):
    """The short list of every kind of project a place has a set for, each in the same parts, in alphabetical order (lists.py)."""
    return '\n'.join(x for x in (lists.short(slug, k['key'], PLACE[slug]['name'], kind_head(k['key'])) for k in kinds_in(PLACE[slug]['name'])) if x)


STATUS_NAMES = [('paused', 'Paused'), ('ban', 'Bans data centers'), ('pending', 'Action pending'), ('none', 'No pause or ban found')]   # the counties looked up; any other county is drawn plain and not counted


def county_map(root, index, slug):
    """Each county of a place by its status on one kind of project, as of the day its file gives (county_status.json): told apart by pattern as well as color."""
    d = outline(slug); st = data_of('places', slug, 'county_status.json'); paths = d['paths']; name = PLACE[slug]['name']; kind = next(lower(k['name']) for k in ALL_KINDS if k['key'] == st['kind'])
    assert len(paths) == len(st['counties']), f'src/places/{slug}: {len(paths)} outlines and {len(st["counties"])} counties'
    assert {s for _, s in st['counties']} <= {k for k, _ in STATUS_NAMES} | {'unchecked'}, f'src/places/{slug}/county_status.json: a status this page does not know'
    by = {k: [p for p, (_, s) in zip(paths, st['counties']) if s == k] for k, _ in STATUS_NAMES + [('unchecked', '')]}
    looked = sum(len(by[k]) for k, _ in STATUS_NAMES)
    pats = ('<defs><pattern id="pt-paused" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V8" stroke-width="2"/></pattern>'
            '<pattern id="pt-pending" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3.5" cy="3.5" r="1.3"/></pattern>'
            '<pattern id="pt-ban" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M0 0L8 8M8 0L0 8" stroke-width="1.4"/></pattern>'
            '</defs>')
    over = lambda k, shape: '' if k == 'none' else shape.replace('/>', f' fill="url(#pt-{k})"/>')
    body = ''.join(f'<path class="s-{k}" d="{"".join(by[k])}"/>' + over(k, f'<path d="{"".join(by[k])}"/>') for k, _ in STATUS_NAMES + [('unchecked', '')])
    box = '<rect width="26" height="26"/>'
    legend = '<ul class="legend">' + ''.join(f'<li><svg viewBox="0 0 26 26" aria-hidden="true" focusable="false">{box.replace("<rect", f"""<rect class="s-{k}" """.rstrip())}{over(k, box)}</svg><b>{len(by[k])}</b> {t}</li>' for k, t in STATUS_NAMES) + '</ul>'
    return (f'<div><h2>What each {name} county has done on {kind}</h2><p>{st.get("areas", "Unincorporated areas only.")} County status as of {st["status_as_of"]}.</p><p class="looked">{f"All {looked} counties" if looked == len(paths) else f"{looked} of {name}\'s {len(paths)} counties"} looked up, from county records and news reports.</p>{legend}'
            f'<p><a href="{screen_words()["address"]}">Look up a county</a></p></div>'
            f'<div><svg class="flmap" viewBox="{d["box"]}" role="img" aria-label="Map of {name}\'s {len(paths)} counties; the {looked} looked up are colored by status, and the counts are in the list beside it.">{pats}{body}</svg>'
            + ('' if looked == len(paths) else '<p class="small muted">Colored counties are the ones looked up.</p>') + '</div>'
            + '<div class="by-status">' + ''.join(f'<p><b>{t}:</b> {listed(sorted(c.removesuffix(" County") for c, s in st["counties"] if s == k))}.</p>' for k, t in STATUS_NAMES if by[k]) + '</div>')


def usa(root, index):
    """The map of the states on the home page: the places covered and the next three."""
    return (SRC / 'usa.inc').read_text(encoding='utf-8').split('-->\n', 1)[1].strip()


# The pages that say what the model documents cover today and do not themselves say what comes next; each ends with the same band (the founder, 22 December 2026).
AHEAD = {'about/', 'after-20-years/', 'could-receive/', 'guide/', 'how-it-works/', 'materials/', 'press/', 'records/', 'what-your-town-gets/'}   # and every page under could-receive/


def to_go(root, index):
    """How far the work has come and how far it goes: states and kinds of project side by side, at the same size (the founder, 22 December 2026). The counts come from what is published, src/next.json and the
    plan's 18 kinds of project (decision sheet step 122, N3); only the next three of each are named, since the order after them may change."""
    d = data_of('next.json'); n, k = len(STATES), len(KINDS); e = html.escape
    and_ = lambda x: listed(x) if not any(' and ' in y for y in x) else ', '.join(x[:-1]) + ', and ' + x[-1]
    cap = lambda s: s[0].upper() + s[1:]
    tiles = ''.join(f'<li class="k{(i - 1) % 3 + 1}"><svg viewBox="0 0 24 24" aria-hidden="true">{x["icon"]}</svg>{e(x["name"])}</li>' for i, x in enumerate(KINDS, 1)) \
        + ''.join(f'<li class="k-next">{e(x["name"])}</li>' for x in d['kinds']) + '</ul>' + '<span></span>' * (d['all_kinds'] - k - len(d['kinds']))
    return (f'<div class="to-go">\n<div>\n<h2>{n} states down. {50 - n} to go.</h2>\n{usa(root, index)}\n<p>{listed(s for s, _ in STATES)} so far. Next in line: {and_(d["places"])}. The plan also covers the District of Columbia and the five inhabited U.S. territories.</p>\n</div>\n'
            f'<div>\n<h2>{k} kinds of project down. {d["all_kinds"] - k} to go.</h2>\n<div class="kinds-all"><ul>{tiles}</div>\n<p>{cap(listed(lower(x["name"]) for x in KINDS))} so far. Next in line: {and_([lower(x["name"]) for x in d["kinds"]])}.</p>\n</div>\n</div>\n'
            f'<p class="to-go-end">Each set waits until the state\'s law has been read at the source and the checks are done, so no date is set. <a href="{root}plans/{index}">What comes next, and what it waits on</a></p>')


def ahead(root, index):
    return f'<section class="ahead">\n{to_go(root, index)}\n</section>'


def not_here(root, index):
    """Beside each place where a visitor picks a state or a kind of project."""
    return f'<p class="not-here">Your {place_word()[:-1]} or kind of project isn\'t here yet? <a href="{root}plans/{index}">See what comes next</a>.</p>'

MAKERS = {'state-guides': state_guides, 'to-go': to_go, 'not-here': not_here, 'picker': lambda r, i: briefs.picker(STATES), 'star': lambda r, i: star('petals'), 'star8': lambda r, i: star('petals', colored=True), 'state-cards': state_cards, 'state-lists': lambda r, i: state_doors(r, i, 'See the list'),
          'share-cards': share_cards, 'cost-cards': cost_cards, 'plan-cards': plan_cards, 'places': places, 'samples': samples, 'pick-table': pick_table, 'set-table': set_table,
          'releases-list': releases_list, 'big-numbers': big_numbers, 'kind-rows': kind_rows, 'next': next_in_line, 'guide-kinds': guide_kinds, 'explainers': explainers, 'guide-states': guide_states,
          'editions-records': editions_records, 'releases': releases_table,
          'releases-heading': releases_heading}
# What a place's page is made of; each takes the place's key.
PLACE_MAKERS = {'limits': limits, 'items': item_lists, 'shape': lambda r, i, k: state_shape(k), 'kinds': lambda r, i, k: kind_cards(r, i, PLACE[k]['name']), 'map': county_map}


def link_href(target, root, index):
    return screen_words()['address'] if target == '@screen' else f'{root}{target}{index}'


def current_attrs(target, path):
    if target.startswith('@'): return ''
    if target == path: return ' class="on" aria-current="page"'
    if path.startswith(target): return ' class="on" aria-current="true"'
    return ''


def foot_lists(root, index):
    out = []
    for head, links in FOOT.items():
        out.append(f'<div><p class="fh">{html.escape(head)}</p><ul>' + ''.join(f'<li><a href="{link_href(t, root, index)}">{html.escape(l)}</a></li>' for t, l in links) + '</ul></div>')
    return '\n'.join(out)


def read_page(p):
    text = p.read_text(encoding='utf-8')
    assert text.startswith('---\n'), f'{p.name}: no heading block'
    head, body = text[4:].split('\n---\n', 1)
    meta = {}
    for line in head.splitlines():
        k, _, v = line.partition(':')
        assert k in KEYS, f'{p.name}: unknown key {k!r}'
        meta[k] = v.strip()
    for k in ('title', 'path', 'description', 'updated', 'budget'):
        assert k in meta, f'{p.name}: missing {k}'
    return meta, body.strip()


ORDER = '2-the-instruments-in-the-order-a-county-would-use-them'   # the section of every set's Plain Language Guide that gives the steps


def release_blocks(rel, root):
    """The parts of a release page that come from the release's own files (src/releases/<release>.json)."""
    data = json.loads((SRC / 'releases' / f'{rel}.json').read_text(encoding='utf-8'))
    zen = zenodo_list(rel)
    size = {(k, f['name']): f['size'] for k, r in zen['records'].items() for f in r['files']}
    e = html.escape

    def link(record, name, text, doc):
        # The document's name is added for anyone who hears or lists the links without the heading above them.
        fmt = FORMATS[pathlib.PurePosixPath(name).suffix]
        kb = max(1, round(size[(record, name)] / 1000))
        return (f'<a href="{root}files/{rel}/{record}/{e(name)}">{e(text)}<span class="vh">: {e(doc)}</span></a> '
                f'<span class="meta">({fmt}, {kb} KB)</span>' + (f' · <a href="{root}{e(word)}">Word copy<span class="vh">: {e(doc)}, {e(text[0].lower() + text[1:])}</span></a>' if (word := word_copy(rel, record, name)) else ''))

    items_of = data['instruments'] + data['guide']; noted = []

    def docs(items, record):
        if not items: return ''
        out = ['<ul class="rdocs theirs">']
        for d in items:
            r = d.get('record', record)
            v = d['version']
            ver = f' <span class="ver">{"" if v.startswith("Release") else "version "}{e(v)}</span>' if v else ''
            # Where a set keeps a clean and an annotated copy of a text, the card names its county and city texts as every other set's does, and the annotated copies are listed together at the end of the page.
            split = rel in EDITION and any('_annotated.' in f['file'] for f in d['files'])
            if split: noted.extend((r, f, d) for f in d['files'] if '_annotated.' in f['file'])
            copies = ''.join(f'<li>{link(r, f["file"], re.sub(r"^Clean copy$", "Open the file", f["label"]).removesuffix(", clean copy") if split else f["label"], f.get("name", d["name"]))}</li>' for f in d['files'] if not split or '_annotated.' not in f['file'])
            about = f'<p>{e(d["about"])}</p>' if d['about'] else ''
            if re.match(r'The same\b', d['about']) or 'for the same readers' in d['about']:   # it leans on the logistics document's description, which its source lists first: both are shown, in that order
                first = [x for x in items_of if x['name'] == d['name'].replace('Automated Manufacturing', 'Logistics') and x is not d]
                assert len(first) == 1, f'{rel}: {d["name"]}: no logistics document to take the first description from'
                about = f'<p>{e(first[0]["name"])}: {e(first[0]["about"])}</p><p>{e(d["name"])}: {e(d["about"])}</p>'
            out.append(f'<li class="rdoc"><h3>{e(d["name"])}{ver}</h3>{about}<ul class="copies">{copies}</ul></li>')
        return '\n'.join(out + ['</ul>'])

    # A list of cards, not a table: at phone width a four-column table was cut off (found 11 Nov 2026).
    recs = ['<ul class="rdocs theirs">']
    for r in data['records']:
        notes = ''.join(f'<p>{e(n["text"])}</p>' for n in r['notes'])
        if r['credit']:   # the data center project's line on credit, linked to the record's license file
            c = r['credit']
            lead = c['text'][:-len(c['link'])]
            notes += f'<p>{e(lead)}<a href="{root}files/{rel}/{r["key"]}/{e(c["file"])}">{e(c["link"])}</a>.</p>'
        recs.append(f'<li class="rdoc"><h3>{e(r["label"])}</h3><p class="meta">License: {e(r["license"])}</p><p>{e(r["contents"])}</p>'
                    f'{notes}'
                    f'<p class="tocite">To cite: <a class="doi" href="https://doi.org/{e(r["doi"])}">doi:{e(r["doi"]).replace("/", "/<wbr>")}</a></p></li>')
    records = '\n'.join(recs + ['</ul>'])
    def step(b):
        if 'quote' in b: return f'<a href="{root}files/{rel}/{b["record"]}/{e(b["file"])}">{e(b["name"])}</a>: {e(b["quote"])}'
        return re.sub(r'\{(\d)\}', lambda m: (lambda f: f'<a href="{root}files/{rel}/{f["record"]}/{e(f["file"])}">{e(f["name"])}</a>')(b['files'][int(m.group(1))]), e(b['text']))
    begin = '\n'.join(['<ol class="theirs">'] + [f'<li>{step(b)}</li>' for b in data['begin']] + ['</ol>'])
    kinds = {}   # an edition for two kinds of project lists its documents by kind, each kind's two records in turn
    for kind in [k['part'] for k in ALL_KINDS if k['part']] + ['both']:
        kinds[f'kind_{kind}'] = '\n'.join(f'<p class="eyebrow">{RECORD_NAME[r]}</p>\n' + docs([d for d in data[r] if d.get('kind') == kind], r)
                                          for r in ('instruments', 'guide') if any(d.get('kind') == kind for d in data[r]))
    lists = {k: docs(data[k], 'guide' if k == 'guide' else 'instruments') for k in ('instruments', 'guide', 'shared')}
    if noted:
        seen = list({f['file']: (r, f, d) for r, f, d in noted}.values())
        lists['shared'] += ('\n<details class="full" open data-fold>\n<summary>Annotated copies</summary>\n<p class="read">The same texts with the drafters\' notes in place. Only this set has them as separate files.</p>\n<ul class="copies theirs">'
                            + ''.join(f'<li>{link(r, f["file"], d["name"] + ((": " + f["label"].removesuffix(", annotated copy").lower()) if "," in f["label"] else ""), "annotated copy")}</li>' for r, f, d in seen) + '</ul>\n</details>')
    guides = [(d, f) for d in data['guide'] if d['name'].startswith('Plain Language Guide') for f in d['files']]
    order = listed(f'<a href="{root}files/{rel}/guide/{e(f["file"])}#{ORDER}">{e(d["name"])}</a>' for d, f in guides)
    fixes = NOTICES['corrections'].get(rel, {})
    return {**kinds, 'corrections': '\n'.join(f'<p class="notice theirs">{e(fixes[k], quote=False)}</p>' for k in ('instruments', 'guide') if k in fixes),
            'records': records, 'begin': begin, 'instruments': lists['instruments'],
            'guide': lists['guide'], 'shared': lists['shared'], 'order': order,
            # The release's sentence begins "Known gaps:"; the label says whose they are, and the rest is word for word.
            'gaps': f'<p class="notice"><strong>The release\'s own known gaps:</strong> <span class="theirs">{e(data["gaps"].removeprefix("Known gaps: "))}</span></p>'}


# Reader pages (the founder's request of 24 November 2026: "nothing should send the visitor to an unformatted Markdown page").
# Each hosted .md or .txt file of a release gets a page of its own at read/<release>/<record>/<name>/, which shows the file's text,
# word for word, as headings, paragraphs, lists and tables, with a list of contents and a button to download the file as released.
# The file itself is unchanged; every link the site makes to it goes to its page instead (see reader_links), except the download button.
READER_UPDATED = {'2026.4': '24 November 2026', '2026.5': '17 December 2026'}   # the date the reader pages were first made; a change to how they are made changes it
RECORD_NAME = {'instruments': 'Record 1, the model documents', 'guide': 'Record 2, the guide and the tests'}
PLAIN_FILES = ('002_MANIFEST.txt',)   # set out in columns with spaces, so shown as written, in a fixed-width block
HEAD_WORDS = re.compile(r'(?:ARTICLE|PART|CHAPTER|EXHIBIT|SCHEDULE|APPENDIX|ATTACHMENT|ANNEX)\b')


def word_copy(rel, record, name):
    """The Word copy of a hosted text file, as an address under the site's root, or nothing where there is none (docs/word/; tools/word_copies.py)."""
    at = f'word/{rel}/{record}/{pathlib.PurePosixPath(name).stem}.docx'
    return at if (PUB / at).is_file() else None


def reader_slug(name):
    return pathlib.PurePosixPath(name).stem.lower().replace('_', '-')


def reader_path(rel, record, name):
    """A file in both records has one page, under the record the release's data names for it."""
    shared = {f['file']: d['record'] for d in release_json(rel)['shared'] for f in d['files']} if (SRC / 'releases' / f'{rel}.json').is_file() else {}
    return f'read/{rel}/{shared.get(name, record)}/{reader_slug(name)}/'


def reader_links(body, local):
    """Points every link to a hosted .md or .txt file at that file's reader page. A link with the download attribute
    written before its address (the reader page's own button) is left as it is."""
    index = 'index.html' if local else ''
    return re.sub(r'(?<!download )href="((?:\.\./)*|/)files/(' + REL + r')/(instruments|guide)/([^"/#]+\.(?:md|txt))(#[^"]*)?"',
                  lambda m: f'href="{m.group(1)}{reader_path(m.group(2), m.group(3), html.unescape(m.group(4)))}{index}{m.group(5) or ""}"', body)


def doc_inline(s):
    """A line of the file: its text escaped, with bold, italic and code shown as such. Nothing is added or left out."""
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])', r'<em>\1</em>', s)
    return s


def doc_text(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s))


def doc_cells(line):
    t = line.strip()
    if t.startswith('|'): t = t[1:]
    if t.endswith('|') and not t.endswith('\\|'): t = t[:-1]
    return [c.strip() for c in re.split(r'(?<!\\)\|', t)]


def doc_render(text, plain=False):
    """The file's text as HTML, and its list of headings (level, id, words) for the contents."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)   # the license tags meant for machines (SPDX); they are not shown
    if plain:
        return f'<pre class="plain">{html.escape(text.strip(chr(10)), quote=False)}</pre>', []
    out, heads, used = [], [], set()
    lines = text.split('\n')
    # The page's own title is the first-level heading, so a file's top parts are second-level, whatever level the file gives them,
    # and no heading is more than one level below the one before it (WB-88: 41 files begin at the file's second level).
    marks = [len(m.group(1)) + 1 for m in (re.match(r'(#{1,6})\s+(.*?)\s*#*\s*$', x.strip()) for x in lines) if m]
    marks += [2 for x in lines if (b := re.fullmatch(r'\*\*([^*].*?)\*\*', x.strip())) and len(x.strip()) < 160 and HEAD_WORDS.match(b.group(1))]   # a part's title in bold is second-level
    shift = max(0, min(marks) - 2) if marks else 0
    last = [1]

    def heading(level, inner):
        level = min(6, level, last[0] + 1); last[0] = level
        words = doc_text(inner).strip()
        base = re.sub(r'[^a-z0-9]+', '-', words.lower()).strip('-')[:60] or 'part'
        hid, n = base, 2
        while hid in used: hid, n = f'{base}-{n}', n + 1
        used.add(hid)
        heads.append((level, hid, words))
        out.append(f'<h{level} id="{hid}">{inner}</h{level}>')
    i = 0
    while i < len(lines):
        line = lines[i]; s = line.strip()
        if not s: i += 1; continue
        m = re.match(r'(#{1,6})\s+(.*?)\s*#*\s*$', s)
        if m:
            heading(min(6, len(m.group(1)) + 1 - shift), doc_inline(m.group(2))); i += 1; continue
        if re.fullmatch(r'(?:-{3,}|\*{3,}|_{3,})', s):
            out.append('<hr>'); i += 1; continue
        if s.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i]); i += 1
            sep = lambda r: re.fullmatch(r'\|?(?:\s*:?-{2,}:?\s*\|)*\s*:?-{2,}:?\s*\|?', r.strip())
            head = rows[0] if len(rows) > 1 and sep(rows[1]) else None
            body_rows = [r for r in (rows[2:] if head else rows) if not sep(r)]
            t = ['<div class="tbl" tabindex="0" role="group" aria-label="Table, scrolls sideways"><table>']   # reached by keyboard, so that it can be scrolled without a mouse
            if head: t.append('<thead><tr>' + ''.join(f'<th scope="col">{doc_inline(c)}</th>' for c in doc_cells(head)) + '</tr></thead>')
            t.append('<tbody>' + ''.join('<tr>' + ''.join(f'<td>{doc_inline(c)}</td>' for c in doc_cells(r)) + '</tr>' for r in body_rows) + '</tbody></table></div>')
            out.append(''.join(t)); continue
        if re.match(r'>\s?', s):
            q = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                q.append(re.sub(r'^\s*>\s?', '', lines[i])); i += 1
            out.append('<blockquote>' + ''.join(f'<p>{doc_inline(x)}</p>' for x in q if x.strip()) + '</blockquote>'); continue
        if re.match(r'[-*+]\s+\S', s) and not re.fullmatch(r'\*\*.*\*\*', s):
            items = []
            while i < len(lines) and re.match(r'\s*[-*+]\s+\S', lines[i]) and not re.fullmatch(r'\*\*.*\*\*', lines[i].strip()):
                items.append(re.sub(r'^\s*[-*+]\s+', '', lines[i]).strip()); i += 1
            out.append('<ul>' + ''.join(f'<li>{doc_inline(x)}</li>' for x in items) + '</ul>'); continue
        if re.match(r'\d+[.)]\s+\S', s):
            items = []
            while i < len(lines) and re.match(r'\s*\d+[.)]\s+\S', lines[i]):
                n, rest = re.match(r'\s*(\d+[.)])\s+(.*)', lines[i]).groups(); items.append((n, rest.strip())); i += 1
            # The number is the file's own text, so it is kept as text, not drawn by the list.
            out.append('<ol class="numbered">' + ''.join(f'<li><span class="n">{html.escape(n)}</span> {doc_inline(x)}</li>' for n, x in items) + '</ol>'); continue
        whole = re.fullmatch(r'\*\*([^*].*?)\*\*', s)
        if whole and len(s) < 160 and HEAD_WORDS.match(whole.group(1)):   # a part's title, set in bold on a line of its own
            heading(2, doc_inline(whole.group(1))); i += 1; continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r'(#{1,6}\s|\||>|(?:-{3,}|\*{3,}|_{3,})\s*$|[-*+]\s+\S|\d+[.)]\s+\S)', lines[i].strip()):
            para.append(doc_inline(lines[i].strip())); i += 1
        if not para: para.append(doc_inline(s)); i += 1
        out.append('<p>' + '<br>'.join(para) + '</p>')
    return '\n'.join(out), heads


def doc_contents(heads, root_level):
    """The contents: the top two levels of headings, as links into the page."""
    keep = [(l, h, w) for l, h, w in heads if l <= root_level + 1]
    if len(keep) < 2: return ''
    items = ''.join(f'<li class="l{l - root_level + 1}"><a href="#{h}">{html.escape(w)}</a></li>' for l, h, w in keep)
    return (f'<nav class="toc toc-side" aria-label="Contents"><p class="toc-h">Contents</p><ol>{items}</ol></nav>\n'
            f'<details class="toc toc-top"><summary>Contents</summary><ol>{items}</ol></details>\n')


def reader_docs(rel):
    """Each hosted document's name, label and version, from the release's own data, by (record, file)."""
    data = release_json(rel); found = {}
    for key, record in (('instruments', 'instruments'), ('guide', 'guide'), ('shared', None)):
        for d in data[key]:
            for f in d['files']:
                r = d.get('record') or f.get('record') or record
                found[(r, f['file'])] = (f.get('name', d['name']), f['label'], d['version'])
    return found


# A release's file as its reading page shows it: no personal name in its byline, its license line, its license file or the attribution it asks for. The file itself is unchanged.
NO_NAME_DAY = '25 December 2026'
PERSON = r'(?!In-Kind)[A-Z][a-z]+\s+[A-Z][a-z]+'
NO_NAME = [(rf'Prepared by {PERSON} · ', 'Prepared by In-Kind Standard · '),
           (rf'To\s+the\s+extent\s+possible\s+under\s+law,\s+{PERSON}\s+has\s+waived\s+all\s+copyright\s+and\s+related\s+or\s+neighboring\s+rights\s+to\s+this\s+(?:instrument|document)\.',
            'To the extent possible under law, the person who applied CC0 to this document has waived all copyright and related or neighboring rights to it.'),
           (rf'Attribute\s+to\s+{PERSON}\.', 'Attribute to In-Kind Standard.'),
           (rf',\s+by\s+{PERSON}\s+(is\s+marked\s+CC0)', r' \1'),   # no other name in its place: the project did not make the waiver
           (rf'\bby\s+{PERSON}\s+(is\s+licensed\s+under)', r'by In-Kind Standard \1'),
           (r'(?m)^(\s*)[A-Z][a-z]+, [A-Z][a-z]+\. "Model Instruments', r'\1In-Kind Standard. "Model Instruments')]


def without_name(text):
    for pattern, words in NO_NAME: text = re.sub(pattern, words, text)
    return text


def correction_boxes(fixes):
    """The corrections above a released text, one box for each day, the newest first."""
    out = ''
    for day in dict.fromkeys(c['updated'] for c in fixes):
        its = [c for c in NOTICES['reader_corrections'] if c in fixes and c['updated'] == day]
        out += (f'<p class="notice"><strong>Correction, {day}.</strong> {html.escape(its[0]["text"], quote=False)}</p>\n' if 'head' not in its[0] else
                f'<div class="notice"><p><strong>{"Corrections" if len(its) > 1 else "Correction"}, {day}</strong></p>\n' + '\n'.join(correction_text(c) for c in its) + '</div>\n')
    return out


def correction_text(c):
    """A correction in its approved words, a paragraph for each of theirs, its title first, in bold."""
    first, *rest = c['text'].split('\n\n')
    return f'<p><strong>{html.escape(c["head"], quote=False)}</strong> {html.escape(first, quote=False)}</p>' + ''.join(f'<p>{html.escape(x, quote=False)}</p>' for x in rest)


def reader_pages(rel, local):
    """The meta and body of each reader page of a release, from its hosted files."""
    zen = zenodo_list(rel); docs = reader_docs(rel); e = html.escape
    index = 'index.html' if local else ''
    for record, r in zen['records'].items():
        for f in r['files']:
            name = f['name']
            if pathlib.PurePosixPath(name).suffix not in FORMATS: continue
            q = PUB_FILES / rel / record / name
            doc, label, version = docs.get((record, name), docs.get(('instruments', name), (name, '', '')))
            if label == 'Open the file': label = ''
            path = reader_path(rel, record, name); root = '../' * path.count('/')
            if not path.startswith(f'read/{rel}/{record}/'): continue   # the other record's copy of a shared file
            # No personal name is shown, and the page says so; the hosted file is unchanged. The next release's files carry these words themselves.
            text = q.read_text(encoding='utf-8'); shown = without_name(text); named = shown != text
            body_html, heads = doc_render(shown, plain=name in PLAIN_FILES)
            top = min((l for l, _, _ in heads), default=2)
            ver = '' if not version else (f'{version}' if version.startswith('Release') else f'Version {version}')
            sub = ' · '.join(x for x in (label, ver) if x)
            kb = max(1, round(f['size'] / 1000))
            fmt = FORMATS[pathlib.PurePosixPath(name).suffix]
            fix = READ_FIXES.get(f'{rel}/{record}/{name}', [])
            body = (f'<section class="phead">\n<div class="wrap">\n'
                    f'<p class="crumbs"><a href="{root}{index}">Home</a> / <a href="{root}materials/{index}">Model documents</a> / '
                    f'<a href="{root}materials/{rel}/{index}">{release_name(rel)}</a></p>\n'
                    f'<p class="eyebrow">{release_name(rel)} · {RECORD_NAME.get(record, record)}</p>\n'
                    f'<h1><span class="theirs">{e(doc)}</span></h1>\n'
                    + (f'<p class="lead">{e(sub)}</p>\n' if sub else '') +
                    f'<p class="muted read">The text below is the release\'s file, set out for reading{", with no personal name in it" if named else ""}. Not legal advice.</p>\n'
                    + correction_boxes(fix) +
                    f'<div class="actions"><a class="btn" download href="{root}files/{rel}/{record}/{e(name)}"><span>Download the file <span class="nb">({fmt}, {kb} KB)</span></span></a>'
                    f'<a class="btn btn-2" href="{root}materials/{rel}/{index}">Every document in {'Release ' + rel if rel not in EDITION else 'this edition'}</a>'
                    + (f'<a class="btn btn-2" href="{root}{e(word)}">Word copy <span class="nb">({max(1, round((PUB / word).stat().st_size / 1000))} KB)</span></a>' if (word := word_copy(rel, record, name)) else '') + '</div>\n'
                    f'</div>\n</section>\n'
                    f'<section class="sec">\n<div class="wrap">\n'
                    f'<article class="doc theirs{" has-toc" if len([h for h in heads if h[0] <= top + 1]) >= 2 else ""}" data-source="files/{rel}/{record}/{e(name)}">\n'
                    f'{doc_contents(heads, top)}<section class="doc-body">\n{fold_sections(body_html, deep=True) if word_count(body_html) > 1200 else body_html}\n</section>\n</article>\n</div>\n</section>')
            shared_title = rel in EDITION and (doc.startswith('About ') or name in {f_['file'] for d_ in release_json(rel)['shared'] for f_ in d_['files']})   # a file that both of a state's editions hold, under one name
            meta = {'title': f'{doc}' + (f', {label.lower()}' if label else ''), 'tab': doc + (f' ({label.lower()})' if label else '') + (f', {EDITION[rel][0]}' + (f': {EDITION[rel][1]}' if shared_title else '') if rel in EDITION else ''), 'path': path,
                    'description': f'{doc}, from {release_name(rel)}, of In-Kind Standard\'s model documents, to read here or download.',
                    'updated': fix[0]['updated'] if fix else NO_NAME_DAY if named else READER_UPDATED[rel.split('/')[0]], 'budget': '0'}
            yield meta, body


def last_changed(name='funding-statement.html'):
    """The day a released text last changed, as its own first line gives it, so that no date of another project's release is typed on a page."""
    m = re.search(r'<em>[^<]*Last changed (\d{1,2} [A-Z][a-z]+ 20\d\d)[^<]*</em>', released_text(name))
    assert m, f"{name}: no line on the day it last changed"
    return m.group(1)


def released_text(name):
    """One released text of the nonprofit project, from the folder that holds it; it must be in one folder only."""
    found = list((SRC / 'released' / 'nonprofit').glob(f'*/{name}'))
    assert len(found) == 1, f'{name}: in {len(found)} released folders, not one'
    return found[0].read_text(encoding='utf-8')


def policies_newest():
    """The newest day on which one of the released policies changed, from their own first lines."""
    days = [last_changed(p.name) for p in sorted((SRC / 'released' / 'nonprofit').glob('*/*.html'))
            if p.stem in ('code-of-conduct', 'editorial-guidelines') or (p.stem.endswith('-policy'))]
    assert len(days) == 7, 'the released folders do not hold the seven policies, once each'
    return 'Last changed ' + max(days, key=lambda d: datetime.datetime.strptime(d, '%d %B %Y'))


SITE_DAYS = {'new-design': '18 December 2026', 'new-pages': '22 December 2026', 'three-state-screen': '24 December 2026', 'texts-december-25': '25 December 2026', 'budget': 'December 2026'}   # the days of changes to the site itself, which the Updates page lists, and the budget's month; a release's own date is never here


FOLD = '<details class="fold" open data-fold><summary>'            # a section under its own heading; the script starts it closed, and without the script, or on paper, it is open
FOLD_RUN = '<details class="fold run" open data-fold><summary>'    # a passage under the words it opens with, set in bold
STAYS_OPEN = re.compile(r'known gaps|known limitations|cannot do|does not settle|relying on|not known|not read|risks to weigh', re.I)   # what is not done, not known or not possible is never put away


def word_count(h):
    return len(re.sub(r'<[^>]+>', ' ', h).split())


def fold_sections(text, deep=False):
    """Puts each section of a long text under its own heading, to open and close. No word is added, left out or moved. The sections are those of the first heading level used three
    times or more; a very long section's own parts fold inside it (deep). A section of a few words stays as it is, and so does one that says what is not done or not known."""
    chunks = re.split(r'(?=<h[2-6]\b)', text)
    level_of = lambda c: int(c[2]) if re.match(r'<h[2-6]\b', c) else 0
    levels = [level_of(c) for c in chunks]
    level = next((l for l in range(2, 7) if levels.count(l) >= 3), None)
    if level is None: return text
    out, i = [], 0
    while i < len(chunks):
        if levels[i] != level: out.append(chunks[i]); i += 1; continue
        j = i + 1
        while j < len(chunks) and levels[j] > level: j += 1
        whole = ''.join(chunks[i:j]); i = j
        head, rest = re.match(r'(<h\d\b.*?</h\d>)(.*)', whole, re.S).groups()
        if word_count(rest) < 8 or STAYS_OPEN.search(doc_text(head)): out.append(whole); continue
        if deep and word_count(rest) > 2500: rest = fold_sections(rest)
        out.append(f'{FOLD}{head}</summary>{rest}</details>')
    return ''.join(out)


def fold_released(part):
    """The same for another project's released text, with two passages that every policy opens with: what the project is, and the words the policy defines."""
    part = fold_sections(part)
    part = re.sub(r'<p>(<strong>About this project\.</strong>)(.*?</p>)', lambda m: f'{FOLD_RUN}{m.group(1)}</summary><p class="run">{m.group(2)}</details>', part, count=1, flags=re.S)
    return re.sub(r'<p>(<strong>Words used here\.</strong>)</p>(\s*<ul>(?:(?!</?ul\b).|<ul\b(?:(?!</?ul\b).)*</ul>)*</ul>)', lambda m: f'{FOLD_RUN}{m.group(1)}</summary><section class="run">{m.group(2)}</section></details>', part, count=1, flags=re.S)


def released(names):
    """Another project's released pages, each an HTML fragment in src/released/, placed in the order given and unchanged
    (frame v0.4, section 6; decision sheet 2, E6 A). Each file must match the checksum list released beside it."""
    parts = []
    for name in names:
        f = SRC / 'released' / name
        sums = {}
        for line in (f.parent / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():   # either of sha256sum's forms (run 7, N4)
            if not line.strip(): continue
            m = re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', line.strip())
            assert m, f'{f.parent.name}/SHA256SUMS.txt: a line not in the form sha256sum writes (64 lowercase hex digits, two spaces or a space and *, a file name): {line[:60]!r}'
            sums[m.group(2)] = m.group(1)
        data = f.read_bytes()
        assert hashlib.sha256(data).hexdigest() == sums.get(f.name), f'{name}: not the file its checksum list names'
        part = data.decode('utf-8')
        # A table gets the site's frame, so that it scrolls on a phone and a screen reader can tie each cell to its column; its words stay as released.
        part = part.replace('<table>', '<div class="scroll"><table class="ledger">').replace('</table>', '</table></div>').replace('<th>', '<th scope="col">')
        parts.append(fold_released(part) if '<h2' in part else part)
    return '<div class="theirs released">\n' + ''.join(parts) + '</div>'


STAND_IN = '\x00released text\x00'   # stands in for another project's released text while the page's own links are given their addresses


LABELED = tuple(p['name'] for _, p in ALL_PLACES) + ('Place', 'Answer', 'What we offer', 'What we never do', 'Data centers', 'Logistics and manufacturing', 'When', 'Next', 'Last changed', 'Allowed through', 'Not settled', 'Barred by law as',
           'What they can do', 'What they cannot do', 'What the county has to work with', 'What could be left after 20 years')


def column_labels(page):
    """At phone width a table's rows are stacked and its heading row is put away, so a cell whose own words do not say which column it is in carries that column's name (data-label),
    which the style sheet shows there: the tables by state, and the two records of an edition."""
    text = lambda h: ' '.join(re.sub(r'<[^>]+>', ' ', h).split())
    def table(m):
        heads = [html.unescape(text(h)) for h in re.findall(r'<th scope="col">(.*?)</th>', m.group(0), re.S)]
        def row(r):
            n = iter(heads)
            def cell(c):
                head = next(n, '')
                label = head.split(':')[0] if re.match(r'Record \d:', head) else head if head in LABELED else ''
                return c.group(0) if not label or not html.unescape(text(c.group(2))).strip('\u200b ') or html.unescape(text(c.group(2))).startswith(label) else f'<td{c.group(1)} data-label="{html.escape(label, quote=True)}">{c.group(2)}</td>'
            return re.sub(r'<td([^>]*)>(.*?)</td>', cell, r.group(0), flags=re.S)
        return re.sub(r'<tr[^>]*>.*?</tr>', row, m.group(0), flags=re.S)
    return re.sub(r'<table class="ledger">.*?</table>', table, page, flags=re.S)


def print_addresses(page, path):
    """On paper a link shows the address a reader of the paper can use (frame v0.6, section 8). The style sheet prints an absolute link's href, and the data-url written here for a link
    to another page of the site: the link made whole from the page's own address, with a folder's index.html left off (a disk copy links to it). Only the page's main text; another
    project's released text is held as released."""
    span = re.search(r'<main\b.*?</main>', page, re.S)
    assert span, f'{path!r}: no main text'
    def one(m):
        tag = m.group(0)
        found = re.search(r'\shref="([^"]*)"', tag)
        if not found: return tag
        assert 'data-url' not in tag, f'{path!r}: a link already carries data-url: {tag}'
        href = html.unescape(found.group(1))
        if not href or href.startswith('#') or re.match(r'[a-z][a-z0-9+.-]*:|//', href): return tag
        full = urllib.parse.urljoin(SITE + path, href)
        if full.endswith('/index.html'): full = full[:-len('index.html')]
        return tag[:-1] + f' data-url="{html.escape(full, quote=True)}">'
    parts = re.split(r'(<ul class="fullset">.*?\n</ul>)', span.group(0), flags=re.S)   # a full list names the same documents many times: their addresses print once, in the list of documents under it
    return page[:span.start()] + ''.join(x if n % 2 else re.sub(r'<a\b[^>]*>', one, x) for n, x in enumerate(parts)) + page[span.end():]


def render(meta, body, layout, local):
    path = meta['path']
    is_404 = path == '404.html'
    depth = 0 if is_404 else path.count('/')
    root = '/' if is_404 else '../' * depth
    index = 'index.html' if local else ''
    home = '/' if is_404 else (root + index if (root or local) else './')
    e = html.escape
    desk = ''.join(f'<a href="{link_href(t_, root, index)}"{current_attrs(t_, path)}>{e(l)}</a>' for t_, l in NAV)
    phone = ''.join(f'<li><a href="{link_href(t_, root, index)}"{current_attrs(t_, path)}>{e(l)}</a></li>' for t_, l in NAV) + \
        ''.join(f'<li class="sub"><a href="{link_href(t_, root, index)}"{current_attrs(t_, path)}>{e(l)}</a></li>' for t_, l in READERS)
    readers = ''.join(f'<a href="{link_href(t_, root, index)}"{current_attrs(t_, path)}>{e(l)}</a>' for t_, l in READERS)
    body = body.replace('{{gaps}}', GAPS_NOTICE).replace('{{review}}', REVIEW['sentence'])
    words = screen_words()
    body = re.sub(r'\{\{screen:(title|opening|address)\}\}', lambda m: e(words[m.group(1)]), body)
    # The note stays on one line where there is room, and a mark of punctuation that follows it stays with it.
    body = re.sub(r'\{\{file:(' + REL + r')/(instruments|guide)/([^}]+)\}\}([.,;:]?)', lambda m: '<span class="nb">' + e(file_note(m.group(1), m.group(2), m.group(3))) + m.group(4) + '</span>', body)
    body = re.sub(r'\{\{doi:(' + REL + r')/(instruments|guide)\}\}', lambda m: record_doi(m.group(1), m.group(2)), body)
    body = re.sub(r'\{\{alldoi:(' + REL + r')/(instruments|guide)\}\}', lambda m: record_doi(m.group(1), m.group(2), 'conceptdoi'), body)
    body = re.sub(r'\{\{published:(' + REL + r')\}\}', lambda m: published(m.group(1)), body)
    body = re.sub(r'\{\{zenodoread:(' + REL + r')\}\}', lambda m: zenodo_read(m.group(1)), body)
    body = re.sub(r'\{\{site:([\w-]+)\}\}', lambda m: SITE_DAYS[m.group(1)], body).replace('{{policies:newest}}', policies_newest() if '{{policies:newest}}' in body else '')
    body = re.sub(r'\{\{changed:([\w-]+)\}\}', lambda m: last_changed(m.group(1) + '.html'), body)
    body = re.sub(r'\{\{place:([\w-]+):([\w-]+)\}\}', lambda m: PLACE_MAKERS[m.group(1)](root, index, m.group(2)), body)
    body = filled(body).replace('{{current:day}}', current_day())
    body = re.sub(r'\{\{make:([\w-]+)\}\}', lambda m: MAKERS[m.group(1)](root, index), body)
    body = re.sub(r'\{\{icon:(\w+)\}\}', lambda m: icon(m.group(1)), body)
    for c in NOTICES['reader_corrections']: body = body.replace('{{correction:' + c['key'] + '}}', correction_text(c) if 'head' in c else html.escape(c['text'], quote=False))
    body = body.replace('{{page:updated}}', meta['updated'])   # a page whose own words give its date, such as the complaints log
    body = body.replace('{{wm}}', mark_svg('wm')).replace('{{current}}', CURRENT)
    if 'release' in meta:
        blocks = release_blocks(meta['release'], root)
        body = re.sub(r'\{\{release:(\w+)\}\}', lambda m: blocks[m.group(1)], body)
    kept = ''
    if 'theirs' in meta:
        kept = released(meta['theirs'].split())
        body = body.replace('{{theirs}}', STAND_IN)
    if '{{byline}}' in body:
        assert path == 'about/' and body.count('{{byline}}') == 1, f'{path!r}: the byline is placed once, on the About page only'
        body = body.replace('{{byline}}', unbroken(BYLINE))
    if path in AHEAD or path.startswith('could-receive/'): body = body.rstrip('\n') + '\n' + ahead(root, index)
    body = reader_links(body.replace('{{root}}', root).replace('{{index}}', index), local)
    title = filled(meta['title'])
    fill = {
        'body': body,
        'mark': mark_svg(),
        'title_tag': e(title if not path else f'{filled(meta.get("tab", title))} · In-Kind Standard'),
        'description': e(filled(meta['description']), quote=True),
        'footline': unbroken(STATUS),
        'readers': readers, 'nav': desk, 'navphone': '<ul>' + phone + '</ul>', 'foot_lists': foot_lists(root, index),
        'updated': meta['updated'],
        'gaps_line': GAPS,
        # A not-found page has no address of its own, so it prints none.
        'printed': '' if is_404 else f'<p class="print-only">Printed from {SITE}{path}</p>\n',
        'home': home, 'root': root, 'index': index,
    }
    out = layout
    for k in ('body', 'mark', 'title_tag', 'description', 'footline', 'readers', 'nav', 'navphone', 'foot_lists', 'updated', 'gaps_line', 'printed', 'home', 'root', 'index'):
        out = out.replace('{{' + k + '}}', fill[k])
    if 'opens' in meta:   # an address that leads on: the page opens the text at once, with no script, and its button does the same
        to = re.search(r'<a class="btn" href="([^"]*)">Open the newest text', out).group(1)
        out = out.replace('<link rel="stylesheet"', f'<meta http-equiv="refresh" content="0; url={to}">\n<meta name="robots" content="noindex">\n<link rel="stylesheet"', 1)
    if path.startswith('read/'):   # the reader pages' own style sheet, after the site's
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/read.css">', 1)
    out = print_addresses(out, path)
    if path in ('', 'funders/') or path.startswith('briefings/'):   # these pages' own style sheet, after the site's
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/brief.css">', 1)
    if path in (f'{stories.TOWN}/', f'{stories.YEARS20}/'):   # the two story pages' own style sheet, after the site's
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/story.css">', 1)
    if kept:
        assert out.count(STAND_IN) == 1, f'{path}: the released text is not placed once'
        out = out.replace(STAND_IN, kept)
    if 'class="fullset"' in out:   # a full list's own style sheet, after the site's
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/list.css">', 1)
    if 'class="to-go"' in out:   # the states and kinds of project done and to go, with its own style sheet
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/ahead.css">', 1)
    assert STAND_IN not in out and '{{' not in out, f'{path}: unfilled placeholder'
    if not path.startswith('read/'): out = column_labels(out)
    return out


def edition_pages():
    """The page of each edition of the current release, from one text (src/edition.html) and the edition's own data."""
    page = SRC / 'edition.html'
    for key, state, kinds in ALL_EDITIONS:
        meta, body = read_page(page)
        data = release_json(key); fill = {'state': state, 'kinds': kinds, 'kinds_cap': kinds[0].upper() + kinds[1:], 'key': key, 'title': html.escape(data['title'])}
        ks = next(v for s, v in SETS.items() if key.endswith('-' + s)); fill['many'] = (', and ' if ',' in ks[0]['many'] else ' and ').join(k['many'] for k in ks); two = len(ks) > 1
        body = re.sub(r'\{\{if:(two|one)\}\}(.*?)\{\{end\}\}', lambda m: m.group(2) if {'two': two, 'one': not two}[m.group(1)] else '', body, flags=re.S)
        body = re.sub(r'\{\{each:kind\}\}\n(.*?)\{\{end:kind\}\}\n', lambda m: '\n'.join(
            m.group(1).replace('{{tray}}', '' if n % 2 else ' tray').replace('{{part}}', k['part']).replace('{{kind}}', k['name']).replace('{{note}}', f'<p>{k["edition_note"]}</p>\n' if k['edition_note'] else '')
            for n, k in enumerate(ks)), body, flags=re.S)
        for k, v in fill.items():
            body = body.replace('{{ed:' + k + '}}', v); meta = {a: b.replace('{{ed:' + k + '}}', html.unescape(v)) for a, b in meta.items()}
        yield meta, body


def place_pages():
    """The page of each place the current release covers, from one text (src/place.html) and the place's own files. A part shows only where its file exists."""
    for state, slug in STATES:
        meta, body = read_page(SRC / 'place.html')
        p = PLACE[slug]; here = SRC / 'places' / slug
        has = {'map': (here / 'county_status.json').is_file()}
        for _ in range(2):   # one part can sit inside another
            body = re.sub(r'\{\{has:(\w+)\}\}\n(.*?)\{\{end:\1\}\}\n', lambda m: m.group(2) if has[m.group(1)] else '', body, flags=re.S)
        if '{{set-links}}' in body:
            body = body.replace('{{set-links}}', listed(f'for <a href="../../materials/{CURRENT}/{slug}-{s}/{{{{index}}}}">{listed(lower(k["name"]) for k in ks)}</a>' for s, ks in sorted(SETS.items())
                                                        if f'{CURRENT}/{slug}-{s}' in EDITION))
            body = body.replace('{{see-also}}', see_also(slug))
        fill = {'name': p['name'], 'key': slug, 'governments': p['words']['governments'], 'description': p['description'], 'updated': p['updated']}
        for k, v in fill.items():
            body = body.replace('{{p:' + k + '}}', v); meta = {a: x.replace('{{p:' + k + '}}', v) for a, x in meta.items()}
        yield meta, body


AGREEMENT = 'private-agreement'


def agreement_pages():
    """One lasting address for each model private agreement, without a release number: it opens the current release's text, and so the next one's after it. For every place and kind alike."""
    for state, slug in STATES:
        for k in kinds_in(state):
            text = briefs.Set(release_json, slug, k['key'], CURRENT).find('Model Community Benefits Agreement')
            yield {'title': f'Model private agreement: {state}, {lower(k["name"])}', 'path': f'{AGREEMENT}/{slug}/{k["key"]}/', 'updated': '25 December 2026', 'budget': '0', 'opens': text,
                   'description': f'The newest text of the model private agreement for {k["many"]} in {state}, at an address that does not change.'}, (
                f'<section class="band cream first">\n<h1>Model private agreement: {state}, {lower(k["name"])}</h1>\n'
                f'<p class="lead">This address always opens the newest text of the Model Community Benefits Agreement.</p>\n<p class="actions"><a class="btn" href="{text}">Open the newest text</a></p>\n</section>')


def see_also(slug):
    others = [(s, k) for s, k in STATES if k != slug]
    if len(STATES) > CARDS: return 'See also <a href="../{{index}}">every other place</a>.'
    return 'See also ' + listed(f'<a href="../{k}/{{{{index}}}}">{s}</a>' for s, k in others) + '.' if others else ''


def build(dest, local=False):
    layout = (SRC / 'layout.html').read_text(encoding='utf-8'); listed_ = []
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        new = pathlib.Path(t) / 'new'
        shutil.copytree(SRC / 'assets', new / 'assets', ignore=shutil.ignore_patterns('desktop.ini'))
        shutil.copyfile(SRC / 'assets' / 'favicon.ico', new / 'favicon.ico')   # a browser opening a hosted file asks for the icon here
        (new / '.nojekyll').write_text('', encoding='utf-8')
        seen, seen_made = set(), set()
        for p in sorted((SRC / 'pages').glob('*.html')):
            meta, body = read_page(p)
            path = meta['path']
            assert path == '' or path.endswith('/') or path.endswith('.html'), f'{p.name}: its path {path!r} must be empty (the home page), end with "/" or end with ".html" (run 8, the build check, Note 4)'
            assert path not in seen, f'two pages at {path!r}'
            seen.add(path)
            made = path if path.endswith('.html') else path + 'index.html'   # the file a path becomes (run 7, N3)
            assert made not in seen_made, f'{p.name}: its path {path!r} makes {made}, which another page makes too'
            seen_made.add(made)
            target = new / path if path.endswith('.html') else new / path / 'index.html'
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(meta, body, layout, local), encoding='utf-8', newline='\n')
        for made_pages in [briefs.pages(release_json, STATES, CURRENT), stories.pages(), place_pages(), agreement_pages(), lists.pages(STATES, lambda s: [k['key'] for k in kinds_in(s)], PUB_FILES), edition_pages()] + [reader_pages(rel, local) for rel in HOSTED]:
            for meta, body in made_pages:
                path = meta['path']
                assert path not in seen, f'two pages at {path!r}'
                seen.add(path)
                target = new / path / 'index.html'
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render(meta, body, layout, local), encoding='utf-8', newline='\n')
        for target, _ in NAV + READERS + [x for v in FOOT.values() for x in v]:
            assert target.startswith('@') or target in seen, f'menu item {target!r} has no page'
        # The list of the site's pages, for search engines: every page but the not-found page and the addresses that only lead on.
        at = [p for p in sorted(seen) if p != '404.html' and not p.startswith(f'{AGREEMENT}/')]
        (new / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{SITE}{html.escape(p)}</loc></url>\n' for p in at) + '</urlset>\n', encoding='utf-8', newline='\n')
        (new / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n', encoding='utf-8', newline='\n')
        # Every page was made: put the new files in place of the old ones.
        dest.mkdir(exist_ok=True)
        for child in dest.iterdir():
            if child.name in KEPT:
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
        for child in new.iterdir():
            shutil.move(str(child), str(dest / child.name))
    return sorted(seen)


def differences(a, b, top=True):
    c = filecmp.dircmp(a, b, ignore=(sorted(KEPT) if top else []) + ['desktop.ini'])   # Windows adds desktop.ini to folders; it is not part of the site
    bad = list(c.left_only) + list(c.right_only) + list(c.funny_files)
    _, mismatch, errors = filecmp.cmpfiles(a, b, c.common_files, shallow=False)
    bad += mismatch + errors
    for d in c.common_dirs:
        bad += [f'{d}/{x}' for x in differences(pathlib.Path(a) / d, pathlib.Path(b) / d, top=False)]
    return bad


if __name__ == '__main__':
    if '--check' in sys.argv:
        with tempfile.TemporaryDirectory() as t:
            build(pathlib.Path(t) / 'docs')
            bad = differences(pathlib.Path(t) / 'docs', PUB)
        if bad:
            sys.exit('docs/ differs from the build: ' + ', '.join(sorted(bad)))
        print('docs/ matches the build')
    else:
        local = '--local' in sys.argv
        where = ROOT / 'local' if local else PUB
        pages = build(where, local=local)
        if local:   # a copy to open from a disk, with the hosted files beside it; never published
            shutil.copytree(PUB / 'files', where / 'files', dirs_exist_ok=True)
        print(f'wrote {len(pages)} pages to {where}')
