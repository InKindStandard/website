"""Put a release's Word copies in docs/word/, each with the words of its text file, and compare them.

    python3 tools/word_copies.py FOLDER     bring in FOLDER, laid out as docs/files/<release>/ is
    python3 tools/word_copies.py            compare every copy with its text file

A copy carries no personal name, as the reading pages do not. The text files are the true text and are never changed here.
"""
import html, pathlib, re, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build

FILES, WORD = ROOT / 'docs' / 'files' / build.CURRENT, ROOT / 'docs' / 'word' / build.CURRENT


def words(text): return re.findall(r'[^\W_]+', text)


def of_text(path):
    text = re.sub(r'<!--.*?-->', '', build.without_name(path.read_text(encoding='utf-8')), flags=re.S)
    return words(''.join(html.unescape(re.sub(r'\]\((?:https?|#|mailto)[^)]*\)', ']', text)).split('*')))


def of_word(path):
    with zipfile.ZipFile(path) as z: x = z.read('word/document.xml').decode('utf-8')
    return words(html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'</w:p>|<w:br/>|<w:tab/>|</w:tc>', '\n', x))))


def text_of(copy):
    return next((q for e in build.FORMATS if (q := FILES / copy.relative_to(WORD).with_suffix(e)).is_file()), None)


def bring(folder):
    for p in sorted(folder.rglob('*.docx')):
        to = WORD / p.relative_to(folder); to.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(p) as z, zipfile.ZipFile(to, 'w', zipfile.ZIP_DEFLATED) as out:
            for i in z.infolist():
                data = z.read(i)
                if i.filename == 'word/document.xml':
                    data = re.sub(r'(<w:t\b[^>]*>)([^<]*)', lambda m: m.group(1) + build.without_name(m.group(2)), data.decode('utf-8')).encode('utf-8')
                same = zipfile.ZipInfo(i.filename, (2026, 12, 25, 0, 0, 0)); same.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(same, data)


def faults():
    bad = []
    for p in sorted(WORD.rglob('*.docx')):
        t = text_of(p)
        if t is None: bad.append(f'{p.relative_to(ROOT)}: no text file of that name')
        elif of_text(t) != of_word(p): bad.append(f'{p.relative_to(ROOT)}: its words are not those of {t.name}')
    return bad


if __name__ == '__main__':
    if len(sys.argv) > 1: bring(pathlib.Path(sys.argv[1]))
    found = faults(); print('\n'.join(found) if found else f'{len(list(WORD.rglob("*.docx")))} Word copies, each with the words of its text file'); sys.exit(bool(found))
