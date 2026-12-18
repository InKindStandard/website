"""Try the site with made-up places and a made-up kind of project, in a temporary copy. Nothing here is written to the repository or published.

    python3 tools/try_new_place.py            (a fourth place and a fourth kind)
    python3 tools/try_new_place.py 10         (ten places)   or any other number
    python3 tools/try_new_place.py 4 --keep   (leaves the copy, and prints where, so that its pages can be opened)

What a new place needs, in src/places/<key>/ (the key is its name in lower case, with hyphens):
  place.json          name; type ("state" or another word); words (what its local governments are called); updated; description; law_line, the sentence on what its law bars;
                      guide_answers, one for each question in src/places/guide_questions.json. "items_from": "screen" only where the Screen is its record. "steps": a set's key, where that set has the eight steps
  outline.json        its map: box and paths
  items.json          source, the date checked, and the items with their status; left out until its own law has been read, and its page then says so
  county_status.json  the kind of project it is about, the day read and each county's status; left out until its counties have been checked
What a new kind needs, in src/kinds/<key>.json:
  name; one and many, as in a sentence; icon; set, the key its documents are released under; part, its heading's anchor where it shares a set; guide_suffix; holds_in_words; edition_note;
  share, its example on Home; documents, from src/kinds/documents.json; guide, its paragraphs on the guide page
And each set's data files in src/releases/<release>/, named <place>-<set> (RUNBOOK.md, section 4).
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile, zlib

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


def main():
    count = next((int(a) for a in sys.argv[1:] if a.isdigit()), 4)
    to = pathlib.Path(tempfile.mkdtemp(prefix='try-')) / 'site'
    shutil.copytree(ROOT, to, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    have = len(list((to / 'src' / 'places').glob('*/place.json')))
    names = [NAMES[i] if i < len(NAMES) else f'Made-up place {i + 1}' for i in range(count - have)]
    for n, name in enumerate(names):
        key = name.lower().replace(' ', '-'); here = to / 'src' / 'places' / key; here.mkdir()
        p = json.loads((to / 'src' / 'places' / 'georgia' / 'place.json').read_text(encoding='utf-8'))
        p |= {'name': name, 'description': f'A made-up place, to try the site: {name}.', 'law_line': 'This place is made up.', 'guide_answers': ['Made up.'] * 4}
        (here / 'place.json').write_text(json.dumps(p), encoding='utf-8')
        shutil.copy(to / 'src' / 'places' / ('south-carolina', 'georgia', 'florida')[n % 3] / 'outline.json', here)   # a real place's map, under a made-up name
        if n % 2: shutil.copy(to / 'src' / 'places' / 'georgia' / 'items.json', here)   # every other one has no list yet
        copy_set(to, 'georgia-data-centers', f'{key}-data-centers')
    if names:
        k = json.loads((to / 'src' / 'kinds' / 'data-centers.json').read_text(encoding='utf-8'))
        k |= {'name': 'Example plants', 'one': 'an example plant', 'many': 'example plants', 'set': 'example-plants', 'share': {'name': 'A made-up share', 'line': 'A made-up example, to try the site.'}}
        (to / 'src' / 'kinds' / 'example-plants.json').write_text(json.dumps(k), encoding='utf-8')
        copy_set(to, 'georgia-data-centers', f'{names[0].lower()}-example-plants')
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
