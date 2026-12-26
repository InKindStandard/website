"""The briefings: one page for each reader, state and kind of project, and the home page's list of them.
The words are in src/briefs/ (one file for each reader); this file only sets them out. Every section ends with its sources,
each a link to the document, the page or the public body's page that the section rests on."""
import html, json, pathlib

SRC = pathlib.Path(__file__).resolve().parent / 'src'
DATA = {k: json.loads((SRC / 'briefs' / f'{k}.json').read_text(encoding='utf-8')) for k in ('residents', 'officials', 'staff', 'community-groups')}
WHO = {'residents': ('a resident', 'What it could bring, what it could cost, and what your county can do. Free, in five minutes.'),
       'officials': ('on the council or commission', "Your options, what each one risks, and what the law won't let you do. One page, before the vote."),
       'staff': ('on county or city staff', 'The text for your state, notes on the law behind it, and the legal questions still open.'),
       'community-groups': ('with a community group', "What your organization could receive, what you'd be signing, and what you'd have to run.")}
KIND = {'automated-manufacturing': ('a factory', 'factories', 'logistics-manufacturing', 'manufacturing'), 'data-centers': ('a data center', 'data centers', 'data-centers', 'both'),
        'logistics': ('a warehouse', 'warehouses', 'logistics-manufacturing', 'logistics')}
START = ('residents', 'georgia', 'logistics')   # the sentence a first visit shows; it is an example, not a default for any other page
JLARC = ("Virginia's legislative auditor, 2024 study", 'https://jlarc.virginia.gov/landing-2024-data-centers-in-virginia.asp')
JLARC_FULL = ('its full report', 'https://jlarc.virginia.gov/pdfs/reports/Rpt598-2.pdf')
RATES = {'florida': [('Florida Public Service Commission', 'https://www.floridapsc.com/pscfiles/website-files/PDF/Publications/Consumer/Brochure/When_to_Call_the_PSC.pdf')],
         'georgia': [('Georgia Public Service Commission', 'https://psc.ga.gov/faqs/')],
         'south-carolina': [('South Carolina Office of Regulatory Staff', 'https://ors.sc.gov/consumers/how-rate-case-process-works/who-involved-and-what-are-their-roles'),
                            ('the same office on Santee Cooper', 'https://ors.sc.gov/regulated-utilities/electric-natural-gas/electric/sc-public-service-authority-santee-cooper')]}
UPDATED = '18 December 2026'
MORATORIUM = 'State law also bars counties and cities from proposing or adopting a moratorium (a temporary stop) on building or rebuilding: until 1 October 2027, on property that Hurricanes Debby, Helene or Milton damaged; and, for a year after a later hurricane, on any property in the counties near its track that a federal disaster declaration lists, and in their cities.'   # words approved 25 December 2026; on Florida's briefings that speak of the hold on stricter rules or of counties' pauses
UPDATED_STAFF = '25 December 2026'   # the staff briefings, and Florida's for residents and officials, which changed that day
e = lambda s: html.escape(s, quote=False)


class Set:
    """The documents of one state's set for one kind of project, found by name in the release's own list."""
    def __init__(self, release, place, kind, rel):
        self.rel, self.place, self.part = f'{rel}/{place}-{KIND[kind][2]}', place, KIND[kind][3]
        self.data = release(self.rel); self.release = release

    def find(self, start, want=None):
        rows = [(r, d) for r in ('instruments', 'guide') for d in self.data[r] if d['name'].startswith(start) and d.get('kind', 'both') in ('both', self.part)]
        if len(rows) > 1: rows = [x for x in rows if x[1].get('kind') == self.part and self.part != 'both'] or rows
        assert len(rows) == 1, f'{self.rel} {self.part}: {start!r} names {len(rows)} documents'
        record, d = rows[0]
        files = [f for f in d['files'] if '_annotated' not in f['file']]
        if want: files = [f for f in files if f['label'].startswith(want)]
        assert len(files) == 1, f'{self.rel}: {start!r}, {want!r} names {len(files)} files'
        return f'{{{{root}}}}files/{self.rel}/{d.get("record", record)}/{html.escape(files[0]["file"])}'

    def exact(self, name, want):
        d = next(d for d in self.data['instruments'] if d['name'] == name)
        f = [f for f in d['files'] if '_annotated' not in f['file'] and f['label'].startswith(want)]
        assert len(f) == 1, f'{self.rel}: {name!r}, {want!r}'
        return f'{{{{root}}}}files/{self.rel}/{d.get("record", "instruments")}/{html.escape(f[0]["file"])}'

    def texts(self, start):
        """The county's and the city's text, or the one text that serves both."""
        n = [d for d in self.data['instruments'] if d['name'].startswith(start) and d.get('kind', 'both') in ('both', self.part)]
        files = [f for f in n[0]['files'] if '_annotated' not in f['file']] if len(n) == 1 else self.find(start)
        if len(files) == 1: return [('The text', self.find(start))]
        return [('County text', self.find(start, 'County')), ('City text', self.find(start, 'City'))]

    def beside(self, kind): return Set(self.release, self.place, kind, self.rel.split('/')[0])

    def page(self): return f'{{{{root}}}}materials/{self.rel}/{{{{index}}}}'


def src(*links, more=''):
    """The line of sources under a section."""
    parts = [f'<a href="{html.escape(u)}">{e(n)}</a>' for n, u in links]
    every = ([more] if more else []) + parts
    return f'<p class="src">{"Source" if len(every) == 1 else "Sources"}: {", ".join(every)}.</p>'


def sec(cls, head, inner, level=2): return f'<section class="{("bf " + cls).strip()}">\n<h{level}>{e(head)}</h{level}>\n{inner}\n</section>'
def grid(items, cls='g'): return f'<ul class="{cls}">' + ''.join(f'<li><h3>{e(t)}</h3><p>{d}</p></li>' for t, d in items) + '</ul>'


def top(title, lead):
    return (f'<section class="bf bf-top">\n<p class="crumbs"><a href="{{{{root}}}}{{{{index}}}}">Change who, where or what</a></p>\n'
            f'<h1>{e(title)}</h1>\n<p class="lead">{e(lead)}</p>\n</section>')


def end(head, links, line):
    rows = ''.join(f'<li><a href="{html.escape(u)}">{e(n)}</a></li>' for n, u in links)
    return f'<section class="bf bf-end">\n<h2>{e(head)}</h2>\n<ul class="next">{rows}</ul>\n<p class="fine">{e(line)}</p>\n</section>'


def ideas(s, kind):
    """Where the model text of the example items is: the agreement, and the clauses written to go into it."""
    out = [('Model Community Benefits Agreement', s.find('Model Community Benefits Agreement'))]
    if kind == 'data-centers': return out + [('Clause Bank', s.find('Community Benefits Agreement Clause Bank')), ('Computing options', s.find('Module M3 Options', 'County'))]
    if kind == 'logistics': return out + [('Logistics Clause Set', s.find('Logistics Clause Set'))]
    return out + [('Manufacturing Clause Set', s.find('Manufacturing Clause Set')), ('Standing share module', s.find('Module L-1'))]


def moratorium(place):
    """What Florida's law says of a moratorium after a hurricane, with the entry that names the two laws."""
    return '' if place != 'florida' else f'\n<p class="fine">{e(MORATORIUM)}</p>\n' + src(('Updates and corrections', '{{root}}updates/{{index}}'))


def residents(s, place, kind):
    p, k = DATA['residents']['places'][place], DATA['residents']['kinds'][kind]
    guide = ('Plain Language Guide', s.find('Plain Language Guide')); asked = ('Open Legal Questions', s.find('Open Legal Questions'))
    dc = kind == 'data-centers'
    facts = [JLARC, JLARC_FULL] if dc else [('Explainer for Residents', s.find('Explainer for Residents'))]
    vote = [guide] + ([('Plain Language Guide, Logistics', s.beside('logistics').find('Plain Language Guide'))] if dc else [])   # the data center guide does not say when there is no vote
    limits = [asked] + ([('Open Legal Questions, data centers', s.beside('data-centers').find('Open Legal Questions'))] if not dc and place != 'florida' else [])   # the water permit is answered there
    could = f'{{{{root}}}}could-receive/{place}/{{{{index}}}}'
    can = [('Set the rules', k['rules'] + ('' if kind == 'automated-manufacturing' else p['hold'])), ('Charge for the harm a study measures', 'Roads, stormwater, fire protection. Only what the study supports.'),
           ('Bargain over its own land', 'If the project wants county land, the county is the landlord.')]
    asks = [(q['t'], e(p['power'] if q['d'] is None else q['d'])) for q in k['ask']]
    return (f'{k["noun"]} wants your part of {p["name"]}.', [
        top(f'{k["noun"]} wants your part of {p["name"]}.', "You're already invested. Here's your briefing."),
        sec('bf-gold', "First, ask if there's a vote at all.", f'<p class="w">If the land is already zoned for it and the project meets the county\'s rules, your {e(p["board"])} may have nothing to decide. {e(p["decides"])}</p>\n' + src(*vote)),
        sec('', "If there is, here's when you get to speak", '<ol class="steps">' + ''.join(f'<li><h3>{e(x["t"])}</h3><p>{e(x["d"])}</p></li>' for x in p['steps']) + '</ol>\n' + src(guide, more=e(p['law'].rstrip('.')))),
        '<div class="pair">\n' + sec('bf-green', 'Your county can', grid([(t, e(d)) for t, d in can], 'l') + '\n' + src(guide)) + '\n'
        + sec('bf-deep', "Where its power stops, or isn't clear", grid([(c['t'], f'<b>{e(c["a"])}</b> {e(c["d"])}') for c in p['cant']], 'l') + '\n' + src(*limits) + moratorium(place)) + '\n</div>',
        sec('', 'What it takes. What it brings.', f'<p class="huge">{e(k["big"])}</p>\n<p class="say">{e(k["bigText"])}</p>\n' + grid([(f['t'], e(f['d'])) for f in k['facts']]) + '\n' + src(*facts)),
        sec('bf-teal', 'Three answers to get first', '<p class="w">These depend on the site. If no one has the answer yet, a study can get it.</p>\n' + grid(asks, 'cards') + '\n'
            + (src(('Model standards', s.find('Model Data Center Standards Ordinance', 'County')), *RATES[place]) if dc else src(*facts))),
        sec('', 'What your community could bargain for', "<p class=\"w\">A community organization can make its own deal with the developer. Your county isn't part of it, and nothing here is promised.</p>\n"
            + grid([(g['t'], e(g['d'])) for g in k['get']], 'rowsb') + f'\n<p class="go-on"><a href="{could}">{e(k["all"])}</a></p>\n' + src(*ideas(s, kind))),
        end('Take it with you.', [(f'The full plain-language guide for {p["name"]}', guide[1]), ('Every legal question behind this page', asked[1]), ('Tell us what\'s wrong', '{{root}}contact/{{index}}')],
            'Citizen-prepared working draft · Not legal advice. No lawyer has reviewed this, and no county or city has adopted the documents behind it.')])


def officials(s, place, kind):
    p, k = DATA['officials']['places'][place], DATA['officials']['kinds'][kind]
    guide = ('Plain Language Guide', s.find('Plain Language Guide')); asked = ('Open Legal Questions', s.find('Open Legal Questions'))
    mfg, dc = kind == 'automated-manufacturing', kind == 'data-centers'
    frame = [guide] + ([('Plain Language Guide, Logistics', s.beside('logistics').find('Plain Language Guide')), ('Explainer for Residents, Logistics', s.beside('logistics').find('Explainer for Residents'))] if dc else [])
    options = [('Say no', 'The land keeps its current use, without the costs or the benefits.', 'Open only when the project needs something from you. A denial can be challenged in court.', p['no']),
               ('Leave the rules alone', 'No bill for studies, hearings or defending a new rule.', "Today's code may not reach everything the project does.", p['keep']),
               ('Set standards for everyone', 'Applicants know the rules up front. Neighbors get limits they can measure.', 'Studies, staff time and hearings. Any rule can be challenged.' + (' We have no model standards for factories.' if mfg else ''), p['rules']),
               ('Charge for measured harm', 'The project pays for the impact your own study measures.', "The study comes first. You can't make an agreement the price of approval.", p['fee']),
               ('Lease it public land', 'Fair market cash rent, and ' + ('a share of the computing' if dc else 'help in emergencies') + ' on top if you bargain for it.', 'Only if you own the right land. On airport land under federal grant terms, cash only.', p['land']),
               ('Put terms on a tax break', 'Jobs, training and yearly reports, with the break cut if they fall short.', 'The break itself gives up public money.', p['tax'])]
    cards = ''.join(f'<li><h3>{e(t)}</h3><p><b>Gets you:</b> {e(g)}</p><p><b>Risks:</b> {e(r)}</p><p class="here"><b>In {p["name"]}:</b> {e(h)}</p></li>' for t, g, r, h in options)
    return ("You've got the vote. Here's the briefing.", [
        top("You've got the vote. Here's the briefing.", f'{k["noun"]} in {p["name"]}. Six options: what each gets you, and what it risks.'),
        sec('bf-gold', 'Is this even yours to decide?', grid([('Yes, if it needs you', e(p['yours'])), ("Probably not, if it doesn't", 'Where the zoning already allows it and it meets the rules, your own code decides.')], 'g two-up') + '\n' + src(*frame)),
        sec('', "Your options. We don't have a favorite.", f'<p class="w">You can combine most of them.</p>\n<ul class="opts">{cards}</ul>\n' + src(*frame, asked) + moratorium(place)),
        sec('bf-deep', 'Three ways to hand someone a lawsuit', grid([('Trade a yes for a gift', "A condition has to answer harm the project causes, in rough proportion. A gift doesn't."), ('Charge first, study later', 'The study sets the range. You choose within it. No study, no number.'),
            ('Step into the private deal', 'A community group may make its own agreement with the developer. Stay out of the talks, and keep it out of your decision.')]) + '\n' + src(guide)),
        sec('bf-teal', 'Get these on the record', '<p class="w">If no one can answer yet, a study can.</p>\n<ul class="cards">' + ''.join(f'<li><h3>{e(q)}</h3></li>' for q in k['ask']) + '</ul>\n'
            + src(('Impact study outline', s.find('Exhibit "B-1" Outline', 'County')))),
        end("Vote how you want. Know what you're voting on.", [('Hand the full text to your attorney', s.page()), ('Every legal question behind this page', asked[1]), ("Tell us what's wrong", '{{root}}contact/{{index}}')],
            'Citizen-prepared working draft · Not legal advice. No lawyer has reviewed this, and no county or city has adopted the documents behind it. Ask your own attorney.')])


def staff(s, place, kind):
    D = DATA['staff']; p, many = D['places'][place], KIND[kind][1]; (all_, open_) = D['questions'][place][kind]
    mfg, dc = kind == 'automated-manufacturing', kind == 'data-centers'
    asked = s.find('Open Legal Questions'); notes = s.find("Drafter's Notes" if dc else "Drafter's Notes, " + ('Automated' if mfg else 'Logistics')); kit = None if mfg else s.find('County Procedure and Records Kit', 'County')
    guide = ('Plain Language Guide', s.find('Plain Language Guide'))
    jobs = [('Write rules for every project', 'We have no model standards for factories. Your own code governs them.', None) if mfg else
            ('Write rules for every project', 'A standards ordinance: distance, noise, light, ' + ('water and generators.' if dc else 'and truck routes.'), s.texts('Model Data Center Standards' if dc else 'Model Logistics Facility Standards')),
            ('Run the review', 'No staff forms for factories either, since the forms follow the standards.', None) if mfg else
            ('Run the review', 'Staff forms: what each standard required, what was shown, and the result.', s.texts('County Procedure and Records Kit')),
            ('Measure the impact', 'An outline and method for the study. Everything you charge rests on it.', s.texts('Exhibit "B-1" Outline')),
            ('Charge for measured harm', p['agree'] + (' Also an impact fee ordinance for public safety.' if dc else ''), s.texts('Model Host Community Development Agreement' + ('' if dc else ', ' + ('Manufacturing' if mfg else 'Logistics'))) if not dc else
             [('County text', s.exact('Model Host Community Development Agreement', 'County')), ('City text', s.exact('Model Host Community Development Agreement', 'City'))] + [(f'{n} of the fee ordinance', u) for n, u in (('County text', s.find('Model Data Center Public Safety', 'County')), ('City text', s.find('Model Data Center Public Safety', 'City')))]),
            ('Lease public land', 'A ground lease: cash rent at fair market value or more, with anything in kind on top.', s.texts('Model Ground Lease'))]
    if not dc: jobs.append(('Put terms on a tax break', ('An agreement your development authority signs: the' if place == 'georgia' else 'An agreement with the') + " conditions, the yearly report and what happens if they're missed.", s.texts('Model Incentive Conditions Agreement')))
    desk = ''.join(f'<li><h3>{e(t)}</h3><div><p>{e(d)}</p>' + ('<p class="none">Not written</p>' if not links else '<ul class="get">' + ''.join(f'<li><a href="{html.escape(u)}">{e(n)}<span class="vh">: {e(t)}</span></a></li>' for n, u in links) + '</ul>') + '</div></li>' for t, d, links in jobs)
    steps = ([('Order the study', 'It comes before any charge. The outline says what to ask for.'), ('Fill the blanks', 'Names, dates and your own code sections. Amounts come from the study.'),
              ('Take it to your attorney', 'With the open questions, so the review starts where the risk is.')] if mfg else
             [('Set your code beside ours', 'A gap check lists each subject. Mark your rule as missing, weaker, the same or stricter.'), tuple(p['wait']), ('Adopt what you choose', p['adopt']), ('Then, for each application', 'Fill in one review record, standard by standard.')])
    if place == 'florida' and dc:
        status = json.loads((SRC / 'places' / 'florida' / 'county_status.json').read_text(encoding='utf-8'))
        n = {}
        for _, v in status['counties']: n[v] = n.get(v, 0) + 1
        assert sum(n.values()) == 67 and status['status_as_of'] == '11 December 2026', (n, status['status_as_of'])
        did = ('<ul class="nums">' + ''.join(f'<li><b>{n[key]}</b> {w}</li>' for key, w in (('paused', 'paused them'), ('ban', 'banned them'), ('pending', 'had action pending'), ('none', 'no pause or ban found'))) + '</ul>\n'
               '<p class="w">All 67 Florida counties on data centers, unincorporated areas only except Duval, as of 11 December 2026. From county records and news reports. A count, not a ranking.</p>\n' + src(('the record for each Florida county', '{{screen:address}}florida/'), ('Public records', '{{root}}records/{{index}}')) + moratorium(place))
    else:
        did = f'<p class="say">We don\'t have this for {many} in {p["name"]} yet. Our record of what counties and cities have done covers data centers only, and outside Florida it is still being built.</p>\n' + src(('Public records', '{{root}}records/{{index}}'))
    return ("Don't start from a blank page.", [
        top("Don't start from a blank page.", f"Model text for {many} in {p['name']}. Copy it, change it, cut it. It's free, and you don't have to credit us."),
        sec('', "What's on your desk?", f'<ul class="desk">{desk}</ul>\n<p class="fine">There\'s also a model private agreement between a developer and a community organization. Your county or city isn\'t a party to it, so it isn\'t in this list. Files are plain text; there are no Word versions yet.</p>'),
        sec('bf-gold', 'The work it takes', grid([(t, e(d)) for t, d in steps]) + "\n<p class=\"say\">How many hours? We can't tell you. No county has used this yet.</p>\n" + src(*([guide] if mfg else [('Procedure and Records Kit', kit), guide])) + (moratorium(place) if kind == 'logistics' else '')),
        sec('', "What's settled, and what isn't", f'<ul class="nums"><li><b>{all_}</b> legal questions this set raises, each answered with its sources</li><li><b>{open_}</b> of them have at least one part still open</li></ul>\n'
            f'<p class="w">Each answer says how firm it is, from settled to open. Give your attorney the open ones first.{"" if dc else " This set also relies on answers in the other " + p["name"] + " sets."}</p>\n<p class="go-on"><a href="{html.escape(asked)}">See the questions for {p["name"]}</a></p>'),
        sec('bf-teal', 'What other counties did', did),
        end('Use all of it, some of it or none.', [('Download the whole set', s.page()), ('Why each section says what it says', notes), ("Tell us what's wrong", '{{root}}contact/{{index}}')],
            "Setbacks and sound limits are in brackets because they're yours to choose. Fee amounts are blank until your own study supplies them. Citizen-prepared working draft · Not legal advice. No lawyer has reviewed this, and no county or city has adopted it.")])


def groups(s, place, kind):
    p, k = DATA['community-groups']['places'][place], DATA['community-groups']['kinds'][kind]
    cba = ('Model Community Benefits Agreement', s.find('Model Community Benefits Agreement')); fit = ('Consideration Adequacy and Fit Test', s.find('Consideration Adequacy and Fit Test'))
    asked = ('Open Legal Questions', s.find('Open Legal Questions')); could = f'{{{{root}}}}could-receive/{place}/{{{{index}}}}'
    give = [('A letter supporting the project', 'One for each hearing the deal lists. Your own words, and it says you have a deal.'), ('The whole agreement, in public', 'On your website before the first hearing.'), ('Your name', 'And the time to watch that they deliver.')]
    get = [('Commitments in a contract', 'With delivery dates, and reports on what was delivered.'), ('Security behind them', 'A bond or letter of credit, held by someone independent.'),
           ('A fund to check the work', "It pays auditors and technical reviewers. It doesn't pay lawyers."), ('A way out', 'If the project changes in a big way, you can pull your support.')]
    fix = [("You can't say that", 'Any term that limits what your group, members or staff may say.'), ("You can't sue or appeal", 'A release, or a promise never to challenge anything.'),
           ('Money on the side', "A grant, a job or a sponsorship for your group or its people that isn't in the published agreement."), ('"We\'ll make every effort"', "No date, no amount, no report. That's hard to hold anyone to."),
           ('"Our parent company guarantees it"', 'That promise tends to fail when the project does.'), ('The county has a role', 'Any part for the county or city can turn a private deal into a condition of approval.')]
    run = [('Be a real nonprofit first', p['good']), ('Vote on it', 'Your board approves it by resolution, with a conflict-of-interest policy in place.'), ('Open your books', 'Publish your main funders, a statement of your membership and how your board is chosen.'),
           ('Hit the dates', 'Miss a letter and the developer can walk away before anything starts.'), ('Let an institution hold the big things', k['host']), ('Pay your own lawyer', 'Each side pays its own. Line up help before you negotiate.')]
    g = lambda rows, cls='g': grid([(t, e(d)) for t, d in rows], cls)
    return ('They want your group to sign. Read this first.', [
        top('They want your group to sign. Read this first.', f"A private deal over {k['noun']} in {p['name']}: what you could get, what you'd give, and what you'd have to run."),
        sec('bf-gold', "You don't have to sign anything.", "<p class=\"w\">Sign, say no or stay out of it. The county or city's own rules and fees apply to the project either way, so a deal that only repeats them gives you nothing new.</p>\n<p class=\"say\">Here's the trade in our model agreement. Set theirs beside it.</p>\n" + src(fit)),
        '<div class="pair">\n' + sec('bf-violet', 'You give', g(give, 'l') + '\n' + src(cba)) + '\n' + sec('bf-green', 'You get', g(get, 'l') + '\n' + src(cba)) + '\n</div>',
        sec('', 'What it could cover', f'<p class="w">Examples for {k["noun"]}. Nothing here is promised, and a developer can say no.</p>\n' + g([(x['t'], x['d']) for x in k['get']], 'rowsb') + f'\n<p class="go-on"><a href="{could}">See every idea for {k["many"]}</a></p>\n' + src(*ideas(s, kind))),
        sec('bf-teal', "Fix these, or don't sign", g(fix, 'cards') + '\n' + src(fit, cba)),
        sec('', 'Can your group run it?', g(run) + '\n' + src(cba, fit)),
        sec('bf-deep', f'In {p["name"]}', g([(x['t'], x['d']) for x in p['law']]) + '\n' + src(fit, asked)),
        end('Your name. Your call.', [('The model agreement, free to copy', cba[1]), ('The full test for a private deal', fit[1]), ('Every legal question behind this page', asked[1]), ("Tell us what's wrong", '{{root}}contact/{{index}}')],
            'Citizen-prepared working draft · Not legal advice. No lawyer has reviewed this, and no one has signed our model agreement. Ask your own attorney.')])


MAKE = {'residents': residents, 'officials': officials, 'staff': staff, 'community-groups': groups}
NAMES = {'residents': 'Residents', 'officials': 'Council and commission members', 'staff': 'County and city staff', 'community-groups': 'Community groups'}


def ready(name, place, kind):
    """Whether every reader's words are written for a place and a kind of project. The site check names a published one that has none."""
    return all(place in d['places'] and kind in d['kinds'] for d in DATA.values())


def path_of(who, place, kind): return f'briefings/{who}/{place}/{kind}/'


def pages(release, places, rel):
    """The heading block and body of every briefing: each reader, each state, each kind of project."""
    for who in MAKE:
        for name, place in places:
            for kind in KIND:
                if not ready(name, place, kind): continue
                title, parts = MAKE[who](Set(release, place, kind, rel), place, kind)
                what = KIND[kind][0]
                yield {'title': title, 'tab': f'{NAMES[who]}: {what} in {name}', 'path': path_of(who, place, kind), 'updated': UPDATED_STAFF if who == 'staff' or (who != 'community-groups' and place == 'florida') else UPDATED, 'budget': '0',
                       'description': f'A briefing for {NAMES[who].lower()} on {what} proposed in {name}. {WHO[who][1]}'}, '\n\n'.join(parts)


def picker(places):
    """Home's sentence and its links. Without the script every briefing is listed; with it, the colored words choose which one link shows."""
    who, place, kind = START; state = dict((k, n) for n, k in places)
    word = lambda key, now, text: f'<span class="pk pk-{key}" data-pick="{key}" data-now="{now}">{text}</span>'
    line = f"I'm {word('who', who, WHO[who][0])} in {word('place', place, state[place])}, and {word('kind', kind, KIND[kind][0])} is being proposed."
    sets = []
    for w in MAKE:
        rows = ''.join(f'<li data-place="{k}" data-kind="{q}" data-place-word="{n}" data-kind-word="{KIND[q][0]}"><a class="btn gold" href="{path_of(w, k, q)}{{{{index}}}}">Get my briefing<span class="which">: {KIND[q][0]} in {n}</span></a></li>' for n, k in places for q in KIND if ready(n, k, q))
        sets.append(f'<div class="brief-set" data-who="{w}" data-who-word="{WHO[w][0]}">\n<p class="promise"><b class="which">{NAMES[w]}. </b>{e(WHO[w][1])}</p>\n<ul>{rows}</ul>\n</div>')
    return f'<h1 class="pick-line">{line}</h1>\n<div class="briefs">\n' + '\n'.join(sets) + '\n</div>'
