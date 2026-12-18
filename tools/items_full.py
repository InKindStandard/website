"""Make src/items/full/<place>.json: for each item of src/items/, words from its model text in that place's own documents, word for word, and the page it is on.

    python3 tools/items_full.py          write the files
    python3 tools/items_full.py --check  only check that each text is in its document, word for word
"""
import glob, html, json, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent; READ = R / 'docs' / 'read' / '2026.5'; FULL = R / 'src' / 'items' / 'full'
LM = {'clauses': '{p}-clause-set-private-agreement*', 'cba': 'model-community-benefits-agreement-{p}-edition*', 'lease': 'model-ground-lease-{p}-edition*', 'agreement': 'model-hcda-{p}-edition*', 'module': 'module-l-1*'}
DC = {'bank': 'cba-clause-bank*', 'cba': 'model-community-benefits-agreement*', 'lease': 'model-ground-lease*', 'agreement': 'model-hcda-[!e]*', 'm2': 'module-m2*', 'm3': 'module-m3-civic*'}
TITLE = {'clauses': 'Clause set for the private agreement', 'bank': 'Clause bank for the private agreement', 'cba': 'Model private agreement', 'lease': 'Model ground lease', 'agreement': 'Model development agreement', 'module': 'Module L-1', 'm2': 'Module M2', 'm3': 'Module M3'}
BANK = {'fiber to anchor institutions': 'Section 8.4 Fiber to anchor', 'backup power and communications at community facilities': 'Section 8.5 Backup power', 'first offer on the site': 'Section 8.6 First offer', 'shade trees': 'Form for Section 8.7: Shade trees',
        'invasive plant control on neighboring conservation land': 'Form for Section 8.7: Invasive plant', 'habitat restoration': 'Form for Section 8.7: Habitat', 'upgrades to community buildings': 'Form for Section 8.7: Upgrades', 'harvested stormwater for irrigation': 'Form for Section 8.7: Harvested',
        'fire break and burn-crew access': 'Form for Section 8.7: Fire break', 'the heritage of the site': 'Form for Section 8.7: Heritage', 'a site for public environmental instruments': 'Form for Section 8.7: Site for public', 'wage floor': '(b) Wage floor', 'automation transition': '(a) Automation transition'}
ANCHOR = {  # where an item's text starts, when its first words are not a heading of their own
    ('module', 'manufacturing edition'): 'Units. The Share includes', ('module', 'food banks and food pantries'): '(a) Quantities', ('module', 'delivery runs'): '(2) [', ('cba', 'Community Payment'): 'Section 5.6 Amount', ('cba', 'First-source hiring'): 'Section 7.1 First-source', ('cba', 'Training equipment'): 'Section 7.4 Training',
    ('cba', 'Module M3'): 'Section 5.1 Commitment', ('bank', 'right of first refusal on computing equipment'): 'Section 8.3 Retired', ('bank', 'Recovered heat'): 'Section 8.2 Recovered', ('bank', 'Wage floor'): '(b) Wage floor', ('bank', 'Automation transition'): '(a) Automation transition',
    ('m2', 'Emergency Power for C'): '(1) The Developer shall provide emergency power', ('agreement', 'Payment for First Responders'): 'Section 4.3 Payment', ('agreement', 'Shared Conduit'): 'Section 4.5 Shared', ('agreement', 'Truck Parking'): 'Section 4.10 Truck', ('clauses', 'Heat and rest'): '(e) Heat and rest', ('clauses', 'Measures for diesel exhaust and noise'): 'Section 8.2 Measures', ('clauses', 'Retired equipment'): 'Section 8.3 Retired'}
SKIP = {'Form for Section 8.7: A historic resource on the site': '(b) Recording.', 'Form for Section 8.7: Burial grounds on the site': '(b) Survey.', 'Form for Section 8.7: Heritage': '(g) [Public access to a historic resource.', '(a) Automation transition': '(iv) Paid retraining.', 'Section 4.5 Shared': 'In that trenching,'}   # where the item itself starts, past definitions, notices and the law as it stands
for w in ('Fiber to anchor institutions', 'Backup power and communications at community facilities', 'First offer on the site'): ANCHOR['bank', w] = BANK[w.lower()]


def words(f):
    t = re.sub(r'(?s)<(script|style|nav|header|footer)\b.*?</\1>', ' ', f.read_text(encoding='utf-8'))
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t))).replace('\\_', '_').replace('** **', ' ')


def page(place, dc, doc, part):
    base = READ / f'{place}-{"data-centers" if dc else "logistics-manufacturing"}' / 'instruments'
    fs = sorted(f for f in glob.glob(str(base / (DC if dc else LM)[doc].format(p=part) / 'index.html')) if '-city' not in f and 'annotated' not in f)
    assert len(fs) == 1, (place, doc, fs); return pathlib.Path(fs[0])


def opening(t, anchor):
    """From the anchor's last place in the document that has text after it: its note on use left out, whole sentences, about 30 to 75 words."""
    best = ''
    for m in re.finditer(re.escape(anchor), t):
        s = t[m.start():m.start() + (9000 if anchor in SKIP else 2600)]
        s = re.sub(r'^Form for Section 8\.7: ', '', s)
        u = re.match(r'([^\[]{0,110}?)\[(?:Use|Optional\. Include) ', s)
        if u:
            d, k = 0, u.end(1)
            for k in range(u.end(1), len(s)):
                d += (s[k] == '[') - (s[k] == ']')
                if d == 0: break
            s = s[k + 1:].strip()
        if anchor in SKIP:
            if SKIP[anchor] not in s: continue
            s = s[s.index(SKIP[anchor]):]
        e = re.search(r'\] \(\d\) ?\[| Section \d+\.\d+ [A-Z]' + (r'| \(c\) ' if anchor.startswith('(b)') else ''), s[20:])   # the next item's text
        if e: s = s[:20 + e.start()]
        out = ''
        for x in re.split(r'(?<=[.;])\s+(?=[A-Z(\[])', s):
            if len(out.split()) >= 30: break
            out = (out + ' ' + x).strip()
        w = out.split()
        if len(w) > 85: out = ' '.join(w[:75]); out = out[:out.rfind(',')] if ',' in out[200:] else out
        if len(out.split()) >= 12: best = best if len(best.split()) >= 30 and len(out.split()) < 30 else out
    return best


if __name__ == '__main__':
    check = '--check' in sys.argv; bad = []; n = 0
    for pf in sorted((R / 'src' / 'places').glob('*/place.json')):
        place = pf.parent.name; out = {}
        if check: out = json.loads((FULL / f'{place}.json').read_text(encoding='utf-8'))
        for kind, part in (('automated-manufacturing', 'manufacturing'), ('data-centers', None), ('logistics', 'logistics')):
            items = json.loads((R / 'src' / 'items' / f'{kind}.json').read_text(encoding='utf-8'))
            if check:
                if [x['name'] for x in out[kind]] != [i['name'] for i in items]: bad.append(f'{place}, {kind}: not the items of src/items/')
                for x in out[kind]:
                    n += 1
                    if x['text'] not in words(R / 'docs' / x['page'] / 'index.html'): bad.append(f'{place}, {kind}, {x["name"]}: not word for word')
                continue
            rows = []
            for i in items:
                src = [tuple(x) for x in i['in']]; doc, w = src[-1] if src[-1][0] == 'm2' else src[0]; dc = part is None
                if doc == 'clauses' and w in BANK: doc, anchor, dc = 'bank', BANK[w], True
                else: anchor = ANCHOR.get((doc, w), ('Form for Section 8.7: ' if doc in ('clauses', 'bank') else '') + w)
                f = page(place, dc, doc, part); t = opening(words(f), anchor); n += 1
                if not t: bad.append(f'{place}, {kind}, {i["name"]}: nothing after {anchor!r} in {f.parent.name}')
                rows.append({'name': i['name'], 'doc': TITLE[doc], 'page': f.parent.relative_to(R / 'docs').as_posix() + '/', 'text': t})
            out[kind] = rows
        if not check: FULL.mkdir(exist_ok=True); (FULL / f'{place}.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('\n'.join(bad) if bad else f'PASS: {n} openings'); sys.exit(bool(bad))
