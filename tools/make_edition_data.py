#!/usr/bin/env python3
"""Makes src/releases/<release>/<edition>.json for each edition of a release that has editions (since Release 2026.5),
from the edition's own files, so that every name and description on its page is the release's own words.
  python3 tools/make_edition_data.py 2026.5            write the files
  python3 tools/make_edition_data.py 2026.5 --check    fail if a saved file differs from what this makes

Where each part comes from:
  document names        the tables in the Florida editions' change logs; the Georgia and South Carolina texts of a document keep its name
  descriptions          the "Contents" tables and lines of the two README files
  record names          the table at the top of 000_START_HERE.md
  where to begin        the first sentence of each step in 000_START_HERE.md, with each file's name replaced by its document's name
  known gaps            002_MANIFEST.txt
A county text and its city edition are one entry with two copies. The labels on the copies, and the names of the About,
navigation and license files, are this site's own. The tool stops if any hosted file has no place in its edition's list.
"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
if len(sys.argv) < 2 or sys.argv[1].startswith('-'): sys.exit('Give the release, for example: python3 tools/make_edition_data.py 2026.5')
rel = sys.argv[1]
FILES, OUT = ROOT / 'docs' / 'files' / rel, ROOT / 'src' / 'releases' / rel
CH = f'CHANGELOG_v{rel}.md'
NAV = [('000_START_HERE.md', 'Start here', True), (CH, 'Change log', True), ('002_MANIFEST.txt', "List of the release's files (manifest)", False),
       ('LICENSE_RECORD_1_CC0.txt', 'License for Record 1', True), ('LICENSE_RECORD_2_CCBY.txt', 'License for Record 2', True)]
def stop(msg): sys.exit(f'The edition tool stopped: {msg}')
def need(ok, msg):
    if not ok: stop(msg)
def stem_of(name):
    """(the document's key, shared by its county and city texts and by the three states; its version; whether it is a city edition; the copy)"""
    s = re.sub(r'\.(?:md|txt)$', '', name)
    copy = (re.search(r'_(annotated|clean)$', s) or [None, ''])[1]; s = re.sub(r'_(?:annotated|clean)$', '', s)
    m = re.search(r'_v(\d+)_(\d+)(?=_|$)', s); r = re.search(r'_Release_(\d{4})_(\d+)$', s)
    ver = f'{m[1]}.{m[2]}' if m else f'Release {r[1]}.{r[2]}' if r else ''
    if m: s = s[:m.start()] + s[m.end():]
    if r: s = s[:r.start()]
    city = s.startswith('City_') or s.endswith('_City') or '_City_' in s
    s = re.sub(r'_(?:Florida|Georgia|South_Carolina)(?=_|$)', '', s)
    s = re.sub(r'^City_Procedure', 'County_Procedure', s).replace('_for_City_Facilities', '_for_County_Facilities')
    s = re.sub(r'_City(?=_|$)', '', s)
    return s, ver, city, copy
def city_name(name):
    """Two documents carry the county's own word in their names, and their city editions say City."""
    return name.replace('County Procedure', 'City Procedure').replace('County Facilities', 'City Facilities')
def kind_of(key):
    if 'Logistics' in key and 'Module_L-1' not in key: return 'logistics'
    return 'manufacturing' if 'Manufacturing' in key else 'both'
def titles(ed):
    """The change log's rows that give a document and its version."""
    log = (FILES / ed / 'instruments' / CH).read_text(encoding='utf-8')
    rows = [[c.strip() for c in l.strip('| ').split('|')] for l in log[log.index('## 2. '):].split('\n') if l.startswith('| ')]
    rows = [r for r in rows if r[0] not in ('Instrument', 'Commentary', 'Document', 'File') and not set(r[0]) <= {'-'} and any(re.fullmatch(r'v\d+\.\d+|Release \d{4}\.\d+', c) for c in r[1:])]
    return rows
def version_in(row, ver):
    return any(c.lstrip('v') == ver for c in row[1:])
# The names, by key, from the Florida editions: each name's row in the change log gives the version its file carries.
NAMES = {
 'Model_Data_Center_Standards_Ordinance': 'Model Data Center Standards Ordinance, with Exhibit A, Data Center Standards',
 'Data_Center_Technical_Manual': 'Data Center Technical Manual (Exhibit B to the Standards Ordinance)',
 'Module_M1_Review_Procedure': 'Module M1, Conditional Use Review',
 'County_Procedure_and_Records_Kit': 'County Procedure and Records Kit',
 'Model_Data_Center_Public_Safety_Impact_Fee_Ordinance': 'Model Data Center Public Safety and Emergency Power Impact Fee Ordinance',
 'Model_HCDA': 'Model Host Community Development Agreement',
 'Model_HCDA_Exhibits_and_Forms': 'Model Host Community Development Agreement: Exhibits and Forms',
 'Supplemental_Operating_Covenants_Schedule': 'Schedule of Supplemental Operating Covenants (Exhibit "S")',
 'Module_M2_Emergency_Power_for_County_Facilities': 'Module M2, Emergency Power for County Facilities',
 'Exhibit_B_Outline_and_Methodology': 'Exhibit "B-1" Outline and Methodology',
 'Model_Ground_Lease': 'Model Ground Lease',
 'Module_M3_Civic_Compute_Allocation': 'Module M3, Civic Compute Allocation',
 'Module_M3_Options': 'Module M3 Options',
 'Model_Community_Benefits_Agreement': 'Model Community Benefits Agreement',
 'CBA_Clause_Bank': 'Community Benefits Agreement Clause Bank',
 'Drafters_Notes': "Drafter's Notes",
 'Plain_Language_Guide': 'Plain Language Guide',
 'Open_Legal_Questions': 'Open Legal Questions',
 'In_Kind_Eligibility_and_Characterization_Test': 'In-Kind Eligibility and Characterization Test',
 'Consideration_Adequacy_and_Fit_Test': 'Consideration Adequacy and Fit Test',
 'Model_Logistics_Facility_Standards_Ordinance': 'Model Logistics Facility Standards Ordinance, with Exhibit A, Logistics Facility Standards',
 'County_Procedure_and_Records_Kit_Logistics_Edition': 'County Procedure and Records Kit, Logistics Edition',
 'Model_HCDA_Logistics_Edition': 'Model Host Community Development Agreement, Logistics Edition, with its exhibits and forms',
 'Logistics_Exhibit_B-1_Outline_and_Method': 'Exhibit "B-1" Outline and Method, for logistics facilities',
 'Model_Ground_Lease_Logistics_Edition': 'Model Ground Lease, Logistics Edition',
 'Logistics_Lease_Exhibit_S': 'Schedule of Supplemental Operating Covenants (Exhibit "S" to the logistics ground lease)',
 'Model_Community_Benefits_Agreement_Logistics_Edition': 'Model Community Benefits Agreement, Logistics Edition',
 'Logistics_Clause_Set_Private_Agreement': 'Logistics Clause Set, for the private agreement',
 'Model_HCDA_Manufacturing_Edition': 'Model Host Community Development Agreement, Manufacturing Edition, with its exhibits and forms',
 'Manufacturing_Exhibit_B-1_Outline_and_Method': 'Exhibit "B-1" Outline and Method, for manufacturing plants',
 'Model_Ground_Lease_Manufacturing_Edition': 'Model Ground Lease, Manufacturing Edition',
 'Manufacturing_Lease_Exhibit_S': 'Schedule of Supplemental Operating Covenants for plants (Exhibit "S" to the manufacturing ground lease)',
 'Model_Community_Benefits_Agreement_Manufacturing_Edition': 'Model Community Benefits Agreement, Manufacturing Edition',
 'Manufacturing_Clause_Set_Private_Agreement': 'Manufacturing Clause Set, for the private agreement',
 'Model_Incentive_Conditions_Agreement': 'Model Incentive Conditions Agreement',
 'Module_L-1_Logistics_Share': 'Module L-1, Standing Share of Logistics Capacity',
 'Drafters_Notes_Logistics': "Drafter's Notes, Logistics",
 'Drafters_Notes_Manufacturing': "Drafter's Notes, Automated Manufacturing",
 'Drafters_Notes_Incentive_Conditions_Agreement_Part_A': "Drafter's Notes, Model Incentive Conditions Agreement, Part A",
 'Drafting_Notes_by_Section': 'Drafting Notes by Section',
 'Plain_Language_Guide_Logistics': 'Plain Language Guide, Logistics',
 'Plain_Language_Guide_Manufacturing': 'Plain Language Guide, Automated Manufacturing',
 'Explainer_Logistics_Residents': 'Explainer for Residents, Logistics',
 'Explainer_Manufacturing_Residents': 'Explainer for Residents, Automated Manufacturing',
 'Open_Legal_Questions_Logistics': 'Open Legal Questions, Logistics',
 'Open_Legal_Questions_Manufacturing': 'Open Legal Questions, Automated Manufacturing',
 'In_Kind_Eligibility_and_Characterization_Test_Logistics': 'In-Kind Eligibility and Characterization Test, logistics',
 'In_Kind_Eligibility_and_Characterization_Test_Manufacturing': 'In-Kind Eligibility and Characterization Test, manufacturing',
 'Consideration_Adequacy_and_Fit_Test_Logistics': 'Consideration Adequacy and Fit Test, logistics',
 'Consideration_Adequacy_and_Fit_Test_Manufacturing': 'Consideration Adequacy and Fit Test, manufacturing'}
def check_names():
    """Each name above is a row of a Florida change log, with the version its Florida file carries."""
    for ed in ('florida-data-centers', 'florida-logistics-manufacturing'):
        rows = titles(ed)
        for rec in ('instruments', 'guide'):
            for f in sorted((FILES / ed / rec).iterdir()):
                if f.name in {n for n, _, _ in NAV} or f.name.startswith('README'): continue
                key, ver, city, _ = stem_of(f.name); need(key in NAMES, f'{f.name}: no name for {key}')
                name = re.sub(r'(Test), (?:logistics|manufacturing)$', r'\1, Florida (logistics; manufacturing)', NAMES[key])
                hit = [r for r in rows if r[0] == name]
                need(len(hit) == 1, f'{ed}: "{name}" is not one row of the change log')
                need(version_in(hit[0], ver), f'{f.name}: the change log gives {hit[0][1:]} for "{name}"')
def abouts(text, names):
    """Each file's description: the README's table rows, then its lines on the files published once."""
    out = {}
    block = text[text.index('## Contents'):]; block = block[:block.index('\n## ', 5)]
    for files, about in re.findall(r'^\| (`[^|]+?) \| (.+?) \|$', block, flags=re.M):
        for f in re.findall(r'`([^`]+)`', files): out[f] = about
    for f, about in re.findall(r'Published once: `([^`]+)`, (.+)\.$', block, flags=re.M): out[f] = about[0].upper() + about[1:]
    m = re.search(r'^Commentary: (.+)$', block, flags=re.M)
    if m:
        for part in re.split(r'[;,] (?:and )?(?=`Draft)', m[1].rstrip('.')):
            fs = re.findall(r'`([^`]+)`', part); about = re.sub(r'^(?:`[^`]+`(?: and )?)+[:,] ', '', part).strip()
            need(fs and about and not about.startswith('`'), f'the README\'s line on commentary: {part[:60]}')
            for f in fs: out[f] = about[0].upper() + about[1:]
    return out
def make(ed):
    d = FILES / ed; zen = json.loads((OUT / f'{ed}.zenodo.json').read_text(encoding='utf-8'))
    need(zen['edition'] == ed and zen['release'] == rel, f'{ed}: the saved Zenodo list names another edition')
    start = (d / 'instruments' / '000_START_HERE.md').read_text(encoding='utf-8'); manifest = (d / 'instruments' / '002_MANIFEST.txt').read_text(encoding='utf-8')
    have = {k: [f['name'] for f in r['files']] for k, r in zen['records'].items()}
    nav = [n for n, _, _ in NAV]; lists = {}; title_of = {}
    for rec, names in have.items():
        need({p.name for p in (d / rec).iterdir()} == set(names), f'{ed}/{rec}: the hosted files are not the saved Zenodo list\'s')
        readme = next(n for n in names if n.startswith('README_RECORD_'))
        text = (d / rec / readme).read_text(encoding='utf-8'); about = abouts(text, names)
        order = [m for m in re.findall(r'`([A-Za-z0-9_.-]+)`', text[text.index('## Contents'):])]
        docs = {}
        for n in names:
            if n in nav or n == readme: continue
            key, ver, city, copy = stem_of(n); need(key in NAMES, f'{ed}/{rec}/{n}: no name for {key}')
            docs.setdefault(key, []).append((city, copy, ver, n)); title_of[n] = city_name(NAMES[key]) if city else NAMES[key]
        out = []
        pos = lambda n: next((i for i, o in enumerate(order) if n == o or n.startswith(o + '_') or n.startswith(o + '.')), 999)
        for key, fs in sorted(docs.items(), key=lambda kv: min(pos(x[3]) for x in kv[1])):
            fs.sort(); main = [f for f in fs if not f[0]] or fs; ver = main[0][2]; n0 = main[0][3]
            a = about.get(n0) or about.get(re.sub(r'(?:_annotated|_clean)?\.\w+$', '', n0)); need(a, f'{ed}: {n0} has no description in {readme}')
            pre = NAMES[key] + '. '
            if a.startswith(pre): a = a[len(pre):]
            has_city = any(f[0] for f in fs); copies = []
            for city, copy, v, n in fs:
                who = ('City edition' if city else 'County text') if has_city else ''
                c = {'annotated': 'annotated copy', 'clean': 'clean copy', '': ''}[copy]
                label = ', '.join(x for x in (who, c) if x) or 'Open the file'
                label = label[0].upper() + label[1:] + (f', version {v}' if v != ver else '')
                copies.append({'file': n, 'label': label, **({'name': city_name(NAMES[key])} if city and city_name(NAMES[key]) != NAMES[key] else {})})
            out.append({'name': NAMES[key], 'version': ver, 'about': a, 'source': readme, 'kind': kind_of(key), 'files': copies})
        out.append({'name': f'About Record {1 if rec == "instruments" else 2}', 'version': '', 'about': '', 'source': '', 'kind': 'both', 'files': [{'file': readme, 'label': 'Open the file'}]})
        lists[rec] = out
    both = set(have['instruments']) & set(have['guide']); need(both == set(nav), f'{ed}: the files in both records are {sorted(both)}')
    for n in nav: need((d / 'instruments' / n).read_bytes() == (d / 'guide' / n).read_bytes(), f'{ed}: {n} differs between the two records')
    def man(n):
        m = re.search(r'^  ' + re.escape(n) + r'\n\s+(?:\d+ words\s+)?(.+)$', manifest, flags=re.M); need(m, f'{ed}: {n} is not in the manifest'); return m[1].strip()
    shared = [{'name': t, 'version': '', 'about': man(n) if desc else '', 'source': '002_MANIFEST.txt' if desc else '', 'record': 'instruments', 'files': [{'file': n, 'label': 'Open the file'}]} for n, t, desc in NAV]
    begin = []
    for step in re.findall(r'^\d\. (.+)$', start[start.index('## Where to begin'):start.index('## Which instrument')], flags=re.M):
        first = re.split(r'(?<=[a-z])\. (?=[A-Z*])', step)[0].rstrip('.') + '.'
        files = []
        def put(m):
            n = m[1]; need(n in title_of, f'{ed}: the start-here file names {n}, which is not hosted')
            files.append({'name': title_of[n] + (', city edition' if stem_of(n)[2] else ''), 'file': n, 'record': next(k for k, v in have.items() if n in v)}); return '{%d}' % (len(files) - 1)
        begin.append({'text': re.sub(r'(?:\*\*)?`([^`]+)`(?:\*\*)?', put, first), 'files': files})
    need(len(begin) == 4, f'{ed}: {len(begin)} steps in "Where to begin"')
    rows = {n: (a.strip(), b.strip()) for n, a, b in re.findall(r'^\| (\d)\. ([^|]+?) \| ([^|]+?) \| [^|]+ \| `[^`]+` \|$', start, flags=re.M)}
    gaps = re.sub(r'\s+', ' ', re.search(r'Known gaps: .+?\.(?=\n\n)', manifest, flags=re.S)[0])
    free = 'You may adopt, adapt, excerpt and codify this material without attribution and without permission.'
    trace = 'If these instruments inform an adopted ordinance or executed agreement, a citation to the deposit DOI helps others trace provenance and locate errata.'
    need(free in (d / 'instruments' / 'README_RECORD_1_INSTRUMENTS.md').read_text(encoding='utf-8'), f'{ed}: the sentence on adopting without attribution is gone')
    need(trace in re.sub(r'\s+', ' ', (d / 'instruments' / 'LICENSE_RECORD_1_CC0.txt').read_text(encoding='utf-8')), f'{ed}: the sentence on citing the DOI is gone')
    records = []
    for n, key in (('1', 'instruments'), ('2', 'guide')):
        z = zen['records'][key]; need(f'`{z["doi"]}`' in start, f'{ed}: the start-here file does not give {z["doi"]}')
        records.append({'key': key, 'label': f'Record {n}: {rows[n][0]}', 'contents': rows[n][1], 'license': z['license'], 'doi': z['doi'],
                        'notes': [{'text': free, 'source': 'README_RECORD_1_INSTRUMENTS.md'}, {'text': trace, 'source': 'LICENSE_RECORD_1_CC0.txt'}] if n == '1' else [],
                        'credit': None if n == '1' else {'text': 'To credit this record, use the attribution in its license file', 'link': 'its license file', 'file': 'LICENSE_RECORD_2_CCBY.txt'}})
    return {'release': rel, 'edition': ed, 'made_from': 'the two README files, 000_START_HERE.md, 002_MANIFEST.txt and the Florida editions\' change logs',
            'title': zen['records']['instruments']['title'].rsplit(' (Release', 1)[0], 'gaps': gaps, 'records': records, 'begin': begin,
            'instruments': lists['instruments'], 'guide': lists['guide'], 'shared': shared}
if __name__ == '__main__':
    check_names(); bad = []
    for z in sorted(OUT.glob('*.zenodo.json')):
        ed = z.name[:-len('.zenodo.json')]; text = json.dumps(make(ed), indent=1, ensure_ascii=False) + '\n'; f = OUT / f'{ed}.json'
        if '--check' in sys.argv:
            if not f.is_file() or f.read_text(encoding='utf-8') != text: bad.append(ed)
        else: f.write_text(text, encoding='utf-8', newline='\n'); print(ed, {k: len(json.loads(text)[k]) for k in ('instruments', 'guide', 'begin')})
    if bad: sys.exit('src/releases differs from what the edition tool makes: ' + ', '.join(bad))
    if '--check' in sys.argv: print('the editions\' data matches their files')
