/* In-Kind Standard: the site's one script (decision sheet 15, X1 A, 17 November 2026; frame v0.6, sections 7 and 9).
   It adds, and nothing more: the color theme switch, the stepper's line, the reveal and the
   drawing of who is party to what; it closes the disclosures that the pages write open, and opens them again for print. Every page reads, links and prints in full without it.
   Nothing is hidden until this script has shown it can bring it back. No libraries, no network calls, no cookies.
   The theme choice is kept in the browser's own storage on this device, under "iks-theme", and nowhere else; a link to the Screen carries it after its #, which no site receives.
   When the device asks for reduced motion, the reveal, the drawing and the stepper's line do not run. */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'iks-theme';

  /* Theme: applied at once, before the page is drawn, so a saved choice never flashes the other colors. */
  function saved() { try { var v = window.localStorage.getItem(KEY); return v === 'light' || v === 'dark' ? v : ''; } catch (e) { return ''; } }
  function save(v) { try { if (v) window.localStorage.setItem(KEY, v); else window.localStorage.removeItem(KEY); } catch (e) { /* storage may be off: the choice then lasts for this page only */ } }
  function apply(v) { if (v) root.setAttribute('data-theme', v); else root.removeAttribute('data-theme'); }
  apply(saved());

  /* A choice carried from the Screen (screen.inkindstandard.org): a link from it ends in theme=light, theme=dark or theme=device after its # (after any place on the page, joined with &). Browsers never send the part after #
     to either site. The choice is kept as if it were pressed here, and the mark is taken off the address. (Founder's choice of 24 November 2026: carry it in links, no cookie.) */
  var carried = window.location.hash;
  var at = carried.lastIndexOf('theme=');
  var mark = at === 1 || (at > 1 && carried.charAt(at - 1) === '&') ? carried.slice(at + 6) : null;
  var c = mark === 'light' ? 'light' : mark === 'dark' ? 'dark' : mark === 'device' ? '' : null;
  if (c !== null) { save(c); apply(c); window.history.replaceState(null, '', window.location.pathname + window.location.search + carried.slice(0, at > 1 ? at - 1 : 0)); }

  function ready(fn) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn); else fn(); }
  function each(list, fn) { Array.prototype.forEach.call(list, fn); }
  function el(tag, attrs, text) {
    var n = document.createElement(tag), k;
    for (k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.appendChild(document.createTextNode(text));
    return n;
  }
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  ready(function () {
    /* Disclosures: each page writes them open, so that paper and a reader without this script have every word; with it they start closed. */
    each(document.querySelectorAll('details[data-fold]'), function (d) { d.removeAttribute('open'); });

    /* A link to a place inside a closed section opens that section. */
    function reveal(t, go) {
      var d = t, hit = false;
      while (d) { if (d.tagName === 'DETAILS' && !d.open) { d.setAttribute('open', ''); hit = true; } d = d.parentElement; }
      if (hit && go) t.scrollIntoView();
    }
    function target() { reveal(document.querySelector('main :target'), true); }
    target();
    window.addEventListener('load', target);
    window.addEventListener('hashchange', target);
    document.addEventListener('click', function (ev) {
      var a = ev.target && ev.target.closest ? ev.target.closest('a') : null;
      if (a && a.hash.length > 1 && a.href.split('#').shift() === document.URL.split('#').shift()) reveal(document.getElementById(a.hash.slice(1)), false);
    });

    /* One button opens or closes every section, on a page with four or more. */
    var folds = document.querySelectorAll('main .fold');
    if (folds.length > 3) {
      var all = el('div', { 'class': 'fold-all' }), b = el('button', { type: 'button' }, 'Open every section');
      b.addEventListener('click', function () {
        var open = b.textContent === 'Open every section';
        each(folds, function (d) { if (open) d.setAttribute('open', ''); else d.removeAttribute('open'); });
        b.textContent = open ? 'Close every section' : 'Open every section';
      });
      all.appendChild(b);
      folds.item(0).parentNode.insertBefore(all, folds.item(0));
    }

    /* The color theme switch: in the header and in the phone menu. */
    var groups = [];
    function paint() {
      var cur = saved();
      each(groups, function (g) {
        each(g.querySelectorAll('button'), function (b) { b.setAttribute('aria-pressed', String((b.getAttribute('data-theme') || '') === cur)); });
      });
    }
    function makeSwitch() {
      var g = el('div', { 'class': 'theme', role: 'group', 'aria-label': 'Color theme' });
      [['light', 'Light'], ['dark', 'Dark'], ['', 'Device']].forEach(function (o) {
        var b = el('button', { type: 'button', 'data-theme': o[0], 'aria-pressed': 'false' }, o[1]);
        b.addEventListener('click', function () { save(o[0]); apply(o[0]); paint(); });
        g.appendChild(b);
      });
      groups.push(g);
      return g;
    }
    each(document.querySelectorAll('.util, .mnav'), function (h) { h.appendChild(makeSwitch()); });
    paint();

    /* Home's sentence: each colored word becomes a button that opens its choices, and the page shows the one briefing that fits. Every link is in the page already; the script only hides the others. */
    var words = document.querySelectorAll('[data-pick]');
    if (words.length) {
      var hero = words.item(0).closest('section'), line = words.item(0).parentNode, rows = [];
      var now = function (k) { return hero.querySelector('[data-pick=' + k + ']').getAttribute('data-now'); };
      var show = function () {
        each(hero.querySelectorAll('.brief-set'), function (s) {
          s.hidden = s.getAttribute('data-who') !== now('who');
          each(s.querySelectorAll('li'), function (li) { li.hidden = li.getAttribute('data-place') !== now('place') || li.getAttribute('data-kind') !== now('kind'); });
        });
      };
      var choices = function (k) {
        var list = [], seen = [];
        each(hero.querySelectorAll(k === 'who' ? '.brief-set' : '.brief-set:first-of-type li'), function (n) {
          var v = n.getAttribute('data-' + k);
          if (seen.indexOf(v) < 0) { seen.push(v); list.push({ value: v, text: n.getAttribute('data-' + k + '-word') }); }
        });
        return list;
      };
      each(words, function (w) {
        var k = w.getAttribute('data-pick');
        var b = el('button', { type: 'button', 'aria-expanded': 'false', 'aria-controls': 'choose-' + k }, w.textContent);
        var row = el('div', { 'class': 'choose', id: 'choose-' + k, role: 'group', 'aria-label': 'Change: ' + w.textContent });
        row.hidden = true;
        w.textContent = '';
        w.appendChild(b);
        choices(k).forEach(function (c) {
          var pick = el('button', { type: 'button', 'aria-pressed': String(c.value === now(k)) }, c.text);
          pick.addEventListener('click', function () {
            w.setAttribute('data-now', c.value);
            b.textContent = c.text;
            each(row.querySelectorAll('button'), function (x) { x.setAttribute('aria-pressed', String(x === pick)); });
            row.hidden = true;
            b.setAttribute('aria-expanded', 'false');
            show();
            b.focus();
          });
          row.appendChild(pick);
        });
        b.addEventListener('click', function () {
          var open = row.hidden;
          rows.forEach(function (x) { x.row.hidden = true; x.word.setAttribute('aria-expanded', 'false'); });
          row.hidden = !open;
          b.setAttribute('aria-expanded', String(open));
        });
        rows.push({ row: row, word: b });
      });
      rows.slice().reverse().forEach(function (x) { line.parentNode.insertBefore(x.row, line.nextSibling); });
      line.parentNode.insertBefore(el('div', { 'class': 'tap' }, 'Tap a colored word to change it.'), hero.querySelector('.briefs'));
      hero.classList.add('picked');
      show();
    }

    /* Carrying the choice to the Screen: when a link to it is followed, the choice is written after the link's #, and the Screen keeps it. A link that already has its own # is left as it is. */
    function carry(ev) {
      var a = ev.target && ev.target.closest ? ev.target.closest('a') : null;
      if (!a || a.hostname !== 'screen.inkindstandard.org') return;
      var h = a.hash, at = h.lastIndexOf('theme=');
      if (at === 1 || (at > 1 && h.charAt(at - 1) === '&')) h = h.slice(0, at > 1 ? at - 1 : 0);
      a.hash = (h ? h.slice(1) + '&' : '') + 'theme=' + (saved() || 'device');
    }
    document.addEventListener('click', carry, true);
    document.addEventListener('auxclick', carry, true);

    /* Print: every disclosure is open on paper, and closed again after. */
    var shut = [];
    window.addEventListener('beforeprint', function () {
      each(document.querySelectorAll('details:not([open])'), function (d) { d.setAttribute('open', ''); shut.push(d); });
    });
    window.addEventListener('afterprint', function () { shut.forEach(function (d) { d.removeAttribute('open'); }); shut = []; });

    /* Motion: off when the device asks for reduced motion. */
    if (still || !('IntersectionObserver' in window)) return;
    var vh = function () { return window.innerHeight || document.documentElement.clientHeight; };
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var t = e.target;
        io.unobserve(t);
        if (t.classList.contains('fx-wait')) { t.classList.remove('fx-wait'); t.classList.add('fx-in'); }
        if (t.classList.contains('dg-wait')) { t.classList.remove('dg-wait'); t.classList.add('dg-draw'); }
      });
    }, { threshold: 0.15 });

    /* A reveal waits for the reader's first scroll, so a page never scrolled shows everything; what is already in view stays as it is. */
    var armed = false;
    function arm() {
      if (armed) return;
      armed = true;
      each(document.querySelectorAll('[data-reveal], .dg'), function (t) {
        if (t.getBoundingClientRect().top <= vh()) return;
        if (t.hasAttribute('data-reveal')) t.classList.add('fx-wait');
        if (t.classList.contains('dg')) t.classList.add('dg-wait');
        io.observe(t);
      });
    }

    var tick = false;
    function progress() {
      each(document.querySelectorAll('.stepper'), function (s) {
        var r = s.getBoundingClientRect();
        s.style.setProperty('--p', Math.max(0, Math.min(1, (vh() * 0.55 - r.top) / Math.max(1, r.height))).toFixed(3));
      });
    }
    document.addEventListener('scroll', function () {
      arm();
      if (tick) return;
      tick = true;
      window.requestAnimationFrame(function () { tick = false; progress(); });
    }, { capture: true, passive: true });
    progress();
  });
}());
