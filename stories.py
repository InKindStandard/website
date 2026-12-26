"""The two story pages: "When the machines do the work, what does your town get?" and "What is left after 20 years?".
The words are in src/stories/, as the founder approved them on 22 December 2026; this file only sets them out. A change of words
is made there, with its checksum in checks/check_site.py. Three things in those files are not shown here: the line that says who
prepared the page and that it is a draft (the footer carries it on every page), and the brackets round the links."""
import html, pathlib, re

SRC = pathlib.Path(__file__).resolve().parent / 'src' / 'stories'
UPDATED = '22 December 2026'
TOWN, YEARS20 = 'what-your-town-gets', 'after-20-years'
# The words in brackets inside a sentence, and where each leads. The three at the end of the first page are its buttons.
LINKS = {'What is left after 20 years?': f'../{YEARS20}/{{{{index}}}}', 'explainers for residents': '../guide/{{index}}#explainers'}


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'\*(.+?)\*', r'<em>\1</em>', t)
    return re.sub(r'\[([^\]\d][^\]]*)\]', lambda m: f'<a href="{LINKS[m.group(1)]}">{m.group(1)}</a>', t)   # a name in brackets that LINKS does not know stops the build


def blocks(t):
    """The paragraphs, lists and tables of a text, in order."""
    out = []
    for b in re.split(r'\n\s*\n', t.strip()):
        lines = b.split('\n')
        if b.startswith('   ') and out and out[-1][0] == 'ol': out[-1][1][-1] += '\n' + ' '.join(x.strip() for x in lines)   # a further paragraph of the point before it
        elif lines[0].startswith('- '): out.append(('ul', lines))
        elif re.match(r'\d+\. ', lines[0]): out.append(('ol', [re.sub(r'^\d+\. ', '', x) for x in lines]))
        elif lines[0].startswith('|'): out.append(('table', [[c.strip() for c in x.strip().strip('|').split('|')] for x in lines if not re.match(r'^\|[-|]+\|$', x)]))
        else: out.append(('p', ' '.join(lines)))
    return out


def para(t, cls=''): return f'<p{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{inline(t)}</p>'
def items(lines): return [x[2:] for x in lines]
def named(x):
    """A bold opening and the words after it."""
    m = re.match(r'\*\*(.+?)\*\*\s*(.*)', x, flags=re.S); return m.group(1), m.group(2)
def only(bs, kind): return [v for k, v in bs if k == kind]


def table(rows, first=None):
    head = [first or rows[0][0]] + rows[0][1:]
    return ('<div class="scroll">\n<table class="ledger">\n<thead><tr>' + ''.join(f'<th scope="col">{inline(c)}</th>' for c in head) + '</tr></thead>\n<tbody>\n'
            + '\n'.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows[1:]) + '\n</tbody>\n</table>\n</div>')


# The town, drawn from simple shapes. Its colors are the brand's and are the same in light and dark: a picture, with no meaning in a color.
N, V, T, G, Y, O, C, B, W, CR = '#20234D', '#7A2DE5', '#07C7DC', '#52F179', '#FFD700', '#FA8300', '#EC544B', '#0069E8', '#FFFFFF', '#DFDCB2'
def r(x, y, w, h, f, more=''): return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{f}"{more}/>'
def poly(p, f): return f'<polygon points="{p}" fill="{f}"/>'
def house(x, f, s=1):
    w, h = 30 * s, 20 * s
    return r(x, 190 - h, w, h, f) + poly(f'{x-4:g},{190-h:g} {x+w/2:g},{190-h-16*s:g} {x+w+4:g},{190-h:g}', N) + r(x + w / 2 - 3.5, 179, 7, 11, N) + r(x + 4, 195 - h, 6, 5, Y)
def tree(x, s=1): return poly(f'{x-8*s:g},190 {x:g},{190-38*s:g} {x+8*s:g},190', '#0B7A43') + poly(f'{x:g},{190-38*s:g} {x+8*s:g},190 {x:g},190', '#075C32')
def truck(): return r(244, 174, 26, 12, W, f' stroke="{N}" stroke-width="1.5"') + r(271, 178, 9, 8, C) + ''.join(f'<circle cx="{c}" cy="187.5" r="3" fill="{N}"/>' for c in (250, 264, 275))
def warehouse(shut=False):
    s = r(158, 142, 122, 48, CR if shut else B, f' stroke="{N}" stroke-width="2" stroke-dasharray="5 4"' if shut else '') + r(158, 142, 122, 8, '#8B8FB8' if shut else N)
    s += ''.join(r(168 + i * 26, 166, 17, 24, '#B9B68C' if shut else N) for i in range(4))
    return s + ('' if shut else ''.join(r(170 + i * 26, 169, 13, 3, Y) for i in range(4)))
def wall(): return r(128, 174, 7, 16, '#8B8FB8') + tree(112, .85) + tree(122, 1) + tree(143, .9)
def food_bank(): return r(294, 160, 38, 30, G) + r(291, 155, 44, 6, N) + r(309, 172, 9, 18, N) + f'<path d="M313 148c-5-5-9 2-4 5l4 3 4-3c5-3 1-10-4-5z" fill="{C}"/>'
def college(): return r(348, 156, 56, 34, W) + poly('343,156 376,134 409,156', V) + ''.join(r(354 + i * 13, 161, 5, 29, V) for i in range(4)) + r(343, 187, 66, 3, N) + r(375, 118, 1.8, 18, N) + poly('377,118 390,122.5 377,127', Y)
def factory(): return poly('424,158 424,138 444,158 444,138 464,158 464,138 484,158 502,158 502,190 424,190', O) + r(489, 116, 9, 44, N) + r(432, 170, 60, 7, N) + ''.join(r(434 + i * 12, 171.5, 8, 4, Y) for i in range(5))
def shop(): return r(512, 164, 40, 26, C) + r(509, 159, 46, 6, N) + r(516, 172, 9, 18, N) + r(531, 171, 14, 8, Y)
def data_center(): return r(566, 146, 118, 44, V) + ''.join(r(574 + i * 14, 154, 7, 26, T if i % 2 else W) for i in range(8)) + ''.join(r(576 + i * 27, 138, 18, 8, N) for i in range(4))
def rain(): return ''.join(f'<path d="M{20+i*37%540} {(i*29)%104-18}l-9 20" stroke="{T}" stroke-width="2"/>' for i in range(34)) + f'<path d="M450 0l-16 34h13l-11 30 30-40h-14l12-24z" fill="{Y}"/>'
def link(a, b, h): return f'<path d="M{a} {h+24} Q{(a+b)/2:g} {h-22} {b} {h+24}" fill="none" stroke="currentColor" stroke-width="2.4" stroke-dasharray="1 6" stroke-linecap="round"/>'
DRAW = {'wall': wall, 'warehouse': warehouse, 'truck': truck, 'closed': lambda: warehouse(True), 'food': food_bank, 'college': college, 'factory': factory, 'shop': shop, 'dc': data_center, 'rain': rain}
CLOUDS = ('<g fill="#FFFFFF" opacity=".75"><path d="M70 62h74a13 13 0 0 0-4-25 22 22 0 0 0-42-4 15 15 0 0 0-28 29zM318 34h58a10 10 0 0 0-3-20 17 17 0 0 0-33-3 12 12 0 0 0-22 23z'
          'M590 78h74a13 13 0 0 0-4-25 22 22 0 0 0-42-4 15 15 0 0 0-28 29z"/></g>')
def town(on, label, links=(), view='0 0 720 220'):
    whole = view.split()[2] == '720'   # a narrower scene leaves out what stands past its edge, so that nothing is cut
    s = '' if 'rain' in on else CLOUDS if whole else CLOUDS.split('M590')[0] + '"/></g>'
    s += r(-4000, 190, 9000, 30, N) + f'<path d="M-3970 204.5H5000" stroke="{Y}" stroke-width="3" stroke-dasharray="24"/>' + house(14, W) + house(56, CR, 1.1) + (tree(694, .7) if whole else '')   # the road runs on past the scene, to both edges of the page
    return (f'<svg class="town" viewBox="{view}" preserveAspectRatio="xMidYMax meet" role="img" aria-label="{html.escape(label)}">' + s + ''.join(DRAW[k]() for k in on) + ''.join(link(*l) for l in links) + '</svg>')
FOOD, LEARN, HIRE, REPAIR, COMPUTE, STUDY = (230, 312, 118), (222, 376, 88), (384, 456, 92), (470, 530, 120), (532, 620, 112), (380, 626, 60)
ONE = ['wall', 'warehouse', 'truck', 'food']
YEARS = [('cream', 'Houses, a food bank and a college, before any facility has come.', ['food', 'college'], (), '0 -20 430 240'),
         ('teal', 'A warehouse behind a wall and evergreens, with the food bank beside it.', ONE + ['college'], [FOOD], '0 -40 430 260'),
         ('violet', 'Lines link the warehouse to the food bank and the college.', ONE + ['college'], [FOOD, LEARN], '0 -20 430 240'),
         ('gold', 'A factory stands beside the college.', ONE + ['college', 'factory'], [FOOD, LEARN, HIRE], '0 -40 520 260'),
         ('green', 'A repair shop has grown, with links to the warehouse and the factory.', ONE + ['college', 'factory', 'shop'], [FOOD, HIRE, REPAIR, (215, 528, 62)], '0 -40 570 260'),
         ('storm', 'Heavy rain and lightning over the town. The warehouse and the food bank are linked.', ONE + ['college', 'factory', 'shop', 'rain'], [FOOD], '0 -40 570 260'),
         ('coral', 'A data center joins the town.', ONE + ['college', 'factory', 'shop', 'dc'], [FOOD, HIRE, REPAIR, COMPUTE, STUDY], '0 -40 720 260'),
         ('sand', 'The warehouse is empty. The other buildings still stand. Lines join the college, the factory, the repair shop and the data center.', ['wall', 'closed', 'food', 'college', 'factory', 'shop', 'dc'], [HIRE, REPAIR, COMPUTE, STUDY], '0 -40 720 260')]
ICON = {'A factory': '<path d="M3 21V9l5 4V9l5 4V9l5 4h3v8zM18 13V3h2v10M7 17h2M12 17h2M17 17h1"/>',
        'A data center': '<path d="M4 3h16v5H4zM4 10h16v5H4zM4 17h16v4H4zM7 5.5h.01M7 12.5h.01M7 19h.01M11 5.5h6M11 12.5h6"/>',
        'A warehouse': '<path d="M2 21V9l10-6 10 6v12M6 21v-9h12v9M6 15h12M6 18h12"/>'}


def parts_of(name):
    md = (SRC / f'{name}.md').read_text(encoding='utf-8')
    top, *rest = re.split(r'^## ', md, flags=re.M)
    title = re.match(r'# (.+)', top).group(1)
    return title, blocks(top.split('\n', 1)[1]), [tuple(p.split('\n', 1)) for p in rest]


def body_of(bs):
    out = []
    for k, v in bs:
        if k == 'p': out.append(para(v))
        elif k == 'table': out.append(table(v))
        elif k == 'ol': out.append('<ol>' + ''.join('<li>' + (inline(x) if '\n' not in x else ''.join(map(para, x.split('\n')))) + '</li>' for x in v) + '</ol>')
        else:
            s, deep = '<ul>', False
            for x in v:   # one level of points under a point
                if x.startswith('  - '): s += ('' if deep else '<ul>') + f'<li>{inline(x[4:])}</li>'; deep = True
                else: s += ('</ul>' if deep else '') + ('</li>' if s != '<ul>' else '') + f'<li>{inline(x[2:])}'; deep = False
            out.append(s + ('</ul>' if deep else '') + '</li></ul>')
    return '\n'.join(out)


def band(cls, inner, more=''): return f'<section class="band{" " + cls if cls else ""}"{more}>\n{inner}\n</section>'


def town_page():
    title, top, secs = parts_of(TOWN)
    assert len(secs) == 9 and top[0][1].startswith('*Prepared by In-Kind Standard'), 'the approved words are not in the form this page is made from'
    (h_why, why), (h_three, three), (h_promise, promise), (h_story, story), (h_feed, feed), (h_not, without), (h_who, who), (h_built, built), (h_straight, straight) = secs
    o = [f'<section class="story-top">\n<div class="in">\n<p class="crumbs"><a href="../{{{{index}}}}">Home</a> / What your town gets</p>\n<h1>{inline(title)}</h1>\n</div>\n'
         + town(ONE + ['college', 'factory', 'shop', 'dc'], 'A small town with homes, trees, a warehouse, a food bank, a college, a factory, a repair shop and a data center, joined by dotted lines.', [FOOD, LEARN, HIRE, REPAIR, COMPUTE, STUDY]) + '\n</section>']
    opening = [v for _, v in top[1:]]; a, b = named(opening[-1])
    o += [band('opening', '\n'.join(para(x, 'lead') for x in opening[:-1])), band('st', f'<h2>{inline(a)}</h2>\n{para(b, "lead")}')]
    bs = blocks(why)
    o.append(band('cream', f'<h2>{inline(h_why)}</h2>\n{para(bs[0][1], "lead")}\n<ul class="g3 share plain">\n' + '\n'.join(f'<li><h3>{inline(n.rstrip("."))}</h3>{para(t)}</li>' for n, t in map(named, items(only(bs, "ul")[0]))) + '\n</ul>\n'
                  + '\n'.join(para(v, 'after') for v in only(bs, 'p')[1:])))
    o.append(band('', f'<h2>{inline(h_three)}</h2>\n<ul class="g3 share kinds">\n' + '\n'.join(f'<li><svg viewBox="0 0 24 24" aria-hidden="true">{ICON[n]}</svg><h3>{n}</h3>{para(t[0].upper() + t[1:])}</li>' for n, t in map(named, only(blocks(three), 'p'))) + '\n</ul>'))
    bs = blocks(promise)
    o.append(band('dark', f'<h2>{inline(h_promise)}</h2>\n{para(bs[0][1], "lead")}\n<ul class="six">\n' + '\n'.join(f'<li><h3>{inline(n.rstrip("."))}</h3>{para(t)}</li>' for n, t in map(named, items(only(bs, "ul")[0]))) + '\n</ul>'))
    lead, *years = re.split(r'^### ', story, flags=re.M); assert len(years) == len(YEARS)
    o.append(band('cream tale', f'<h2>{inline(h_story)}</h2>\n{para(lead.strip().strip("*"), "lead")}', ' id="fairhollow"'))
    rows = []
    for x, (color, label, on, links, view) in zip(years, YEARS):
        h, b = x.split('\n', 1); m = re.match(r'(Year \d+): (.+)', h)
        h = f'<span>{m.group(1)}</span> {inline(m.group(2)[0].upper() + m.group(2)[1:])}' if m else inline(h)
        rows.append(f'<li class="yr pic-{color}"><div class="pic">{town(on, label, links, view)}</div>\n<div class="say"><h3>{h}</h3>\n{body_of(blocks(b))}</div></li>')
    o.append('<ol class="years">\n' + '\n'.join(rows) + '\n</ol>')
    bs = blocks(feed); t = only(bs, 'table')[0]; assert t[0] == ['This', 'makes this easier']
    arrow = '<svg class="to" viewBox="0 0 80 16" role="img" aria-label="makes this easier:"><path d="M0 8h66M62 1l14 7-14 7z"/></svg>'
    o.append(band('tray', f'<h2>{inline(h_feed)}</h2>\n<ul class="feeds">\n' + '\n'.join(f'<li><strong>{inline(a)}</strong> {arrow} <span>{inline(b)}</span></li>' for a, b in t[1:]) + '\n</ul>\n' + '\n'.join(para(v, 'lead') for v in only(bs, 'p'))))
    o.append(band('dark', f'<div class="two">\n<h2>{inline(h_not)}</h2>\n<div>' + '\n'.join(para(v, 'lead') for v in only(blocks(without), 'p')) + '</div>\n</div>'))
    o.append(band('who-does', f'<h2>{inline(h_who)}</h2>\n' + table(only(blocks(who), 'table')[0], 'Who')))
    o.append(band('tray built', f'<h2>{inline(h_built)}</h2>') + '\n<ul class="steps3">\n' + '\n'.join(f'<li><b>{i}</b><h3>{inline(n.rstrip("."))}</h3>{para(x)}</li>' for i, (n, x) in enumerate(map(named, only(blocks(built), 'ol')[0]), 1)) + '\n</ul>')
    bs = blocks(straight); ps = only(bs, 'p'); links = re.findall(r'\[(.+?)\]', ps[-2]); assert len(ps) == 4 and len(links) == 3, ps
    o.append(band('cream', f'<div class="two">\n<div><h2>{inline(h_straight)}</h2>\n{para(ps[0], "lead")}</div>\n<ul class="rows">\n' + '\n'.join(f'<li>{inline(x)}</li>' for x in items(only(bs, 'ul')[0])) + '\n</ul>\n</div>', ' id="straight"'))
    to = ('../could-receive/{{index}}', '../materials/{{index}}', f'../{YEARS20}/{{{{index}}}}')
    o.append(band('st', para(ps[1], 'lead') + '\n<p class="actions">' + '\n'.join(f'<a class="btn" href="{u}">{inline(l)}</a>' for l, u in zip(links, to)) + f'</p>\n{para(ps[3], "after")}'))
    return ({'title': title, 'tab': 'What does your town get?', 'path': f'{TOWN}/', 'updated': UPDATED, 'budget': '2330', 'ceiling': '2330',
             'description': 'What a share of the work of a factory, a data center or a warehouse could look like, told through a made-up county over 20 years.'}, '\n'.join(o))


def years_page():
    title, top, secs = parts_of(YEARS20)
    sub = re.search(r'^## (Large facilities.+)$', (SRC / f'{YEARS20}.md').read_text(encoding='utf-8'), flags=re.M).group(1)
    assert secs[0][0] == sub and len(secs) == 9, [h for h, _ in secs]
    front = blocks(secs[0][1]); assert front[0][1].startswith('*Prepared by In-Kind Standard') and len(front) == 2
    slug = lambda h: re.sub(r'[^a-z0-9]+', '-', re.sub(r'^\d+\. ', '', h).lower()).strip('-')
    out = []
    for h, b in secs[1:]:
        bs = blocks(b)
        if h.endswith('Sources'):
            src = only(bs, 'ol')[0]; ps = only(bs, 'p')
            url = lambda t: re.sub(r'(https://[^\s,<]+?)(\.?)(?=[\s,<]|$)', lambda m: f'<a href="{m.group(1)}">' + re.sub(r'(?<=[^/:])/(?=[^/])', '/<wbr>', m.group(1)) + '</a>' + m.group(2), t)
            inner = para(ps[0]) + '\n<ol class="sources">\n' + '\n'.join(f'<li id="source-{i}">{url(inline(x))}</li>' for i, x in enumerate(src, 1)) + '\n</ol>\n' + f'<p>{url(inline(ps[1]))}</p>\n' + para(ps[2]).replace('contact@inkindstandard.org', '<a href="mailto:contact@inkindstandard.org">contact@inkindstandard.org</a>')
        else:
            inner = re.sub(r'\[(\d+)\]', r'<a class="cite" href="#source-\1" aria-label="Source [\1]">[\1]</a>', body_of(bs))
        out.append(f'<h2 id="{slug(h)}">{inline(h)}</h2>\n{inner}')
    toc = '<ul class="onpage">\n' + '\n'.join(f'<li><a href="#{slug(h)}">{inline(h)}</a></li>' for h, _ in secs[1:]) + '\n</ul>'
    body = (f'<section class="phead">\n<div class="wrap">\n<p class="crumbs"><a href="../{{{{index}}}}">Home</a> / <a href="../{TOWN}/{{{{index}}}}">What your town gets</a> / After 20 years</p>\n<h1>{inline(title)}</h1>\n'
            f'<p class="lead">{inline(sub)}</p>\n{para(front[1][1].strip("*"), "front")}\n</div>\n</section>\n'
            f'<section class="sec">\n<div class="wrap evidence">\n<div class="side"><p><strong>On this page</strong></p>\n{toc}</div>\n<div class="prose">\n' + '\n'.join(out) + '\n</div>\n</div>\n</section>')
    return ({'title': title, 'tab': title, 'path': f'{YEARS20}/', 'updated': UPDATED, 'budget': '3150', 'ceiling': '3150',
             'description': 'What studies find about large factories, data centers and warehouses: the gains, the costs, who bears them, and what is not known.'}, body)


def pages(): return [town_page(), years_page()]
