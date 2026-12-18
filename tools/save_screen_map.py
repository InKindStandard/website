"""Save the Florida map's outlines and each county's status from the Screen, for Florida's page (src/places/florida/outline.json and county_status.json).

    git clone https://github.com/InKindStandard/florida-data-center-screen screen   (then check out the commit to read)
    google-chrome --headless=new --no-sandbox --virtual-time-budget=8000 --dump-dom file://$PWD/screen/index.html > screen_dom.html
    python3 tools/save_screen_map.py screen_dom.html

Run it with tools/save_screen_words.py, from the same saved page: the build stops if the two are of different versions. It stops, and writes nothing,
if the Screen does not draw 67 counties, or gives one a status this file does not know.
"""
import html, json, pathlib, re, sys

OUT = pathlib.Path(__file__).resolve().parent.parent / 'src' / 'places' / 'florida'
STARTS = (('Paused', 'paused'), ('Bans', 'ban'), ('Not yet', 'unchecked'), ('No pause', 'none'))


def status(words):
    for start, name in STARTS:
        if words.startswith(start): return name
    if 'is pending' in words: return 'pending'
    sys.exit(f'save_screen_map: a status it does not know: {words!r}; nothing written')


page = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')
box = re.search(r'<svg\b[^>]*\bid="map"[^>]*>(.*?)</svg>', page, re.S)
paths = []
for tag in re.findall(r'<path\b[^>]*role="button"[^>]*>', box.group(1) if box else ''):
    label = html.unescape(re.search(r'aria-label="([^"]*)"', tag).group(1)); name, words = label.split(': ', 1)
    paths.append((name, status(words), re.search(r'\sd="([^"]*)"', tag).group(1)))
text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', page)))
version = re.search(r'Version (\d+ \w+ \d{4})', text); as_of = re.search(r'County status as of (\d+) (\w{3})\w* (\d{4})', text)
if len(paths) != 67 or not version or not as_of: sys.exit(f'save_screen_map: {len(paths)} counties, version {bool(version)}, date {bool(as_of)}; nothing written')
months = {m[:3]: m for m in 'January February March April May June July August September October November December'.split()}
line = OUT / 'outline.json'; d = json.loads(line.read_text(encoding='utf-8')); d['paths'] = [p for _, _, p in paths]
put = lambda f, o: f.write_text(json.dumps(o, separators=(',', ':'), ensure_ascii=False) + '\n', encoding='utf-8')
put(line, d)
put(OUT / 'county_status.json', {'kind': 'data-centers', 'screen_version': f'Version {version.group(1)}', 'status_as_of': f'{as_of.group(1)} {months[as_of.group(2)]} {as_of.group(3)}', 'counties': [[n, s] for n, s, _ in paths]})
print('saved', len(paths), 'counties, Version', version.group(1))
