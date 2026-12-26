"""Try the site with made-up places and a made-up kind of project, in a temporary copy. Nothing here is written to the repository or published.

    python3 tools/try_new_place.py            (a fourth place and a fourth kind)
    python3 tools/try_new_place.py 10         (ten places)   or any other number
    python3 tools/try_new_place.py 4 --keep   (leaves the copy, and prints where, so that its pages can be opened)

What a new place needs, in src/places/<key>/ (the key is its name in lower case, with hyphens):
  place.json          name; type ("state" or another word); words (what its local governments are called); updated; description; limits, its answer to each question of limit_questions.json;
                      guide_answers, one for each question in src/places/guide_questions.json. "steps": a set's key, where that set has the eight steps
  outline.json        its map: box and paths
  county_status.json  the kind of project it is about, the day read and each county's status; left out until its counties have been checked
What a new kind needs, in src/kinds/<key>.json:
  name; one and many, as in a sentence; icon; set, the key its documents are released under; part, its heading's anchor where it shares a set; guide_suffix; holds_in_words; edition_note;
  share, its example on Home; documents, from src/kinds/documents.json; guide, its paragraphs on the guide page
And each set's data files in src/releases/<release>/, named <place>-<set> (the runbook, section 4), and the lists' lines in src/shared/ (tools/update_shared.py).
A place or kind with no briefing text yet builds without its briefings, and the check then names them as missing.
"""
import hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RELEASE = '2026.5'
NAMES = ['Examplia', 'Northmade', 'Otherland', 'Placeholder', 'Sampleton', 'Testmark', 'Unreal', 'Westmade']


def copy_set(to, old, new):
    """A made-up set: a real one's files under a made-up key."""
    for end in ('.json', '.zenodo.json'):
        f = to / 'src' / 'releases' / RELEASE
        text = (f / (old + end)).read_text(encoding='utf-8').replace(old, new)
        for m in sorted(set(re.findall(r'zenodo\.(\d+)', text))):   # a made-up number for each record, since no two sets share one
            text = text.replace(m, str(90000000 + zlib.crc32((new + m).encode()) % 9999999))
        (f / (new + end)).write_text(text, encoding='utf-8')
    shutil.copytree(to / 'docs' / 'files' / RELEASE / old, to / 'docs' / 'files' / RELEASE / new)


def share(to, names):
    """The made-up places' and kind's lines in the shared files: Georgia's, under the made-up keys."""
    d = to / 'src' / 'shared'; read = lambda n: json.loads((d / f'{n}.json').read_text(encoding='utf-8')); f = {n: read(n) for n in ('answers', 'documents', 'items', 'kinds', 'places')}
    was = {n: list(f[n]) for n in f}
    for n, name in enumerate(names):
        key = f'made-up-{n}'; to_key = lambda x: json.loads(json.dumps(x).replace('us-ga', key))
        f['places'] += [to_key(p) | {'name': name, 'slug': name.lower().replace(' ', '-')} for p in was['places'] if p['key'] == 'us-ga']
        f['documents'] += [to_key(x) for x in was['documents'] if x['place'] == 'us-ga']
        f['answers'] += [to_key(a) for a in was['answers'] if a['place'] == 'us-ga']
        if n == 0: f['answers'] += [to_key(a) | {'kind': 'example-plants'} for a in was['answers'] if a['place'] == 'us-ga' and a['kind'] == 'data-centers']
    f['kinds'] += [k | {'key': 'example-plants', 'name': 'Example plants', 'in_a_sentence': 'an example plant'} for k in was['kinds'] if k['key'] == 'data-centers']
    for n, x in f.items(): (d / f'{n}.json').write_text(json.dumps(x), encoding='utf-8')
    (d / 'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256(x.read_bytes()).hexdigest()}  {x.name}\n' for x in sorted(d.glob('*.json'))), encoding='utf-8')


def main():
    count = next((int(a) for a in sys.argv[1:] if a.isdigit()), 4)
    to = pathlib.Path(tempfile.mkdtemp(prefix='try-')) / 'site'
    shutil.copytree(ROOT, to, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    have = len(list((to / 'src' / 'places').glob('*/place.json')))
    names = [NAMES[i] if i < len(NAMES) else f'Made-up place {i + 1}' for i in range(count - have)]
    for n, name in enumerate(names):
        key = name.lower().replace(' ', '-'); here = to / 'src' / 'places' / key; here.mkdir()
        p = json.loads((to / 'src' / 'places' / 'georgia' / 'place.json').read_text(encoding='utf-8'))
        p |= {'name': name, 'description': f'A made-up place, to try the site: {name}.', 'limits': [{'answer': 'Made up.', 'why': '', 'questions': []}] * 7, 'guide_answers': ['Made up.'] * 4}
        (here / 'place.json').write_text(json.dumps(p), encoding='utf-8')
        shutil.copy(to / 'src' / 'places' / ('south-carolina', 'georgia', 'florida')[n % 3] / 'outline.json', here)   # a real place's map, under a made-up name
        for x in ('data-centers', 'logistics-manufacturing'): copy_set(to, f'georgia-{x}', f'{key}-{x}')
    if names:
        k = json.loads((to / 'src' / 'kinds' / 'data-centers.json').read_text(encoding='utf-8'))
        k |= {'name': 'Example plants', 'one': 'an example plant', 'many': 'example plants', 'set': 'example-plants', 'share': {'name': 'A made-up share', 'line': 'A made-up example, to try the site.'}}
        (to / 'src' / 'kinds' / 'example-plants.json').write_text(json.dumps(k), encoding='utf-8')
        copy_set(to, 'georgia-data-centers', f'{names[0].lower()}-example-plants')
        share(to, names)
    built = subprocess.run([sys.executable, 'build.py'], cwd=to, capture_output=True, text=True)
    print((built.stdout + built.stderr).strip()[-600:])
    if built.returncode == 0:
        out = subprocess.run([sys.executable, 'checks/check_site.py'], cwd=to, capture_output=True, text=True)
        faults = [x[:260] for x in (out.stdout + out.stderr).splitlines() if x.startswith((' - ', 'Traceback')) or re.match(r'\w*Error', x)]
        mine = [x for x in faults if '000_START_HERE' in x or 'start-here' in x]   # the made-up sets carry a real set's files, so their record numbers cannot match
        faults = [x for x in faults if x not in mine]; print(f'{len(mine)} faults of the made-up sets themselves, left out')
        print(f'{len(faults)} problems named by the check'); print('\n'.join(faults))
    if '--keep' in sys.argv: print('kept at', to)
    else: shutil.rmtree(to.parent)


main()
