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
import filecmp, hashlib, html, json, pathlib, re, shutil, sys, tempfile, urllib.parse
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
CURRENT = '2026.5'   # the release the pages show as current; a new release changes this line and the words that name it (RUNBOOK.md)
# Since Release 2026.5 a release has editions, one for each state and kind of project it was deposited by, each in two records of its own. An edition is named everywhere by its
# release and its own key, "2026.5/florida-data-centers": its files are in docs/files/2026.5/florida-data-centers/, its data in src/releases/2026.5/. Release 2026.4 has none and keeps its
# name and every address. The order is the frame's (17 December 2026, section 3): states, then kinds of project, each in alphabetical order, so that no state or kind is put first.
EDITIONED = ['2026.5']   # every release with editions that this site hosts; a new one is added here and stays here, so that the older ones keep their pages when CURRENT moves on
ALL_EDITIONS = [(f'{r}/{s.lower().replace(" ", "-")}-{k}', s, name) for r in EDITIONED for s in ('Florida', 'Georgia', 'South Carolina')
            for k, name in (('logistics-manufacturing', 'automated manufacturing and logistics'), ('data-centers', 'data centers'))]
EDITIONS = [x for x in ALL_EDITIONS if x[0].startswith(CURRENT + '/')]   # the current release's
EDITION = {key: (state, kinds) for key, state, kinds in ALL_EDITIONS}
HOSTED = ['2026.4'] + [key for key, _, _ in ALL_EDITIONS]   # every release or edition whose files this site hosts, each with a page and reading pages
REL = r'\d{4}\.\d+(?:/[a-z-]+)?'   # how a release, or an edition of one, is named in a placeholder or an address


def release_name(rel):
    """A release or an edition in words: "Release 2026.4"; "Release 2026.5, Florida: data centers"."""
    return f'Release {rel}' if rel not in EDITION else f'Release {rel.split("/")[0]}, {EDITION[rel][0]}: {EDITION[rel][1]}'


NOTICES = json.loads((SRC / 'notices.json').read_text(encoding='utf-8'))
REVIEW = NOTICES['review']   # who reviews the work, in one place (decision sheet step 141 of the nonprofit project, 17 December 2026)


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
        sys.exit(f'src/releases/{name}.zenodo.json: the saved list lacks "release" or "records", or a record in it lacks "doi", "conceptdoi", "total", "published" or "files" with names and sizes; save Zenodo\'s list of the release\'s files there again (RUNBOOK.md, section 4)')
    return z
# The menu, in the frame's order (frame v0.6, section 4). A page is listed here only once it is live. "@screen" is the Screen's own page,
# at the address in src/screen.json ("Public records" in the menu). The reader links stand above the menu, and the footer has three lists.
NAV = [('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('records/', 'Public records'), ('how-it-works/', 'How we work'), ('sponsors/', 'For sponsors')]   # the approved design of 17 December 2026; the rest of the menu is in the footer and in the phone menu. Before it: frame v0.6, section 4; the whole menu since the founder's request of 18 November 2026, 16:03
READERS = [('governance/', 'Governance'), ('plans/', 'What comes next'), ('press/', 'Press'), ('contact/', 'Contact')]
FOOT = {'The work': [('materials/', 'Model documents'), ('could-receive/', 'What communities could receive'), ('records/', 'Public records')],
        'The project': [('how-it-works/', 'How we work'), ('governance/', 'Governance'), ('plans/', 'What comes next'), ('funding/', 'Who pays for the work'), ('updates/', 'Updates and corrections')],
        'This site': [('sponsors/', 'For sponsors and funders'), ('press/', 'Press and citation'), ('contact/', 'Contact'), ('privacy/', 'Privacy statement'), ('accessibility/', 'Accessibility statement')]}
KEYS = {'title', 'tab', 'path', 'description', 'updated', 'budget', 'ceiling', 'release', 'nav', 'theirs'}
KEPT = {'files', 'CNAME'}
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


def guide_name(rel, kind=''):
    """The file of an edition's Plain Language Guide; where the edition has one for each kind of project, the kind's."""
    want = 'Plain Language Guide' + {'': '', 'logistics': ', Logistics', 'manufacturing': ', Automated Manufacturing'}[kind]
    return next(d['files'][0]['file'] for d in release_json(rel)['guide'] if d['name'] == want)


def guide_links(root, index):
    """The three states' full guides for one kind of project."""
    def make(kind):
        ed = 'data-centers' if not kind else 'logistics-manufacturing'
        return ' · '.join(f'<a href="{root}files/{k}/guide/{guide_name(k, kind)}">{s}<span class="vh">: {dict(manufacturing="automated manufacturing", logistics="logistics").get(kind, "data centers")}</span></a>' for k, s, _ in EDITIONS if k.endswith(ed))
    return make


def versions_in(rel):
    """How many documents an edition holds that show a version; a county text and its city edition count once."""
    return len(versioned(release_json(rel)))


def edition_link(root, index, key, text, anchor='', more=''):
    """`more` is for anyone who hears or lists the links without the state's name beside them."""
    return f'<a href="{root}materials/{key}/{index}{anchor}">{html.escape(text)}' + (f'<span class="vh">{html.escape(more)}</span>' if more else '') + '</a>'


def home_release(root, index):
    """The release card in the opening: the six editions by state, from the saved data."""
    e = html.escape
    early = sorted(earlier_json(), key=lambda r: r['published'])
    rows = []
    for state in dict.fromkeys(s for _, s, _ in EDITIONS):
        links = ' · '.join(edition_link(root, index, k, name[0].upper() + name[1:], more=f', {state}') for k, s, name in EDITIONS if s == state)
        rows.append(f'<dt>{state}</dt><dd>{links}</dd>')
    earlier = ', '.join(f'{e(r["release"])} ({day_short(r["published"])})' for r in early)
    return ('<article class="release rise" aria-labelledby="rel-title">\n'
            f'<div class="release-top"><span class="pill p-pub">Published</span><span class="mono muted">Release {CURRENT} · {current_day()}</span></div>\n'
            '<div class="release-body">\n'
            '<h2 id="rel-title" class="h3">Six sets of model documents, for counties and cities</h2>\n<dl class="facts">\n'
            + '\n'.join(rows) + f'\n<dt>Earlier</dt><dd>{earlier}</dd>\n</dl>\n'
            '<p class="small muted">Not legal advice. <span class="theirs">No county or city has adopted the model documents, and no lawyer has reviewed them.</span></p>\n'
            f'<div class="actions"><a class="btn" href="{root}materials/{index}">Open Release {CURRENT}</a>'
            f'<a class="btn btn-2" href="{root}guide/{index}">Plain Language Guide</a></div>\n</div>\n</article>')


def current_day():
    """The day the current release was published: the same for its six editions."""
    days = {published(k) for k, _, _ in EDITIONS}
    assert len(days) == 1, f'Release {CURRENT}: its editions have different dates'
    return days.pop()


def editions_table(root, index):
    """Three states by three kinds of project, each cell a link. Logistics and automated manufacturing share an edition, so two cells of a row lead to one page, each at its own heading."""
    rows = []
    for state in dict.fromkeys(s for _, s, _ in EDITIONS):
        lm, dc = (next(k for k, s, n in EDITIONS if s == state and n.startswith(x)) for x in ('automated', 'data'))
        rows.append(f'<tr><td><span class="what">{state}</span></td>'
                    f'<td>{edition_link(root, index, lm, f"Automated manufacturing, {state}", "#manufacturing")}<span class="note">Agreements and leases; no standards ordinance</span></td>'
                    f'<td>{edition_link(root, index, dc, f"Data centers, {state}")}</td><td>{edition_link(root, index, lm, f"Logistics, {state}", "#logistics")}</td></tr>')
    return ('<div class="scroll"><table class="ledger"><thead><tr><th scope="col">State</th><th scope="col">Automated manufacturing</th><th scope="col">Data centers</th><th scope="col">Logistics</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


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


def home_homes(root, index):
    s = saved_screen(); e = html.escape
    out = ['<div class="homes">']
    for h in s['homes']:
        out.append(f'<div class="home" data-h="{h["key"]}"><h3><span class="ico">{icon(HOME_ICON[h["key"]])}</span><span class="theirs">{e(h["name"])}</span></h3>'
                   f'<p class="theirs">{e(h["line"])}</p></div>')
    return '\n'.join(out + ['</div>'])


def home_diagram(root, index):
    """A drawing of who is party to what, made from the four homes' names. It repeats the four lines under it, so a screen reader skips it, and it is left out on a narrow page."""
    def card(x, name, key):
        return (f'<g class="dg-card"><rect x="{x + 1}" y="45" width="182" height="146" rx="14"/>'
                f'<g class="dg-ico" transform="translate({x + 77} 88) scale(1.25)">{ICONS[key]}</g>'
                f'<text x="{x + 92}" y="143" text-anchor="middle">{name}</text></g>')

    def line(h, x1, x2, y, w=2, arrow=False):
        head = f'<path class="ah" d="M{x2 - 7} {y - 4}L{x2} {y}L{x2 - 7} {y + 4}Z"/>' if arrow else ''
        return f'<g class="dg-line" data-h="{h}"><path class="ln" pathLength="1" d="M{x1} {y}H{x2 - (6 if arrow else 0)}" stroke-width="{w}"/>{head}</g>'

    def lab(h, x, y, text, cls=''):
        return f'<text class="dg-lab{cls}" data-h="{h}" x="{x}" y="{y}" text-anchor="middle">{text}</text>'
    names = {h['key']: h['name'] for h in saved_screen()['homes']}
    return ('<div class="dg-box"><svg class="dg" viewBox="0 0 984 200" aria-hidden="true" focusable="false">'
            '<text class="dg-cap" x="0" y="17">Who is party to what</text>'
            + card(0, 'County', 'COUNTY') + card(400, 'Developer', 'DEV') + card(800, 'Community group', 'GROUP')
            + line('std', 185, 399, 81, arrow=True) + line('item', 185, 400, 118) + line('lease', 185, 400, 155) + line('priv', 584, 800, 118, 3)
            + f'<g class="theirs">{lab("std", 292, 65, names["std"])}{lab("item", 292, 102, names["item"])}{lab("lease", 292, 139, names["lease"])}{lab("priv", 692, 102, names["priv"])}</g>'
            + f'<g class="theirs">{lab("priv", 692, 142, "The county is not a party", " dg-note")}</g>'
            + '</svg></div>')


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


def home_items(root, index):
    return '\n'.join(['<div class="items">'] + [item_card(it) for it in saved_screen()['items']] + ['</div>'])


def home_numbers(root, index):
    early = earlier_json()
    days = sorted([r['published'] for r in early] + [published_iso(EDITIONS[0][0])])

    def fig(n, label, small, href):
        return (f'<div class="num"><span class="fig" data-count="{n}"><span class="fig-n" aria-hidden="true">{n}</span><span class="vh">{n}</span></span>'
                f'<p><a href="{href}">{label}</a></p><small>{small}</small></div>')
    return '<div class="nums-grid">\n' + '\n'.join([
        fig(len(early) + 1, 'releases published', f'{day_short(days[0])} to {current_day()}', f'{root}materials/{index}#releases'),
        fig(sum(versions_in(k) for k, _, _ in EDITIONS), f'documents in Release {CURRENT}, in six editions', current_day(), f'{root}materials/{index}#editions'),
        fig(len({s for _, s, _ in EDITIONS}), 'states: Florida, Georgia and South Carolina', f'Release {CURRENT}, {current_day()}', f'{root}materials/{index}#editions'),
        fig(3, 'kinds of project: automated manufacturing, data centers and logistics', f'Release {CURRENT}, {current_day()}', f'{root}guide/{index}'),
    ]) + '\n</div>'


def published_iso(release):
    zen = zenodo_list(release)
    days = {r['published'] for r in zen['records'].values()}
    assert len(days) == 1, f'{release}: its two records have different dates'
    return days.pop()


def md_inline(s):
    """Bold is the only inline markup in the Guide's steps; anything else stops the build."""
    s = html.escape(s, quote=False)
    assert not re.search(r'[`_<>\\]|\*(?!\*)', s.replace('**', '')), f'markup the build does not carry: {s[:60]!r}'
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)


def md_blocks(lines):
    """Paragraphs and bullet lists, as the Guide writes them."""
    out, para, items = [], [], []

    def flush():
        nonlocal para, items
        if para: out.append('<p>' + md_inline(' '.join(para)) + '</p>'); para = []
        if items: out.append('<ul>' + ''.join(f'<li>{md_inline(i)}</li>' for i in items) + '</ul>'); items = []
    for l in lines:
        if not l.strip(): flush()
        elif l.startswith('- '):
            if para: flush()
            items.append(l[2:].strip())
        else:
            if items: flush()
            para.append(l.strip())
    flush()
    return ''.join(out)


def guide_steps(root, index):
    """The eight steps of the Plain Language Guide's section 2, in the Guide's own words (frame v0.6, section 6.2): step 1 open,
    each other step behind the browser's own disclosure control, so that it works without scripts."""
    rel = f'{CURRENT}/florida-data-centers'
    g = (PUB / 'files' / rel / 'guide' / guide_name(rel)).read_text(encoding='utf-8')
    sec = g[g.index('## 2. The instruments, in the order a county would use them'):g.index('### The two methodology tests')]
    parts = re.split(r'(?m)^### ', sec)[1:]
    steps = [p for p in parts if p.startswith('Step ')]
    track = [p for p in parts if p.startswith('Outside the county')]
    assert len(steps) == 8 and len(track) == 1, (len(steps), len(track))
    out = ['<ol class="stepper theirs">']
    for n, p in enumerate(steps, 1):
        head, _, body = p.partition('\n')
        title = re.sub(r'^Step \d+\. ', '', head.strip())
        assert title != head.strip(), f'step {n}: its heading does not begin "Step {n}."'
        opt = ' class="opt"' if title.startswith('Optional') else ''
        text = md_blocks(body.split('\n'))
        if n == 1:
            out.append(f'<li{opt}><div class="stepcard"><h3>{html.escape(title)}</h3><div class="body">{text}</div></div></li>')
        else:
            out.append(f'<li{opt}><details open data-fold><summary>{html.escape(title)}</summary><div class="body">{text}</div></details></li>')
    out.append('</ol>')
    thead, _, tbody = track[0].partition('\n')
    first = [l for l in tbody.split('\n') if l.strip()][0]
    note = file_note(rel, 'guide', guide_name(rel))
    out.append(f'<div class="card community"><h3 class="theirs">{html.escape(thead.strip())}</h3><p class="muted"><span class="theirs">{html.escape(first)}</span> '
               f'<a href="{root}files/{rel}/guide/{guide_name(rel)}">Read it in the Plain Language Guide</a> <span class="nb">{html.escape(note)}</span></p></div>')
    return '\n'.join(out)


NUMWORD = {1: 'One', 2: 'Two', 3: 'Three', 4: 'Four', 5: 'Five', 6: 'Six', 7: 'Seven', 8: 'Eight', 9: 'Nine'}


def home_items_heading(root, index):
    s = saved_screen()
    return f'<h3>{NUMWORD[len(s["items"])]} of the {sum(len(i) for _, i in cr_allowed())} items allowed on the public record</h3>'


PASSING = ('Works', 'Works with a condition', 'Fits provisionally')   # the Screen's labels for an item that passes its test (in its source, "Passes" and "Passes with proviso"); Home's line on its cards says all of them pass


def home_items_note(root, index):
    """The project says that it chose the cards, that all of them pass the In-Kind test, and that they are examples, not a ranking (run 19, M1; run 22; run 24;
    decision sheet 16, S3 C and S6 A). "The In-Kind test" is the Screen's own name for the test its labels report."""
    items = saved_screen()['items']
    other = [i['name'] for i in items if i['verdict'] not in PASSING]
    if other:
        sys.exit(f'src/screen_saved.json: Home says that all its items pass the In-Kind test, and "{other[0]}" does not; the line in build.py (home_items_note) changes only with the founder\'s answer (decision sheet 16, S3)')
    return f'<p>This project chose these {NUMWORD[len(items)].lower()}, all of which pass the In-Kind test, as examples, not a ranking.</p>'


def state_items(key, settled):
    """One state's options, from src/state_items.json: those its law allows in at least one place, or those whose every place is still an open question."""
    s = json.loads((SRC / 'state_items.json').read_text(encoding='utf-8'))['states'][key]; e = html.escape
    rows = [i for i in s['items'] if bool(i['allowed']) == settled]
    heads = ['Item'] + (['Allowed through'] if settled else []) + ['Not settled', 'Barred by law as']
    cells = lambda i: ''.join(f'<td class="theirs">{e(i[k]) or "&#8203;"}</td>' for k in (('allowed',) if settled else ()) + ('open', 'barred'))
    return (f'<p class="muted">{len(rows)} items</p><div class="scroll wide"><table class="ledger"><thead><tr>' + ''.join(f'<th scope="col">{h}</th>' for h in heads) + '</tr></thead><tbody>'
            + ''.join(f'<tr><td><span class="what theirs">{e(i["item"])}</span></td>{cells(i)}</tr>' for i in rows) + '</tbody></table></div>')


def home_labels(root, index):
    """The Screen's own lines on what passing its test means, with a link to its explanation of the labels (run 19, S1; frame v0.6, section 6.1)."""
    s = saved_screen(); lg = s['legend']; e = html.escape
    return f'<p class="labels theirs">{e(lg["passing"])} <a href="{e(s["source"]["page"])}#{lg["anchor"]}">{e(lg["heading"])}</a></p>'


def home_law_line(root, index):
    """The count, which is this page's own, and then the State-law label and its line as the Screen words them (run 19, S2)."""
    s = saved_screen(); lg = s['legend']['state_law']; e = html.escape
    return (f'<p class="law">{s["counts"]["state_law_does_not_allow"]} of the {s["counts"]["items"]} items are labeled '
            f'<span class="vd no theirs">{e(lg["label"])}</span> <span class="theirs">{e(lg["line"])}</span></p>')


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


def ledger_screen(root, index):
    ver = re.search(r'(Version \d+ \w+ \d{4})', saved_screen()['version_line']).group(1)
    return f'<span class="theirs">{html.escape(ver)}</span>'


def home_all_link(root, index):
    """Home's link to the page with every item (frame v0.6, section 5, row 2). The number is the Screen's count, not typed."""
    return f'<a class="btn btn-2" href="{root}could-receive/{index}">All {sum(len(i) for _, i in cr_allowed())} allowed items</a>'


# The page What communities could receive (frame v0.6, sections 4 and 6.1; decision sheet 17, T4): the Screen's words as saved by tools/save_screen_words.py
# under the key "page" of src/screen_saved.json, in the Screen's own order. The check holds every quoted word to that copy.
def cr_page():
    p = saved_screen()['page']
    if [i['name'] for i in p['groups'][3]['items']] != [i['name'] for i in p['law']['groups'][0]['items']]:
        sys.exit('src/screen_saved.json: the cards State law does not allow are not the items of the law section\'s first group; the page shows them there only')
    return p


def cr_caution(root, index):
    return f'<p class="muted read theirs">{html.escape(cr_page()["caution"])}</p>'


def cr_standards(root, index):
    """The standards every project must meet, by their names, as the Screen opens its list of them; the full text of each is on the Screen and in the model documents."""
    s = saved_screen(); st = cr_page()['standards']; e = html.escape
    first, rest = st['lead'].split('. ', 1)
    if first + '.' != s['county_line']:
        sys.exit('src/screen_saved.json: the standards\' paragraph no longer opens with the county line')
    return (f'<p class="eyebrow theirs">{e(st["summary"])}</p><h2 class="theirs">{e(first)}.</h2><p class="lead theirs">{e(rest)}</p>'
            '<ul>' + ''.join(f'<li class="theirs">{e(n)}</li>' for n in st['names']) + '</ul>'
            f'<p class="theirs">{e(st["numbers"])}</p><p class="muted theirs">{e(st["evidence"])}</p>'
            f'<p><a href="{e(s["source"]["page"])}">Each standard in full, on the public record</a></p>')


def cr_allowed():
    """The items the page shows: those that pass the In-Kind test, in the Screen's group of drafted items and in its other items allowed (the founder's request of
    18 November 2026, 16:03: the page shows what is allowed; what was set aside, what fails and what State law does not allow are left to the Screen)."""
    g = cr_page()['groups']
    return [(g[0]['title'], [i for i in g[0]['items'] if i['verdict'] in PASSING]), ('Other items allowed', [i for i in g[2]['items'] if i['verdict'] in PASSING])]


def cr_jump(root, index):
    e = html.escape
    links = [(f'#g{n}', t, len(i)) for n, (t, i) in enumerate(cr_allowed(), 1)]
    return '<ul>' + ''.join(f'<li><a href="{h}"><span class="theirs">{e(t)}</span> ({c})</a></li>' for h, t, c in links) + '</ul>'


def cr_groups(root, index):
    """The cards of the items allowed in Florida, in the Screen's groups and order. The items State law does not allow are under the law (cr_law), in its words."""
    e = html.escape; out = []
    for n, (title, items) in enumerate(cr_allowed(), 1):   # each group folds, to help with scrolling (the founder's request of 18 November 2026, 16:03)
        mark = ' class="theirs"' if n == 1 else ''
        out.append(f'<details class="grp" id="g{n}" open data-fold><summary><h3><span{mark}>{e(title)}</span> ({len(items)})</h3></summary>'
                   '<div class="items">' + '\n'.join(item_card(it, page=True) for it in items) + '</div></details>')
    return '\n'.join(out)


def cr_law(root, index):
    L = cr_page()['law']; e = html.escape
    out = [f'<h2 class="theirs">{e(L["title"])}</h2><p class="read theirs">{e(L["intro"])}</p><p class="read theirs">{e(L["describes"])}</p>']   # the record's count line counts across its project types, so it is left out (run 26, Should fix 8)
    out.append('<div class="card">')   # one card for both groups, so that the short one does not stand as a tall empty box beside the long one
    for g, cls in zip(L['groups'], ('no', 'na')):
        out.append(f'<h3><span class="vd {cls} theirs">{e(g["title"])}</span> ({g["count"]})</h3><p class="muted theirs">{e(g["note"])}</p><ul>'
                   + ''.join(f'<li><p class="theirs"><strong>{e(i["name"])}</strong></p>' + (f'<p class="theirs">{e(i["would"])}</p>' if i['would'] else '') + '</li>' for i in g['items'])
                   + '</ul>')
    return '\n'.join(out + ['</div>', f'<p><a href="{e(saved_screen()["source"]["page"])}">The details of each, on the public record</a></p>'])


def cr_not(root, index):
    s = saved_screen(); n = cr_page()['not_this']; e = html.escape
    d = cr_page()['descriptions']
    return (f'<div class="gaps"><h2 class="theirs">{e(n["title"])}</h2><p class="theirs">{e(n["text"])}</p>'
            f'<p class="theirs"><strong>{e(d["title"])}.</strong> {e(d["text"])}</p><p>No benefits under these model instruments have been delivered anywhere yet.</p></div>')


# The design of December 2026 (the founder's approval of 17 December 2026): the pieces its pages share. No state and no kind of project leads: states, then kinds, each in alphabetical order.
PETAL = 'M62.27 -163.35L0 -320.97L-62.27 -163.35L-8.65 -27.64L0 -46.18L8.65 -27.64Z'   # one petal of the mark, as in the brand kit
KINDS = [('Automated manufacturing', 'FACTORY', '#manufacturing'), ('Data centers', 'CHIP', ''), ('Logistics', 'TRUCK', '#logistics')]
STATES = [(s, s.lower().replace(' ', '-')) for s in dict.fromkeys(s for _, s, _ in EDITIONS)]


def shapes():
    return json.loads((SRC / 'shapes.json').read_text(encoding='utf-8'))


def star(cls, colored=False):
    """The eight petals: each in its own brand color on the home page's opening, in the text color elsewhere. The colors carry no meaning."""
    return f'<svg class="{cls}" viewBox="-325 -325 650 650" aria-hidden="true" focusable="false">' + ''.join(
        f'<path{f""" class="c{i + 1}" """.rstrip() if colored else ""} d="{PETAL}" transform="rotate({i * 45})"/>' for i in range(8)) + '</svg>'


def state_shape(slug):
    s = shapes()['states'][slug]
    return f'<svg class="shape" viewBox="{s["box"]}" aria-hidden="true" focusable="false"><path d="{"".join(s["paths"])}"/></svg>'


def set_key(state, kind):
    want = 'data' if kind == 'Data centers' else 'automated'
    return next(k for k, s, n in EDITIONS if s == state and n.startswith(want))


def set_link(root, index, state, kind, anchor, text=None, cls=''):
    """A link to one state's set for one kind of project. Automated manufacturing and logistics share a set, each at its own heading."""
    say = text or kind
    more = f', {state}' if not text else f': {kind}, {state}'
    return f'<a{f""" class="{cls}" """.rstrip() if cls else ""} href="{root}materials/{set_key(state, kind)}/{index}{anchor}">{say}<span class="vh">{more}</span></a>'


def state_cards(root, index):
    return '<div class="g3">' + '\n'.join(
        f'<div class="pane">{state_shape(slug)}<h3>{state}</h3>' + ''.join(set_link(root, index, state, k, a) for k, _, a in KINDS)
        + f'<a class="last" href="{root}could-receive/{slug}/{index}">What a community could receive<span class="vh"> in {state}</span></a></div>' for state, slug in STATES) + '</div>'


def state_doors(root, index, word):
    return '<div class="g3 doors">' + '\n'.join(
        f'<a class="pane" href="{root}could-receive/{slug}/{index}">{state_shape(slug)}<b>{state}</b><span>{word}</span></a>' for state, slug in STATES) + '</div>'


SHARES = [('A share of the plant\'s capacity', 'Held in reserve each year for public and nonprofit recipients: food, other essential goods, or parts for their own programs.'),
          ('A share of the computing', 'For residents, schools, libraries, researchers, nonprofits and small businesses, hosted by an institution that already runs computing. Or money in its place.'),
          ('A share of storage and deliveries', 'Space, delivery runs and loads, held in reserve each year for public and nonprofit recipients: food and other essential goods.')]


def share_cards(root, index):
    """One example for each kind of project. The model text for each is in all three states' sets (the note to the Core of 17 December 2026)."""
    return '<ul class="g3 share">' + '\n'.join(f'<li>{icon(ic)}<em>{k}</em><h3>{a}</h3><p>{b}</p></li>' for (k, ic, _), (a, b) in zip(KINDS, SHARES)) + '</ul>'


PLACES = [('STD', 'Standards', 'Rules every project must meet. Never traded for anything.'), ('ITEM', 'Fee or agreement', 'Pays for an impact that the county\'s own study measures.'),
          ('LEASE', 'Public land lease', 'Full cash rent first. Some rent in kind can come on top.'), ('PRIV', 'Private agreement', 'Between a developer and a community group. The county is not a party.')]


def places(root, index):
    return '<ul class="places">' + '\n'.join(f'<li><span>{icon(k)}</span><h3>{a}</h3><p>{b}</p></li>' for k, a, b in PLACES) + '</ul>'


# One passage from each state and each kind of project, cut from the hosted files word for word: the file, its heading, its first words and its last.
SAMPLES = [('Model Data Center Standards Ordinance, Florida', 'florida-data-centers/instruments/Model_Data_Center_Standards_Ordinance_v3_16_clean.txt', 'Sec. 10(a) Testing hours.',
            'Except during an Emergency, no standby or emergency generator, turbine, or engine at a Covered Facility shall be operated,', 'excluding holidays on which County offices are closed.'),
           ('Model Ground Lease, Logistics Edition, Georgia', 'georgia-logistics-manufacturing/instruments/Model_Ground_Lease_Logistics_Edition_Georgia_v0_16.md', 'Section 4.7A Standing Share.',
            'Where the Board elects it in the minimum lease terms of the solicitation, the Tenant shall deliver,', 'states, on its terms.'),
           ('Model Community Benefits Agreement, Manufacturing Edition, South Carolina', 'south-carolina-logistics-manufacturing/instruments/Model_Community_Benefits_Agreement_Manufacturing_Edition_South_Carolina_v0_13.md', 'Section 7.4 Training equipment.',
            'Not later than [__] months after vertical construction of the first building of the Project commences, the Developer shall deliver to', 'for [__] years.')]


def samples(root, index):
    out = []
    for title, file, head, first, last in SAMPLES:
        t = (PUB_FILES / CURRENT / file).read_text(encoding='utf-8')
        assert t.count(first) == 1, f'{file}: the sample\'s first words are there {t.count(first)} times'
        i = t.index(first); j = t.index(last, i) + len(last)
        assert j - i < 900, f'{file}: the sample runs {j - i} characters'
        words = re.sub(r'(\[[^\]]*\])', r'<mark>\1</mark>', html.escape(' '.join(t[i:j].split()), quote=False))
        out.append(f'<div class="sheet"><h3>{title}</h3><p><b>{head}</b> <span>{words}</span></p></div>')
    return '<div class="g3">' + '\n'.join(out) + '</div>'


def pick_table(root, index):
    """Three states by three kinds of project, each cell a link."""
    def cell(state, kind, anchor):
        n = versions_in(set_key(state, kind))
        return f'<td>{set_link(root, index, state, kind, anchor)}<span>{n} documents{"" if kind == "Data centers" else ", one set for both"}</span></td>'
    return ('<table class="pick"><thead><tr><th scope="col">State</th>' + ''.join(f'<th scope="col">{k}</th>' for k, _, _ in KINDS) + '</tr></thead><tbody>'
            + '\n'.join(f'<tr><th scope="row">{state_shape(slug)}{state}</th>' + ''.join(cell(state, k, a) for k, _, a in KINDS) + '</tr>' for state, slug in STATES) + '</tbody></table>')


# What each set holds, by kind of project: checked against every set's own list when the page is made.
IN_SET = [('Standards Ordinance', 'Rules every project of a given size must meet', 'Standards Ordinance', 0, 1, 1),
          ('Procedure and Records Kit', 'The forms staff use', 'Procedure and Records Kit', 0, 1, 1),
          ('Impact Fee Ordinance', 'A fee only for what a study supports', 'Impact Fee Ordinance', 0, 1, 0),
          ('Incentive Conditions Agreement', 'Conditions on an incentive a county has already decided to grant', 'Incentive Conditions', 1, 0, 1),
          ('Development Agreement', 'Between county and developer, for mitigation only', 'Development Agreement', 1, 1, 1),
          ('Ground Lease', 'For land the county or city owns', 'Ground Lease', 1, 1, 1),
          ('Community Benefits Agreement', 'Private. No county or city is a party', 'Community Benefits Agreement', 1, 1, 1),
          ('Impact Study Outline', 'What the study measures, and how', 'Outline', 1, 1, 1),
          ('Plain Language Guide', 'What each document does, without the legal wording', 'Plain Language Guide', 1, 1, 1)]


def set_table(root, index):
    """Stops if a set's own list does not hold what the table says it holds, or holds what the table says it does not."""
    for key, _, name in EDITIONS:
        have = ' | '.join(d['name'] for d in versioned(release_json(key)))
        dc = name == 'data centers'
        for a, _, word, am, d_, lo in IN_SET:
            want = bool(d_) if dc else bool(am or lo)
            assert (word in have) == want, f'{key}: the table of what is in each set says {a!r} is {"in" if want else "not in"} it'
    yes = star('yes') + '<span class="vh">Yes</span>'
    rows = ''.join(f'<tr><th scope="row">{a.replace("Development", "Develop&shy;ment")}<span>{d}</span></th>' + ''.join(f'<td>{yes if v else "None"}</td>' for v in vs) + '</tr>' for a, d, _, *vs in IN_SET)
    return ('<table class="inset"><thead><tr><th scope="col">Document</th>' + ''.join(f'<th scope="col">{k.replace("Automated manufacturing", "Auto&shy;mated manu&shy;facturing")}</th>' for k, _, _ in KINDS)
            + f'</tr></thead><tbody>{rows}</tbody></table>')


def releases_list(root, index):
    days = [(CURRENT, current_day())] + [(r['release'], f'{day_short(r["published"])} {r["published"][:4]}') for r in sorted(earlier_json(), key=lambda r: r['published'], reverse=True)]
    return '<dl class="rels">' + ''.join(f'<dt>{a}</dt><dd>{b}</dd>' for a, b in days) + '</dl>'


def big_numbers(root, index):
    """The same for every state and kind: what exists, in four figures, each with its source."""
    n = sum(versions_in(k) for k, _, _ in EDITIONS)
    figs = [(n, f'documents in Release {CURRENT}, published {current_day()}', f'materials/{index}'), (len(STATES), 'states: Florida, Georgia and South Carolina', f'materials/{index}'),
            (len(KINDS), 'kinds of project: automated manufacturing, data centers and logistics', f'materials/{index}'), (0, 'gifts, grants or fees received so far', f'funding/{index}')]
    return '<ul class="big">' + ''.join(f'<li><b>{n}</b><a href="{root}{h}">{t}</a></li>' for n, t, h in figs) + '</ul>'


def kind_cards(root, index, state):
    def line(kind):
        n = versions_in(set_key(state, kind))
        other = {'Automated manufacturing': 'logistics', 'Logistics': 'automated manufacturing'}.get(kind)
        what = 'Agreements and leases' if kind == 'Automated manufacturing' else 'Standards, agreements and leases'
        return f'{what}, in a set of {n} documents{f" shared with {other}" if other else ""}.'
    return '<ul class="g3 kinds">' + '\n'.join(f'<li>{icon(ic)}<h3>{k}</h3><p>{line(k)}</p>{set_link(root, index, state, k, a, "Open the set")}</li>' for k, ic, a in KINDS) + '</ul>'


PLACE_OF = {'A private agreement': ('p4', 'Private agreement'), 'A lease of public land': ('p3', 'Public land lease'), 'Mitigation': ('p2', 'Mitigation'),
            'Mitigation (a one-time contribution only)': ('p2', 'Mitigation, one time only')}


def place_tags(pairs):
    return '<p class="where-to">' + ''.join(f'<span class="{c}">{t}</span>' for c, t in pairs) + '</p>'


def allowed_list(root, index, slug):
    """One state's items allowed in at least one place, each with the places, from src/state_items.json."""
    s = json.loads((SRC / 'state_items.json').read_text(encoding='utf-8'))['states'][slug]
    rows = [i for i in s['items'] if i['allowed']]
    def tags(i):
        return place_tags([PLACE_OF[p[0].upper() + p[1:]] for p in i['allowed'].split('; ')])
    return '<ul class="could">' + '\n'.join(f'<li><h3 class="theirs">{html.escape(i["item"])}</h3>{tags(i)}</li>' for i in rows) + '</ul>'


def allowed_count(slug):
    s = json.loads((SRC / 'state_items.json').read_text(encoding='utf-8'))['states'][slug]
    return sum(bool(i['allowed']) for i in s['items']), len(s['items'])


# Florida's items in short, in the Screen's order: its name for each, this site's own short name and line, and where it goes. The full card of each is under them, in the Screen's words.
FL_SHORT = [('Emergency power for county facilities', 'Emergency power for county facilities', "Lights, cooling and radios at emergency facilities the county's study names, if the grid goes down for days.", 'c'),
            ('Dark fiber to schools, colleges and clinics', 'Dark fiber to schools, colleges and clinics', 'For a school, college or clinic near the route. Not internet service to homes.', 'p'),
            ('Civic Compute Allocation', 'Civic Compute Allocation', 'Computing time, hosted by an institution that already runs computing.', 'pl'),
            ('Right to take recovered heat', 'Recovered heat', 'Little on day one. It could help if a heat user moves in close by.', 'p'),
            ('Waste heat for a community greenhouse', 'Heat for a community greenhouse', 'Locally grown produce or seedlings, and possibly jobs or training.', 'p'),
            ('Descendant access to a burial ground on the site', 'Access to a burial ground on the site', 'For relatives, at set hours or at other times with notice.', 'p'),
            ('Public access to a historic resource on the site', 'Visits to a historic place on the site', 'Set days to see a historic building, site or landscape.', 'p'),
            ('Shade trees beyond the tree code', 'Shade trees beyond the tree code', 'Shadier, cooler schoolyards and community grounds.', 'p'),
            ('Invasive plant control on neighboring public conservation land', 'Invasive plant control on public conservation land', 'More of a neighboring preserve treated each year.', 'p'),
            ('Habitat restoration beyond required mitigation', 'Habitat restoration beyond required mitigation', 'Damaged wetlands or woods restored, then protected.', 'p'),
            ('Backup power and communications at schools and community facilities', 'Backup power at schools and community facilities', 'Power for critical needs, for a set time during an outage.', 'p'),
            ('Efficiency and storm hardening of public buildings', 'Stronger public buildings', 'A school or other public building better protected from storms, and cheaper to run.', 'p'),
            ('Site, power and data line for public environmental sensors', 'A site for public environmental sensors', 'Rain, flood, weather or air readings open to the public.', 'p'),
            ('Harvested stormwater for irrigation', 'Stormwater for irrigation', "A school field or park watered from the project's pond.", 'pb'),
            ('Fire break and burn-crew access next to a preserve', 'Fire breaks beside a preserve', 'Burns stay on schedule, which lowers the risk of a large wildfire nearby.', 'p'),
            ('Conservation easement beyond required buffers', 'Land conserved beyond required buffers', 'Woods, wetlands or fields near the site kept undeveloped.', 'p'),
            ('Free space and connections for a nonprofit internet exchange', 'Space for a nonprofit internet exchange', "Local traffic can stay local, which can lower networks' costs.", 'p')]
FL_PLACE = {'p': ('p4', 'Private agreement'), 'c': ('p2', 'County fee or agreement'), 'l': ('p3', 'Public land lease'), 'b': ('p2', 'County purchase, for a county site')}


def florida_list(root, index):
    names = [i['name'] for _, g in cr_allowed() for i in g]
    assert [x[0] for x in FL_SHORT] == names, f'build.py: FL_SHORT does not name the Screen\'s allowed items in its order: {names}'
    return '<ul class="could">' + '\n'.join(f'<li><h3>{html.escape(n)}</h3><p>{html.escape(d)}</p>{place_tags([FL_PLACE[x] for x in k])}</li>' for _, n, d, k in FL_SHORT) + '</ul>'


STATUS_NAMES = [('paused', 'Paused'), ('ban', 'Bans data centers'), ('pending', 'Vote pending'), ('none', 'No pause or ban found'), ('unchecked', 'Not yet checked')]


def florida_map(root, index):
    """Each Florida county by its status on data centers, as the Screen had it on the day read (src/shapes.json): told apart by pattern as well as color."""
    d = shapes(); st = d['florida_status']; paths = d['states']['florida']['paths']
    assert len(paths) == len(st['counties']) == 67
    ver = re.search(r'(Version \d+ \w+ \d{4})', saved_screen()['version_line']).group(1)
    assert ver == st['screen_version'], f'src/shapes.json holds the map of {st["screen_version"]}, and the saved words are of {ver}; run tools/save_screen_map.py'
    by = {k: [p for p, (_, s) in zip(paths, st['counties']) if s == k] for k, _ in STATUS_NAMES}
    pats = ('<defs><pattern id="pt-paused" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V8" stroke-width="2"/></pattern>'
            '<pattern id="pt-pending" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3.5" cy="3.5" r="1.3"/></pattern>'
            '<pattern id="pt-ban" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M0 0L8 8M8 0L0 8" stroke-width="1.4"/></pattern>'
            '<pattern id="pt-unchecked" width="8" height="6" patternUnits="userSpaceOnUse"><path d="M1 3H5" stroke-width="1.4"/></pattern></defs>')
    over = lambda k, shape: '' if k == 'none' else shape.replace('/>', f' fill="url(#pt-{k})"/>')
    body = ''.join(f'<path class="s-{k}" d="{"".join(by[k])}"/>' + over(k, f'<path d="{"".join(by[k])}"/>') for k, _ in STATUS_NAMES)
    box = '<rect width="26" height="26"/>'
    legend = '<ul class="legend">' + ''.join(f'<li><svg viewBox="0 0 26 26" aria-hidden="true" focusable="false">{box.replace("<rect", f"""<rect class="s-{k}" """.rstrip())}{over(k, box)}</svg><b>{len(by[k])}</b> {t}</li>' for k, t in STATUS_NAMES) + '</ul>'
    return (f'<div><h2>What each Florida county has done on data centers</h2><p>Unincorporated areas only. County status as of {st["status_as_of"]}.</p>{legend}'
            f'<p><a href="{screen_words()["address"]}">Look up a county</a></p></div>'
            f'<svg class="flmap" viewBox="{d["states"]["florida"]["box"]}" role="img" aria-label="Map of Florida\'s 67 counties by status; the counts are in the list beside it.">{pats}{body}</svg>')


MAKERS = {'star': lambda r, i: star('petals'), 'star8': lambda r, i: star('petals', colored=True), 'state-cards': state_cards, 'state-lists': lambda r, i: state_doors(r, i, 'See the list'), 'state-pages': lambda r, i: state_doors(r, i, 'Open the page'),
          'share-cards': share_cards, 'places': places, 'samples': samples, 'pick-table': pick_table, 'set-table': set_table, 'releases-list': releases_list, 'big-numbers': big_numbers,
          'florida-list': florida_list, 'florida-map': florida_map, **{f'shape-{k}': (lambda r, i, k=k: state_shape(k)) for _, k in STATES}, **{f'kinds-{k}': (lambda r, i, s=s: kind_cards(r, i, s)) for s, k in STATES},
          **{f'list-{k}': (lambda r, i, k=k: allowed_list(r, i, k)) for k in ('georgia', 'south-carolina')}, **{f'count-{k}': (lambda r, i, k=k: str(allowed_count(k)[0])) for k in ('georgia', 'south-carolina')},
          **{f'unsettled-{k}': (lambda r, i, k=k: str(allowed_count(k)[1] - allowed_count(k)[0])) for k in ('georgia', 'south-carolina')},
          **{f'checked-{k}': (lambda r, i, k=k: json.loads((SRC / 'state_items.json').read_text(encoding='utf-8'))['states'][k]['checked']) for k in ('georgia', 'south-carolina')}, **{f'items-{k}-{w}': (lambda r, i, k=k, w=w: state_items(k, w == 'allowed')) for k in ('georgia', 'south-carolina') for w in ('allowed', 'open')}, 'ledger-screen': ledger_screen, 'home-release': home_release, 'editions-table': editions_table, 'editions-records': editions_records, 'guides-data-centers': lambda r, i: guide_links(r, i)(''), 'guides-logistics': lambda r, i: guide_links(r, i)('logistics'), 'guides-manufacturing': lambda r, i: guide_links(r, i)('manufacturing'), 'home-homes': home_homes, 'home-diagram': home_diagram,
          'home-items': home_items, 'home-numbers': home_numbers, 'guide-steps': guide_steps,
          'releases': releases_table,
          'home-items-heading': home_items_heading, 'home-law-line': home_law_line, 'home-items-note': home_items_note, 'home-labels': home_labels, 'releases-heading': releases_heading,
          'home-all-link': home_all_link, 'cr-caution': cr_caution, 'cr-standards': cr_standards, 'cr-jump': cr_jump, 'cr-groups': cr_groups, 'cr-law': cr_law, 'cr-not': cr_not}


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
                f'<span class="meta">({fmt}, {kb} KB)</span>')

    items_of = data['instruments'] + data['guide']

    def docs(items, record):
        if not items: return ''
        out = ['<ul class="rdocs theirs">']
        for d in items:
            r = d.get('record', record)
            v = d['version']
            ver = f' <span class="ver">{"" if v.startswith("Release") else "version "}{e(v)}</span>' if v else ''
            copies = ''.join(f'<li>{link(r, f["file"], f["label"], f.get("name", d["name"]))}</li>' for f in d['files'])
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
    for kind in ('manufacturing', 'logistics', 'both'):
        kinds[f'kind_{kind}'] = '\n'.join(f'<p class="eyebrow">{RECORD_NAME[r]}</p>\n' + docs([d for d in data[r] if d.get('kind') == kind], r)
                                          for r in ('instruments', 'guide') if any(d.get('kind') == kind for d in data[r]))
    fixes = NOTICES['corrections'].get(rel, {})
    return {**kinds, 'corrections': '\n'.join(f'<p class="notice theirs">{e(fixes[k], quote=False)}</p>' for k in ('instruments', 'guide') if k in fixes),
            'records': records, 'begin': begin, 'instruments': docs(data['instruments'], 'instruments'),
            'guide': docs(data['guide'], 'guide'), 'shared': docs(data['shared'], 'instruments'),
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
    return re.sub(r'(?<!download )href="((?:\.\./)*|/)files/(' + REL + r')/(instruments|guide)/([^"/]+\.(?:md|txt))"',
                  lambda m: f'href="{m.group(1)}{reader_path(m.group(2), m.group(3), html.unescape(m.group(4)))}{index}"', body)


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

    def heading(level, inner):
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
            heading(min(6, len(m.group(1)) + 1), doc_inline(m.group(2))); i += 1; continue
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


BYLINE_FILE, BYLINE_SHOWN = 'Prepared by Timothy Smith · ', 'Prepared by In-Kind Standard · '   # a release file's byline, and as its reader page shows it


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
            # The founder's choice of 24 November 2026 (option 2): each byline shows the project's name in place of his, and the page says so; the hosted file
            # is unchanged, its license lines included. The next release of each document carries the project's name itself.
            text = q.read_text(encoding='utf-8'); named = BYLINE_FILE in text
            body_html, heads = doc_render(text.replace(BYLINE_FILE, BYLINE_SHOWN), plain=name in PLAIN_FILES)
            top = min((l for l, _, _ in heads), default=2)
            ver = '' if not version else (f'{version}' if version.startswith('Release') else f'Version {version}')
            sub = ' · '.join(x for x in (label, ver) if x)
            kb = max(1, round(f['size'] / 1000))
            fmt = FORMATS[pathlib.PurePosixPath(name).suffix]
            body = (f'<section class="phead">\n{mark_svg("wm")}\n<div class="wrap">\n'
                    f'<p class="crumbs"><a href="{root}{index}">Home</a> / <a href="{root}materials/{index}">Model documents</a> / '
                    f'<a href="{root}materials/{rel}/{index}">{release_name(rel)}</a></p>\n'
                    f'<p class="eyebrow">{release_name(rel)} · {RECORD_NAME.get(record, record)}</p>\n'
                    f'<h1><span class="theirs">{e(doc)}</span></h1>\n'
                    + (f'<p class="lead">{e(sub)}</p>\n' if sub else '') +
                    f'<p class="muted read">The text below is the release\'s file, set out for reading{", with the project" + chr(39) + "s name in place of the founder" + chr(39) + "s in its byline" if named or rel not in EDITION else ""}. Not legal advice.</p>\n'
                    f'<div class="actions"><a class="btn" download href="{root}files/{rel}/{record}/{e(name)}"><span>Download the file <span class="nb">({fmt}, {kb} KB)</span></span></a>'
                    f'<a class="btn btn-2" href="{root}materials/{rel}/{index}">Every document in {'Release ' + rel if rel not in EDITION else 'this edition'}</a></div>\n'
                    f'</div>\n</section>\n'
                    f'<section class="sec">\n<div class="wrap">\n'
                    f'<article class="doc theirs{" has-toc" if len([h for h in heads if h[0] <= top + 1]) >= 2 else ""}" data-source="files/{rel}/{record}/{e(name)}">\n'
                    f'{doc_contents(heads, top)}<section class="doc-body">\n{body_html}\n</section>\n</article>\n</div>\n</section>')
            shared_title = rel in EDITION and (doc.startswith('About ') or name in {f_['file'] for d_ in release_json(rel)['shared'] for f_ in d_['files']})   # a file that both of a state's editions hold, under one name
            meta = {'title': f'{doc}' + (f', {label.lower()}' if label else ''), 'tab': doc + (f' ({label.lower()})' if label else '') + (f', {EDITION[rel][0]}' + (f': {EDITION[rel][1]}' if shared_title else '') if rel in EDITION else ''), 'path': path,
                    'description': f'{doc}, from {release_name(rel)}, of In-Kind Standard\'s model documents, to read here or download.',
                    'updated': READER_UPDATED[rel.split('/')[0]], 'budget': '0'}
            yield meta, body


def funding_version(name='funding-statement.html'):
    """The funding statement's version and date, as its own first line gives them (\"Working draft · Version 0.5 · 12 November 2026 · Released\"), so that no date of another project's release is typed on a page."""
    t = (SRC / 'released' / 'nonprofit' / ('Website_2026-12-17f' if name.startswith('how-') else 'Website_2026-12-17c') / name).read_text(encoding='utf-8')
    m = re.search(r'<em>[^<]*· Version (\d+\.\d+) · (\d{1,2} [A-Z][a-z]+ 20\d\d) ·[^<]*</em>', t)
    assert m, "the funding statement's first line is not in the form this build reads"
    return f'Version {m.group(1)}, {m.group(2)}'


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
        parts.append(part)
    return '<div class="theirs released">\n' + ''.join(parts) + '</div>'


STAND_IN = '\x00released text\x00'   # stands in for another project's released text while the page's own links are given their addresses


LABELED = ('Florida', 'Georgia', 'South Carolina', 'What we offer', 'What we never do', 'Data centers', 'Logistics and manufacturing', 'When', 'Next', 'Allowed through', 'Not settled', 'Barred by law as')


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
    return page[:span.start()] + re.sub(r'<a\b[^>]*>', one, span.group(0)) + page[span.end():]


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
    body = body.replace('{{gaps}}', GAPS_NOTICE).replace('{{review}}', REVIEW['sentence']).replace('{{review:after}}', REVIEW['after'])
    words = screen_words()
    body = re.sub(r'\{\{screen:(title|opening|address)\}\}', lambda m: e(words[m.group(1)]), body)
    # The note stays on one line where there is room, and a mark of punctuation that follows it stays with it.
    body = re.sub(r'\{\{file:(' + REL + r')/(instruments|guide)/([^}]+)\}\}([.,;:]?)', lambda m: '<span class="nb">' + e(file_note(m.group(1), m.group(2), m.group(3))) + m.group(4) + '</span>', body)
    body = re.sub(r'\{\{doi:(' + REL + r')/(instruments|guide)\}\}', lambda m: record_doi(m.group(1), m.group(2)), body)
    body = re.sub(r'\{\{alldoi:(' + REL + r')/(instruments|guide)\}\}', lambda m: record_doi(m.group(1), m.group(2), 'conceptdoi'), body)
    body = re.sub(r'\{\{published:(' + REL + r')\}\}', lambda m: published(m.group(1)), body)
    body = re.sub(r'\{\{zenodoread:(' + REL + r')\}\}', lambda m: zenodo_read(m.group(1)), body)
    body = body.replace('{{funding:version}}', funding_version()).replace('{{works:version}}', funding_version('how-in-kind-standard-works.html'))
    body = re.sub(r'\{\{make:([\w-]+)\}\}', lambda m: MAKERS[m.group(1)](root, index), body)
    body = re.sub(r'\{\{icon:(\w+)\}\}', lambda m: icon(m.group(1)), body)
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
        assert path == '' and body.count('{{byline}}') == 1, f'{path!r}: the byline is placed once, on the home page only'
        body = body.replace('{{byline}}', unbroken(BYLINE))
    body = reader_links(body, local)
    title = meta['title']
    fill = {
        'body': body,
        'mark': mark_svg(),
        'title_tag': e(title if not path else f'{meta.get("tab", title)} · In-Kind Standard'),
        'description': e(meta['description'], quote=True),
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
    if path.startswith('read/'):   # the reader pages' own style sheet, after the site's
        out = out.replace('assets/site.css">', 'assets/site.css">\n<link rel="stylesheet" href="' + root + 'assets/read.css">', 1)
    out = print_addresses(out, path)
    if kept:
        assert out.count(STAND_IN) == 1, f'{path}: the released text is not placed once'
        out = out.replace(STAND_IN, kept)
    assert STAND_IN not in out and '{{' not in out, f'{path}: unfilled placeholder'
    if not path.startswith('read/'): out = column_labels(out)
    return out


def edition_pages():
    """The page of each edition of the current release, from one text (src/edition.html) and the edition's own data."""
    page = SRC / 'edition.html'
    for key, state, kinds in ALL_EDITIONS:
        meta, body = read_page(page)
        data = release_json(key); fill = {'state': state, 'kinds': kinds, 'kinds_cap': kinds[0].upper() + kinds[1:], 'key': key, 'title': html.escape(data['title'])}
        two = 'logistics' in key
        body = re.sub(r'\{\{if:(two|one|steps)\}\}(.*?)\{\{end\}\}', lambda m: m.group(2) if {'two': two, 'one': not two, 'steps': key.endswith('florida-data-centers')}[m.group(1)] else '', body, flags=re.S)
        for k, v in fill.items():
            body = body.replace('{{ed:' + k + '}}', v); meta = {a: b.replace('{{ed:' + k + '}}', html.unescape(v)) for a, b in meta.items()}
        yield meta, body


def build(dest, local=False):
    layout = (SRC / 'layout.html').read_text(encoding='utf-8')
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
        for made_pages in [edition_pages()] + [reader_pages(rel, local) for rel in HOSTED]:
            for meta, body in made_pages:
                path = meta['path']
                assert path not in seen, f'two pages at {path!r}'
                seen.add(path)
                target = new / path / 'index.html'
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render(meta, body, layout, local), encoding='utf-8', newline='\n')
        for target, _ in NAV + READERS + [x for v in FOOT.values() for x in v]:
            assert target.startswith('@') or target in seen, f'menu item {target!r} has no page'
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
