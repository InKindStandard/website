"""What a community could receive, for each state and kind of project: the short list on a state's page, and the full list on a page of its own.
Everything said about the law comes from src/shared/, the public copy of the files that the guide at screen.inkindstandard.org also reads, so the two cannot disagree.
A new place or kind of project needs its lines in those files and no code. tools/update_shared.py brings in a newer copy."""
import collections, hashlib, html, json, pathlib

SRC = pathlib.Path(__file__).resolve().parent / 'src'
HERE = SRC / 'shared'
FILES = ('answers', 'copy', 'documents', 'items', 'kinds', 'places')
SUMS = dict(reversed(line.split()) for line in (HERE / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines() if line.strip())
for f_ in FILES:
    assert hashlib.sha256((HERE / f'{f_}.json').read_bytes()).hexdigest() == SUMS.get(f'{f_}.json'), f'src/shared/{f_}.json is not the file its checksum list names; bring in the whole copy again with tools/update_shared.py'
DATA = {f_: json.loads((HERE / f'{f_}.json').read_text(encoding='utf-8')) for f_ in FILES}
assert DATA['copy'].get('preview') is False, 'src/shared/copy.json: this is a private preview, and no page may be built from it'
ITEM = {i['slug']: i for i in DATA['items']}
PLACE = {p['slug']: p for p in DATA['places']}
KIND = {k['key']: k for k in DATA['kinds']}
DOC = {d['key']: d for d in DATA['documents']}
UPDATED = '25 December 2026'   # the day the lists last changed

ROUTES = ('standard', 'mitigation', 'lease', 'private', 'incentive', 'own')   # the ways to ask, in the order every page shows them
CLASS = {'standard': 'p1', 'mitigation': 'p2', 'lease': 'p3', 'private': 'p4'}   # the four that the state page explains, each with its color
VERDICT = {'A': 'ok', 'C': 'ok', 'O': 'prov', 'B': 'no', 'N': 'na'}   # a status that is not here stops the build
FIRST = 6   # how many of a kind's items show before its list unfolds: the same for every kind
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')

ANSWERS = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))   # (place, kind), then item, then way to ask
for a_ in DATA['answers']:
    assert a_['route'] in ROUTES and a_['status'] in VERDICT and a_['item'] in ITEM, f'src/shared/answers.json: a way to ask, a status or an item this site does not know: {a_["place"]}, {a_["kind"]}, {a_["item"]}, {a_["route"]}, {a_["status"]}'
    ANSWERS[a_['place'], a_['kind']][a_['item']][a_['route']].append(a_)

e = lambda s: html.escape(s, quote=False)
low = lambda s: s[0].lower() + s[1:]
cap = lambda s: s[0].upper() + s[1:]


def day(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def of(place, kind):
    """The items read for a place and a kind of project, by name; none where the shared files have none yet."""
    assert place in PLACE, f'src/shared/places.json has no place {place!r}'
    rows = ANSWERS.get((PLACE[place]['key'], kind), {})
    return sorted(((ITEM[s]['short'], s, by) for s, by in rows.items()), key=lambda x: (x[0].lower(), x[1]))


def way(route, answers, place):
    """What a way to ask is called. What the county itself pays for is a purchase, never a fee or an agreement on a project's impact."""
    county = PLACE[place]['words']['local_government']
    if route == 'mitigation' and any(a.get('purchase') for a in answers):
        assert all(a.get('purchase') for a in answers), f'{answers[0]["item"]}: a purchase and a contribution under one way to ask'
        return f'{cap(county)} purchase'
    return {'standard': 'Standards', 'mitigation': 'Fee or agreement', 'lease': 'Public land lease', 'private': 'Private agreement', 'incentive': 'Condition of an incentive',
            'own': f"The {county}'s own purchase or lease"}[route]


def standing(answers):
    """One way to ask, every form of the item taken together."""
    found = {a['status'] for a in answers} - {'N'}
    if not found: return None
    return {'A': 'Allowed', 'C': 'Allowed, one time only', 'O': 'Not settled', 'B': 'Barred by law'}[next(iter(found))] if len(found) == 1 else 'Depends on the form'


NOTE = {'Allowed': '', 'Allowed, one time only': 'one time only', 'Not settled': 'law not settled', 'Depends on the form': 'depends on the form'}


def carried(by):
    """The ways to ask for which the documents have model text and no law rules every form out: what the short list shows."""
    return [r for r in ROUTES if r in CLASS and any(a['model']['state'] == 'in' and a['status'] in 'ACO' for a in by.get(r, []))]


def page_of(place, kind): return f'could-receive/{place}/{kind}/'


def short(place, kind, name, head):
    """The short list of a kind of project on a state's page: each item that has model text, linked to its lines on the full list."""
    rows = of(place, kind); shown = [(n, s, by, carried(by)) for n, s, by in rows if carried(by)]
    if not rows: return ''
    li = []
    for n, s, by, routes in shown:
        tags = ''
        for r in routes:
            note = NOTE[standing(by[r])]
            tags += f'<span class="{CLASS[r]}">{way(r, by[r], place)}{f" <i>({note})</i>" if note else ""}</span>'
        li.append(f'<li><h4><a href="{kind}/{{{{index}}}}#{s}">{e(n)}</a></h4><p>{e(ITEM[s]["public_line"])}</p><p class="where-to">{tags}</p></li>')
    out = (f'<div class="kind-set">\n{head}\n<p class="read">{len(shown)} items with model text. <a href="{kind}/{{{{index}}}}">What {name}\'s law allows, for all {len(rows)} items<span class="vh">: {low(KIND[kind]["name"])}</span></a></p>\n'
           '<ul class="could">' + '\n'.join(li[:FIRST]) + '</ul>')
    if len(li) > FIRST: out += f'\n<details class="full" open data-fold>\n<summary>See all {len(li)} items</summary>\n<ul class="could">' + '\n'.join(li[FIRST:]) + '</ul>\n</details>'
    return out + '\n</div>'


class Links:
    """Where this site shows a published document."""
    def __init__(self, files): self.files = files; self.kept = {}; self.used = {}

    def __call__(self, key):
        if key not in self.kept:
            d = DOC[key]; places = [p['slug'] for p in DATA['places'] if p['key'] == d['place']]
            found = sorted(self.files.glob(f'{d["release"]}/{places[0]}-*/*/{d["file"]}'), key=lambda f: 'guide' in f.parts)
            assert found, f'{key}: {d["file"]} is not among the files this site hosts'
            self.kept[key] = '{{root}}files/' + html.escape(found[0].relative_to(self.files).as_posix())
        self.used[key] = self.kept[key]
        return self.kept[key]


def model_text(answers, link):
    """The documents and sections that carry an item, each linked; the pointers are the shared files' own words."""
    seen = {}
    for a in answers:
        m = a['model']
        if m['state'] != 'in' or m['where'] in seen: continue
        parts, docs = m['where'].split('; '), m['documents']
        if len(docs) == 1: seen[m['where']] = f'<a href="{link(docs[0])}">{e(m["where"])}</a>'
        elif len(parts) == len(docs): seen[m['where']] = '; '.join(f'<a href="{link(k)}">{e(p)}</a>' for p, k in zip(parts, docs))
        else: seen[m['where']] = f'{e(m["where"])} (open ' + ', '.join(f'<a href="{link(k)}">{e(DOC[k]["title"])}</a>' for k in docs) + ')'   # sections of several documents, named together
    limits = dict.fromkeys(a['model']['limits'] for a in answers if a['model']['state'] == 'in' and a['model'].get('limits'))
    return (f'<p class="text">Model text: {"; ".join(seen.values())}</p>' if seen else '') + (f'<p class="limits">About that text: {e(" ".join(limits))}</p>' if limits else '')


def way_lines(route, answers, place, link):
    """One way to ask on the full list: the answer, each form named where the answers differ, and any condition with the answer it belongs to."""
    groups = collections.OrderedDict()
    for a in answers: groups.setdefault((a['words'], a['status'], a.get('condition', ''), a['support'] if a['status'] in 'AC' and not a['law'] and a['support'] not in ('law', 'question') else ''), []).append(a['option'])
    many = len(groups) > 1; out = ''
    for (words, status, condition, support), options in groups.items():
        said = f'<span class="vd {VERDICT[status]}">{e(cap(words))}</span>'
        out += f'<p>{said} {e("; ".join(dict.fromkeys(options)))}</p>' if many else said
        for t in (condition, support and support.rstrip('.') + '.'):
            if t: out += f'<p class="cond">{e(t)}</p>'
    return f'<div><dt>{way(route, answers, place)}</dt><dd>{out}{model_text(answers, link)}</dd></div>'


def doc_name(key, place):
    """A document of another place carries that place's name."""
    d = DOC[key]; other = next(p['name'] for p in DATA['places'] if p['key'] == d['place']) if d['place'] != PLACE[place]['key'] else ''
    return other, d['title']


def sources(by, place, link):
    """The law behind an allowed answer first; the law of an answer that is barred or not settled goes under "Also cited"; then the published questions."""
    laws, asked = {}, {}
    for answers in by.values():
        for a in answers:
            for x in a['law']: laws[x['cite'], x['link']] = laws.get((x['cite'], x['link']), False) or a['status'] in 'AC'
            for q in a.get('questions', []): asked.setdefault(q['document'], {})[q['number']] = 1
    out = ''
    for head, want in (('Law behind what is allowed', True), ('Also cited', False)):
        by_page = {}   # parts of the law on one official page share one link
        for c, u in sorted(k for k, first in laws.items() if first is want): by_page.setdefault(u, []).append(c)
        if by_page: out += f'<p class="src"><b>{head}:</b> ' + '; '.join(f'<a href="{html.escape(u)}">{e(", ".join(cs))}</a>' for u, cs in by_page.items()) + '</p>'
    if asked:
        kind_of = lambda key: (doc_name(key, place)[0] + ', ' if doc_name(key, place)[0] else '') + (low(KIND[key.split('.')[1]]['name']) if key.split('.')[1] in KIND else DOC[key]['title'])
        num = lambda n: (''.join(c for c in n if not c.isdigit()), int(''.join(c for c in n if c.isdigit()) or 0), n)
        out += f'<p class="src"><b>Open Legal Questions:</b> ' + '; '.join(f'<a href="{link(k)}">{kind_of(k)}</a> {", ".join(sorted(asked[k], key=num))}' for k in sorted(asked)) + '</p>'
    return out


GROUPS = (('Allowed', 'ok'), ('Allowed, one time only', 'ok'), ('Depends on the form', 'cond'), ('Not settled', 'prov'), ('Barred by law', 'no'))


def row(name, slug, by, place, link):
    ways = [(r, by[r]) for r in ROUTES if by.get(r)]
    lines = ''
    for g, c in GROUPS:
        these = [low(way(r, aa, place)) for r, aa in ways if standing(aa) == g]
        if these: lines += f'<span class="ln"><b class="vd {c}">{g}</b> <span>{", ".join(these)}</span></span>'
    has = any(a['model']['state'] == 'in' for _, aa in ways for a in aa)
    return (f'<li><details id="{slug}" open data-fold><summary><span class="nm">{e(name)}</span><span class="lns">{lines}</span></summary>\n<div class="in"><p>{e(ITEM[slug]["public_line"])}{"" if has else " <b>No model text for this item yet.</b>"}</p>\n'
            f'<dl class="ways">' + '\n'.join(way_lines(r, aa, place, link) for r, aa in ways) + f'</dl>\n{sources(by, place, link)}</div></details></li>')


def documents(link, place):
    """Each document the list names, once, with its address for a reader of a printed copy."""
    rows = sorted({(DOC[k]['title'] + (f', {doc_name(k, place)[0]}' if doc_name(k, place)[0] else ''), u) for k, u in link.used.items()})
    return '\n'.join(f'<li><a href="{u}">{e(t)}</a></li>' for t, u in rows)


def others(place, kind, places, kinds):
    """The same list for the other kinds of project here, and for the other places."""
    here = [f'<a href="../{k}/{{{{index}}}}">{low(KIND[k]["name"])}</a>' for k in kinds if k != kind and of(place, k)]
    there = [f'<a href="../../{s}/{kind}/{{{{index}}}}">{n}</a>' for n, s in places if s != place and s in PLACE and of(s, kind)]
    join = lambda x: x[0] if len(x) == 1 else ', '.join(x[:-1]) + ' and ' + x[-1]
    return ((f'<p class="read">For {PLACE[place]["name"]}, see also {join(here)}.</p>\n' if here else '')
            + ('' if not there else f'<p class="read">For {low(KIND[kind]["name"])}, see also {join(there) if len(there) < 7 else "<a href=%s>every other place</a>" % chr(34) + "../../{{index}}" + chr(34)}.</p>\n'))


def pages(places, kinds_of, files):
    """The heading block and body of each full list: one page for each place and kind of project that the shared files answer for."""
    link = Links(files)
    for name, place in places:
        kinds = kinds_of(name); w = PLACE[place]['words']
        for kind in kinds:
            rows = of(place, kind)
            if not rows: continue
            link.used = {}; every = '\n'.join(row(n, s, by, place, link) for n, s, by in rows)
            k = KIND[kind]; county, city = w['local_government'], w['municipality']
            title = f"{k['name']}: what {name}'s law allows"
            body = f'''<section class="band cream first">
<p class="crumbs"><a href="../../{{{{index}}}}">What communities could receive</a> / <a href="../{{{{index}}}}">{name}</a> / {k['name']}</p>
<h1>{title}</h1>
<p class="lead">{len(rows)} items a community could ask about, and what the law says about each way to ask.</p>
<p class="read">This is our reading of the law, not legal advice. No lawyer has reviewed it. The oldest part of it is from {day(PLACE[place]['oldest_reading'])}.</p>
</section>

<section class="band">
<h2>What the words mean</h2>
<dl class="key">
<div><dt><span class="vd ok">Allowed</span></dt><dd>We found support for it in the law or, for a private agreement, no law against it. It is not lawful in every case. Read any condition beside it.</dd></div>
<div><dt><span class="vd ok">Allowed, one time only</span></dt><dd>Allowed as a single contribution, not a repeating one.</dd></div>
<div><dt><span class="vd cond">Depends on the form</span></dt><dd>The answer is not the same for every form of the item. Open the item to see each one.</dd></div>
<div><dt><span class="vd prov">Not settled</span></dt><dd>The law leaves it open.</dd></div>
<div><dt><span class="vd no">Barred by law</span></dt><dd>The law rules it out, or most likely does.</dd></div>
<div><dt><span class="vd na">Not this kind of instrument here</span></dt><dd>That way of asking does not fit the item.</dd></div>
</dl>
<p class="read">Where an item's description says {county}, it holds for a {city} too, though the law for a {city} can differ. <a href="../{{{{index}}}}#items">{name}'s page</a> explains the first four ways to ask. The fifth, a condition of an incentive, is a term that comes with a tax break or other public incentive.</p>
</section>

<section class="band tray" id="items">
<h2>Every item</h2>
<ul class="fullset">
''' + every + f'''
</ul>
</section>

<section class="band" id="documents">
<h2>The documents named above</h2>
<ul class="docs">
{documents(link, place)}
</ul>
</section>

<section class="note3">
<h2>None of this is promised</h2>
<div>
<p>An item on this list may not be wanted by whoever would receive it, agreed to by a developer, or worth a set amount. This page does not weigh the benefits against costs.</p>
{others(place, kind, places, kinds)}</div>
</section>'''
            yield {'title': title, 'path': page_of(place, kind), 'updated': UPDATED, 'budget': '0',
                   'description': f"{len(rows)} items a community in {name} could ask about when {k['in_a_sentence']} is proposed, and what the law says about each way to ask."}, body
