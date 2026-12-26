"""Open every page at desktop widths, from a small laptop to a very wide screen, and name any text that is squeezed: a word broken over two lines, or a block of four lines or more with only a few letters on each.
The browser check (look_check.py) stops at 1,280 pixels; this one takes about half a minute a width.

    CHROME=/path/to/chrome CHROME_ARGS=--no-sandbox python3 checks/wide_check.py
    WIDTHS="1440 1920" PAGES="/sponsors/ /contact/" ... python3 checks/wide_check.py     only these widths, only these pages
"""
import collections, functools, http.server, os, pathlib, sys, threading
from playwright.sync_api import sync_playwright

PUB = pathlib.Path(__file__).resolve().parent.parent / 'docs'
WIDTHS = [int(w) for w in os.environ.get('WIDTHS', '1024 1280 1366 1536 1920 2560 3840 5120').split()]
PAGES = ['/' if f.parent == PUB else f'/{f.parent.relative_to(PUB).as_posix()}/' for f in sorted(PUB.rglob('index.html')) if 'http-equiv="refresh"' not in f.read_text(encoding='utf-8')[:3000]]
if os.environ.get('PAGES'): PAGES = os.environ['PAGES'].split()
FIND = r'''() => {
  document.querySelectorAll('details').forEach(d => d.open = true);
  const out = [], done = new Set(), walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  if (document.documentElement.scrollWidth > innerWidth) out.push(['the page scrolls sideways', 'html', '']);
  while (walk.nextNode()) {
    const n = walk.currentNode; let e = n.parentElement;
    if (!n.data.trim() || e.closest('.vh,.skip,script,style,noscript,.print-only') || !e.getClientRects().length) continue;
    if (/^https?:/.test((e.closest('a') || e).textContent.trim())) continue;   // a web address may break anywhere
    const block = (() => { let b = e; while (b.parentElement && getComputedStyle(b).display === 'inline') b = b.parentElement; return b; })();
    const name = (b => b.tagName.toLowerCase() + (b.className && b.className.split ? '.' + b.className.trim().split(/\s+/).join('.') : ''))(block);
    if (getComputedStyle(block).writingMode !== 'horizontal-tb') out.push(['sideways text', name, n.data.trim().slice(0, 40)]);
    for (const m of n.data.matchAll(/(?<![\w./%@\u00ad])[A-Za-z]{2,18}(?![\w./%@\u00ad])/g)) {
      const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
      const tops = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
      if (tops.size > 1) { out.push(['a broken word', name, m[0]]); break; }
    }
    if (done.has(block) || block.closest('td,th')) continue; done.add(block);
    if ([...block.children].some(c => getComputedStyle(c).display !== 'inline')) continue;
    const r = document.createRange(); r.selectNodeContents(block);
    const lines = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top / 8))).size;
    if (lines >= 4 && block.innerText.trim().length / lines < 8) out.push(['a thin column', name, block.innerText.trim().slice(0, 40)]);
  }
  return out;
}'''


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def main():
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(PUB)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    found = collections.defaultdict(list)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split())
        for w in WIDTHS:
            page = browser.new_page(viewport={'width': w, 'height': 900}, reduced_motion='reduce')
            for at in PAGES:
                page.goto(f'http://127.0.0.1:{server.server_port}{at}', wait_until='load')
                for what, where, text in page.evaluate(FIND): found[w, what, where].append((at, text))
            page.close()
        browser.close()
    print(f'wide check: {len(PAGES)} pages at {", ".join(map(str, WIDTHS))} pixels')
    for (w, what, where), hits in sorted(found.items()): print(f' - {w}: {what} in {where} on {len({a for a, _ in hits})} pages, such as {hits[0][0]}: "{hits[0][1]}"')
    print('PROBLEMS' if found else 'PASS'); sys.exit(bool(found))


main()
