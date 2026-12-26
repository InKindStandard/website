"""Check each place's answers to "What the law does not let a county or city do" (src/places/<place>/place.json): each names published questions, and is worded no more firmly than that place's Open Legal Questions rate them.

    python3 tools/law_open.py            check
    python3 tools/law_open.py --list     each answer with its questions and their ratings
"""
import glob, html, json, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent; READ = R / 'docs' / 'read' / '2026.5'
ROW = re.compile(r'(?:GL|SL|GM|SM|L|P)?-?\d+')
RATED = re.compile(r'(Settled|Mostly|Open|Mixed|Not a legal research question)\b')


def source(place, edition):
    d, name = {'dc': ('data-centers', 'open-legal-questions*'), 'lm': ('logistics-manufacturing', 'open-legal-questions-logistics*'), 'mf': ('logistics-manufacturing', 'open-legal-questions-manufacturing*')}[edition]
    fs = glob.glob(str(READ / f'{place}-{d}' / 'guide' / name / 'index.html')); assert len(fs) == 1, (place, edition, fs)
    return pathlib.Path(fs[0]).read_text(encoding='utf-8')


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
    bad = []; cache = {}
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
