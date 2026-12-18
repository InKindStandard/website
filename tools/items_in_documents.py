"""Check that every item of src/items/ is in the released documents of every place: each names the document and the words that carry it.

    python3 tools/items_in_documents.py
"""
import glob, html, json, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent
PART = {'automated-manufacturing': 'manufacturing', 'data-centers': None, 'logistics': 'logistics'}
FILES = {'clauses': '{p}-clause-set-private-agreement*', 'cba': 'model-community-benefits-agreement-{p}-edition*', 'lease': 'model-ground-lease-{p}-edition*', 'agreement': 'model-hcda-{p}-edition*', 'module': 'module-l-1*'}
DC = {'bank': 'cba-clause-bank*', 'cba': 'model-community-benefits-agreement*', 'lease': 'model-ground-lease*', 'agreement': 'model-hcda-[!e]*', 'm2': 'module-m2*', 'm3': 'module-m3-civic*'}
def words(f): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style|nav|header|footer)\b.*?</\1>', ' ', pathlib.Path(f).read_text(encoding='utf-8'))))).lower()
bad, n = [], 0
for kind, part in PART.items():
    for place in sorted(p.parent.name for p in (R / 'src' / 'places').glob('*/place.json')):
        base = R / 'docs' / 'read' / '2026.5' / f'{place}-{"logistics-manufacturing" if part else "data-centers"}' / 'instruments'; text = {}
        for doc, pat in (FILES if part else DC).items():
            fs = glob.glob(str(base / pat.format(p=part) / 'index.html')); assert fs, (place, part, doc); text[doc] = [words(f) for f in fs]
        for i in json.loads((R / 'src' / 'items' / f'{kind}.json').read_text(encoding='utf-8')):
            for doc, w in i['in']:
                n += 1
                if not all(w.lower() in t for t in text[doc]): bad.append(f'{kind}, {place}: "{i["name"]}" is not carried by the {doc}: {w!r}')
print('\n'.join(bad) if bad else f'PASS: {n} items checked against the documents'); sys.exit(bool(bad))
