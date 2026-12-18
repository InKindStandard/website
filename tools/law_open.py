"""Check src/items/law_open.json and each place's limits (src/places/<place>/place.json): each mark "Law not settled" names an item of src/items/, a place the item goes, and published questions that are rated Open or Mixed, at least in part, in that state's Open Legal Questions. Where a question's rating in the summary does not show its open part, the mark gives the words of the answer that do.

    python3 tools/law_open.py            check, and print how many items each page marks
    python3 tools/law_open.py --list     each mark with its questions and their ratings
"""
import glob, html, json, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent; READ = R / 'docs' / 'read' / '2026.5'
KINDS = ('automated-manufacturing', 'data-centers', 'logistics')
ROW = re.compile(r'(?:GL|SL|GM|SM|L|P)?-?\d+')
RATED = re.compile(r'(Settled|Mostly|Open|Mixed|Not a legal research question)\b')


def source(place, edition):
    d, name = {'dc': ('data-centers', 'open-legal-questions*'), 'lm': ('logistics-manufacturing', 'open-legal-questions-logistics*'), 'mf': ('logistics-manufacturing', 'open-legal-questions-manufacturing*')}[edition]
    fs = glob.glob(str(READ / f'{place}-{d}' / 'guide' / name / 'index.html')); assert len(fs) == 1, (place, edition, fs)
    return pathlib.Path(fs[0]).read_text(encoding='utf-8')


def whole(place, edition):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', source(place, edition))))


def questions(place, edition):
    """Each question's title and rating, from the summary table of one published document."""
    t = source(place, edition)
    cell = lambda c: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', c))).strip()
    out = {}
    for r in re.findall(r'(?s)<tr\b.*?</tr>', t):
        c = [cell(x) for x in re.findall(r'(?s)<t[dh]\b[^>]*>(.*?)</t[dh]>', r)]
        if len(c) >= 4 and ROW.fullmatch(c[0]) and RATED.match(c[3]): out.setdefault(c[0], (c[1], c[3]))
    return out


if __name__ == '__main__':
    marks = json.loads((R / 'src/items/law_open.json').read_text(encoding='utf-8')); bad = []; cache = {}
    items = {k: {i['name']: i['places'] for i in json.loads((R / f'src/items/{k}.json').read_text(encoding='utf-8'))} for k in KINDS}
    if set(marks) != {p.parent.name for p in (R / 'src/places').glob('*/place.json')}: bad.append('the places are not those of src/places/')
    for place, by in marks.items():
        n = {k: set() for k in KINDS}
        for name, ms in by.items():
            for m in ms:
                ks = [k for k in m.get('kinds', KINDS) if name in items[k]]
                if not ks or any(m['route'] not in items[k][name] for k in ks): bad.append(f'{place}: {name}: not an item that goes to {m["route"]}')
                for k in ks: n[k].add(name)
                for q in m['questions']:
                    ed, no = q.split(':'); pl = place
                    if ed.startswith('fl-'): ed, pl = ed[3:], 'florida'   # a federal question another state's documents rely on
                    qs = cache.setdefault((pl, ed), questions(pl, ed)); hit = qs.get(no)
                    if not hit: bad.append(f'{place}: {name}: no question {q}')
                    elif m.get('quote'):
                        if m['quote'] not in whole(pl, ed): bad.append(f'{place}: {name}: {q} does not say {m["quote"]!r}')
                    elif not re.search(r'\b(Open|Mixed)\b', hit[1], re.I): bad.append(f'{place}: {name}: {q} is rated {hit[1]!r}, not open')
                    if '--list' in sys.argv and hit: print(place, '|', name, '|', m['route'], '|', q, '|', hit[0][:90], '|', hit[1][:110])
        print(place, *(f'{k}: {len(n[k])} of {len(items[k])} marked' for k in KINDS), sep=' | ')
    asks = json.loads((R / 'src/places/limit_questions.json').read_text(encoding='utf-8'))
    for pf in sorted((R / 'src/places').glob('*/place.json')):
        pl = pf.parent.name; said = json.loads(pf.read_text(encoding='utf-8'))['limits']
        if len(said) != len(asks): bad.append(f'{pl}: {len(said)} limits for {len(asks)} questions')
        for a in said:   # the answer is worded no more firmly than its questions are rated
            rates = []
            for q in a['questions']:
                ed, no = q.split(':'); hit = cache.setdefault((pl, ed), questions(pl, ed)).get(no)
                if hit: rates.append(hit[1])
                else: bad.append(f'{pl}: limits: no question {q}')
            need = r'Mostly|Settled' if a['answer'].startswith('Most likely') else r'Open|Mixed' if a['answer'].startswith('Not settled') else r'Settled|Mostly|Mixed' if a['answer'].startswith('No,') or a['answer'] == 'No.' else r'Settled' if a['answer'].startswith('Yes') else ''
            if need and not any(re.search(need, r) for r in rates): bad.append(f'{pl}: limits: "{a["answer"]} {a["why"][:50]}" against {rates}')
            if '--list' in sys.argv: print(pl, '|', a['answer'], '|', a['why'][:70], '|', a['questions'], '|', [r[:120] for r in rates])
    print('\n'.join(bad) if bad else 'PASS'); sys.exit(bool(bad))
