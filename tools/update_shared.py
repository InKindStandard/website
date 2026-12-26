"""Bring in a newer public copy of the files the lists are made from (src/shared/), and say what changed for the pages.

    python3 tools/update_shared.py FOLDER          compare FOLDER with src/shared/ and write nothing
    python3 tools/update_shared.py FOLDER --write  put it in place, with its checksums; then run build.py and checks/check_site.py

FOLDER is what the shared files' own tool writes with its command "export". A private preview is refused.
"""
import hashlib, json, pathlib, shutil, sys

HERE = pathlib.Path(__file__).resolve().parent.parent / 'src' / 'shared'
FILES = ('answers.json', 'copy.json', 'documents.json', 'items.json', 'kinds.json', 'places.json')


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith('--'): sys.exit(__doc__)
    new = pathlib.Path(sys.argv[1]); read = lambda d, n: json.loads((d / n).read_text(encoding='utf-8'))
    missing = [n for n in FILES if not (new / n).is_file()]
    if missing: sys.exit(f'{new} has no {", ".join(missing)}')
    if read(new, 'copy.json') != {'preview': False}: sys.exit('This is a private preview, not the public copy. Nothing was changed.')
    key = lambda a: (a['place'], a['kind'], a['item'], a['variant'], a['option'], a['route'])
    was, now = ({key(a): a['status'] for a in read(d, 'answers.json')} for d in (HERE, new))
    items_was, items_now = ({i['slug']: i['short'] for i in read(d, 'items.json')} for d in (HERE, new))
    for k in sorted(set(was) & set(now)):
        if was[k] != now[k]: print('status', was[k], 'to', now[k], *k[:3], k[5], sep=' | ')
    for s in sorted(set(items_was) | set(items_now)):
        if items_was.get(s) != items_now.get(s): print('item', s, items_was.get(s), 'to', items_now.get(s), sep=' | ')
    gone = sorted(set(items_was) - set(items_now))
    print(f'{len(now)} answers, {len(set(now) - set(was))} new, {len(set(was) - set(now))} gone; {len(items_now)} items')
    if gone: print('These addresses would stop working, and an address never changes once its page is public: ' + ', '.join(gone))
    if '--write' not in sys.argv: return
    if gone: sys.exit('Nothing was changed.')
    for n in FILES: shutil.copyfile(new / n, HERE / n)
    (HERE / 'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256((HERE / n).read_bytes()).hexdigest()}  {n}\n' for n in FILES), encoding='utf-8', newline='\n')
    print('src/shared/ is brought up to this copy')


main()
