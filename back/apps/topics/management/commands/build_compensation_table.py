"""The table of law 70.24 (R3 and R13 of the road plan): the capital («رأس المال المعتمد») by yearly earnings and age
that the 1984 dahir on accident victims applies since 29 January 2026, assembled from BO 7478's pages 851–858 as the site
read them, and checked by its own arithmetic: a capital falls with age along a row and rises with earnings down a
column. A cell the table's own steps put elsewhere is a misprint of the BO's: it is kept as printed (the BO prevails)
and named, with what the steps give (`off_steps` says how it is found). Six, each read against the page image: 66,000
at 41 (p. 853), 330,000 at 33, 480,000 at 30 and 240,000 at 35 (p. 854), 114,000 at 44 (p. 855), 640,000 at 55 (p. 858).
The four transitional minimum rows of law 70.24 art. 5 (2026–2029) are read from that article as the site holds it.
Writes apps/topics/road/compensation.json, which the compensation tool reads.

    build_compensation_table

`--before-2026` writes apps/topics/road/compensation_1984.json: the table in force for accidents before 29 January 2026
(law 70.24 art. 7), from the texts the site holds as the Bulletin printed them, each read against its page images: the
table annexed to the dahir in BO 3753 (from 1 December 1984), order 669.85 that printed it again whole with new lowest and
highest rows (BO 3794, from 1 January 1985), order 907.86 (BO 3851, from 1 September 1985) and order 2070.98 (BO 4648,
from 1 January 1999), which moved those rows again. Each period is a table of its own, checked the same way; the last one
(1999 to 28 January 2026) is also the file's top level, in the shape of compensation.json.

    build_compensation_table --before-2026
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.corpus.models import Article
from apps.sources.models import Issue

OUT = Path(__file__).resolve().parents[2] / 'road' / 'compensation.json'
OUT_BEFORE = Path(__file__).resolve().parents[2] / 'road' / 'compensation_1984.json'
PAGES = range(851, 859)         # four age bands, each on two pages: earnings to 117,000, then from 120,000
STEP = 1000                     # dirhams: a cell off its steps by less is the table's rounding, not a misprint


def _rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        if not line.startswith('|') or set(line) <= set('|-: '):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        rows.append([c.strip('*').strip() for c in cells])
    return rows


def _ages(header: list[str]) -> list[int | None]:
    """A header's cells as ages: «إلى غاية 18 سنة» is 18 (and under), «63 أو أكثر» is 63 (and over)."""
    out = []
    for cell in header:
        m = re.search(r'\d+', cell)
        out.append(int(m.group(0)) if m and 'جر' not in cell else None)
    return out


# Law 70.24 art. 5: for the four years from its entry into force, the minimum earnings and their capitals step up each
# 1 January (10,270 from 29 January 2026, then 11,270, 12,270, 13,270); the annex's own minimum (14,270) comes after.
STEPS = ('2026-01-29', '2027-01-01', '2028-01-01', '2029-01-01')


def minimum_rows(body: str) -> list[dict]:
    """Art. 5's transitional rows, read from its tables (ages in each table's head, earnings in the column so named)."""
    rows: dict[int, dict[int, int]] = {}
    ages: list[int | None] = []
    earn_at = 0
    for cells in _rows(body):
        if any('الأجر' in c for c in cells):
            ages, earn_at = _ages(cells), next(k for k, c in enumerate(cells) if 'الأجر' in c)
            continue
        if not ages or earn_at >= len(cells) or not re.fullmatch(r'\d+', cells[earn_at]):
            continue
        earnings = int(cells[earn_at])
        for k, age in enumerate(ages):
            if age is not None and k < len(cells) and re.fullmatch(r'\d+', cells[k]):
                rows.setdefault(earnings, {})[age] = int(cells[k])
    return [{'from': on, 'earnings': e, 'capital': rows[e]} for on, e in zip(STEPS, sorted(rows))]


def off_steps(grid: dict[int, dict[int, int]], least: float = STEP) -> list[dict]:
    """The cells the table's own steps put elsewhere, the largest first, each put where its steps say before the next is
    looked for (so its neighbours are not taken for misprints):
    - off by δ along its row (from the middle of its neighbours) and by the same δ down its column (earnings step
      unevenly, so the column is interpolated);
    - a round δ standing alone in its row, its two neighbours each δ/2 the other way and the rows above and below
      smooth at that age (12,000 at 37 in 1984: 158,920 for 148,920; the low rows of that table do not follow its
      column steps);
    - off down its column alone, where every row changes its step at that age, so a row tells nothing: its neighbours
      along the row sit on their columns' steps, and the cells above and below settle once it is put where its column
      says (240,000 at 35 in law 70.24's table: 546,625 between 523,125 and 568,125).
    A kink the whole table shares (age 37 from 670,000 up in law 70.24's) moves a run of cells, never one: none of the
    three takes it."""
    g = {e: dict(row) for e, row in grid.items()}
    earnings = sorted(g)
    ages = sorted({a for row in g.values() for a in row})

    def column(i: int, j: int) -> float | None:
        if not 1 <= i < len(earnings) - 1:
            return None
        e0, e, e2 = earnings[i - 1:i + 2]
        t = (e - e0) / (e2 - e0)
        v, up, down = g[e].get(ages[j]), g[e0].get(ages[j]), g[e2].get(ages[j])
        return None if None in (v, up, down) else v - (up * (1 - t) + down * t)

    def row(i: int, j: int) -> float | None:
        if not 1 <= j < len(ages) - 1:
            return None
        e = earnings[i]
        v, left, right = g[e].get(ages[j]), g[e].get(ages[j - 1]), g[e].get(ages[j + 1])
        return None if None in (v, left, right) else v - (left + right) / 2

    def settles(i: int, j: int, dev: float) -> bool:
        e, a = earnings[i], ages[j]
        v = g[e][a]
        g[e][a] = v - dev
        near = [x for k in (i - 1, i + 1) if (x := column(k, j)) is not None]
        g[e][a] = v
        return all(abs(x) <= least / 10 for x in near)

    def candidates() -> list[tuple]:
        out = []
        for i in range(len(earnings)):
            for j in range(len(ages)):
                r, c = row(i, j), column(i, j)
                if r is not None and c is not None and min(abs(r), abs(c)) >= least and abs(r - c) <= abs(r) / 10:
                    out.append((abs(r), i, j, r))
                    continue
                side = [row(i, j - 1), row(i, j + 1)] if r is not None else [None]
                above_below = [x for k in (i - 1, i + 1) if 0 <= k < len(earnings) and (x := row(k, j)) is not None]
                if r is not None and abs(r) >= least and round(r) % 100 == 0 and None not in side \
                        and all(abs(s + r / 2) <= abs(r) / 50 for s in side) \
                        and all(abs(x) <= abs(r) / 10 for x in above_below):
                    out.append((abs(r), i, j, r))
                    continue
                if c is None or abs(c) < least:
                    continue
                along = [column(i, k) for k in (j - 1, j + 1) if 0 <= k < len(ages)]
                if None not in along and max(abs(x) for x in along) <= abs(c) / 10 and settles(i, j, c):
                    out.append((abs(c), i, j, c))
        return out

    found = []
    while (c := candidates()):
        _, i, j, dev = max(c)
        e, a = earnings[i], ages[j]
        found.append({'earnings': e, 'age': a, 'printed': grid[e][a], 'steps': round(g[e][a] - dev)})
        g[e][a] -= dev
    return sorted(found, key=lambda m: (m['earnings'], m['age']))


# The table in force before law 70.24 (art. 7: it applies to accidents from its publication, 29 January 2026): the
# dahir's annex as BO 3753 printed it, and the orders under its art. 14 that moved its lowest and highest rows, each with
# the day its article 1 says it applies from, the article that holds its table, and the printed page of each band of ages.
BEFORE = (
    {'from': '1984-12-01', 'text': '/akn/ma/act/dahir/1-84-177', 'eid': 'annex', 'issue': 3753, 'whole': True,
     'pages': {21: 934, 33: 935, 45: 936}},
    {'from': '1985-01-01', 'text': '/akn/ma/act/arrete/669-85', 'eid': 'art_1', 'issue': 3794, 'whole': True,
     'pages': {21: 907, 33: 908, 45: 909}},
    {'from': '1985-09-01', 'text': '/akn/ma/act/decision/1986/907-86', 'eid': 'art_1', 'issue': 3851, 'whole': False,
     'pages': {21: 922}},
    {'from': '1999-01-01', 'text': '/akn/ma/act/arrete/2070-98', 'eid': 'art_1', 'issue': 4648, 'whole': False,
     'pages': {21: 3379}},
)
UNTIL = '2026-01-28'


def printed_table(body: str) -> dict[int, dict[int, int]]:
    """A table as an article holds it, earnings first, then the ages rising («الى غاية 21 سنة» is 21, «55 أو أكثر» 55):
    every row, «123.456» read as 123456. The rows «(الباقي لا تغيير فيه)» say nothing and are skipped."""
    out: dict[int, dict[int, int]] = {}
    ages: list[int | None] = []
    for cells in _rows(body):
        if 'جر' in cells[0]:
            ages = _ages(cells)
            continue
        figure = cells[0].replace('.', '')
        if not ages or not figure.isdigit():
            continue
        for k, age in enumerate(ages):
            if age is not None and k < len(cells) and cells[k].replace('.', '').isdigit():
                out.setdefault(int(figure), {})[age] = int(cells[k].replace('.', ''))
    return out


def periods_before(bodies: dict[str, str]) -> list[dict]:
    """The table on each day from 1 December 1984 to 28 January 2026: a text printed whole is the table from its day; an
    order that prints some rows puts them in place of the same rows, and the lowest it prints drops every row below it."""
    out, rows, source = [], {}, {}
    for k, step in enumerate(BEFORE):
        printed = printed_table(bodies[step['text']])
        if not printed:
            raise CommandError(f'{step["text"]}: no table read in its {step["eid"]}')
        if step['whole']:
            rows, source = {}, {}
        low = min(printed)
        rows = {e: r for e, r in rows.items() if e > low}
        source = {e: s for e, s in source.items() if e > low}
        bands = sorted(step['pages'])
        for e, r in printed.items():
            rows[e] = dict(r)
            source[e] = {a: (step['issue'], step['pages'][max(b for b in bands if b <= a)]) for a in r}
        end = (date.fromisoformat(BEFORE[k + 1]['from']) - timedelta(days=1)).isoformat() if k + 1 < len(BEFORE) else UNTIL
        earnings = sorted(rows)
        ages = sorted({a for r in rows.values() for a in r})
        holes = [[e, a] for e in earnings for a in ages if a not in rows[e]]
        if holes:
            raise CommandError(f'from {step["from"]}: {len(holes)} cells missing, first {holes[0]}')
        page = {str(e): [source[e][a][1] for a in ages] for e in earnings}
        whole = max(i for i in range(k + 1) if BEFORE[i]['whole'])
        out.append({
            'from': step['from'], 'to': end,
            'texts': [{'text': s['text'].replace('/akn/ma/act', '/ma'), 'from': s['from'], 'issue': s['issue']}
                      for s in BEFORE[whole:k + 1]],
            'earnings': earnings, 'ages': ages,
            'capital': {str(e): [rows[e][a] for a in ages] for e in earnings},
            'page': page,
            'issue': {str(e): sorted({source[e][a][0] for a in ages}) for e in earnings},
            'misprints': [{**m, 'page': source[m['earnings']][m['age']][1], 'issue': source[m['earnings']][m['age']][0]}
                          for m in off_steps(rows)],
        })
    return out


class Command(BaseCommand):
    help = "Assemble and check law 70.24's table of capitals from BO 7478, into apps/topics/road/compensation.json."

    def add_arguments(self, parser):
        parser.add_argument('--before-2026', action='store_true',
                            help='the table in force before 29 January 2026, into apps/topics/road/compensation_1984.json')

    def handle(self, *args, before_2026=False, **opts):
        if before_2026:
            return self.before()
        issue = Issue.objects.get(edition='general_ar', number=7478, suffix='')
        pages = {p.printed_number: _rows(p.text) for p in issue.document.pages.filter(printed_number__in=PAGES)}
        if set(pages) != set(PAGES):
            raise CommandError(f'pages missing: {sorted(set(PAGES) - set(pages))}')
        grid: dict[int, dict[int, int]] = {}         # earnings → age → capital
        where: dict[tuple[int, int], int] = {}        # (earnings, age) → printed page
        for first in (851, 853, 855, 857):
            header = next(r for r in pages[first] if any('الأجر' in c for c in r))
            ages = _ages(header)
            earn_at = next(k for k, c in enumerate(header) if 'الأجر' in c)
            for page in (first, first + 1):
                for row in pages[page]:
                    if row is header or not re.fullmatch(r'\d+', row[earn_at] if earn_at < len(row) else ''):
                        continue
                    earnings = int(row[earn_at])
                    for k, age in enumerate(ages):
                        if age is None or k >= len(row) or not re.fullmatch(r'\d+', row[k]):
                            continue
                        grid.setdefault(earnings, {})[age] = int(row[k])
                        where[(earnings, age)] = page
        earnings = sorted(grid)
        ages = sorted({a for row in grid.values() for a in row})
        holes = [(e, a) for e in earnings for a in ages if a not in grid[e]]
        misprints = [{**m, 'page': where[(m['earnings'], m['age'])]} for m in off_steps(grid)]
        art5 = Article.objects.filter(version__text__akn_uri='/akn/ma/act/loi/70-24', eid='art_5').first()
        steps = minimum_rows(art5.body) if art5 else []
        if len(steps) != 4 or any(sorted(m['capital']) != ages for m in steps):
            raise CommandError(f'law 70.24 art. 5: {len(steps)} transitional rows read, each needs ages {ages[0]}–{ages[-1]}')
        data = {
            'source': {'law': '/ma/loi/70-24', 'issue': 7478, 'pages': '851-858', 'in_force': '2026-01-29',
                       'dahir': '/ma/dahir/1-84-177/art_5'},
            'earnings': earnings, 'ages': ages,
            'capital': {str(e): [grid[e].get(a) for a in ages] for e in earnings},
            'page': {str(e): [where.get((e, a)) for a in ages] for e in earnings},
            'holes': holes, 'misprints': misprints,
            'minimum': [{**m, 'capital': [m['capital'][a] for a in ages]} for m in steps],
        }
        OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
        self.stdout.write(f'{len(earnings)} earnings × {len(ages)} ages = {sum(len(r) for r in grid.values())} cells; '
                          f'{len(holes)} holes; {len(misprints)} cells breaking the steps')
        for m in misprints:
            self.stdout.write(f'  {m}')

    def before(self):
        wanted = {(s['text'], s['eid']) for s in BEFORE}
        found = {}
        for a in Article.objects.filter(version__text__akn_uri__in=[s['text'] for s in BEFORE], version__language='ar',
                                        version__consolidation='as_published').select_related('version__text'):
            if (a.version.text.akn_uri, a.eid) in wanted:
                found[a.version.text.akn_uri] = a.body
        missing = [s['text'] for s in BEFORE if s['text'] not in found]
        if missing:
            raise CommandError(f'not held as printed: {missing}')
        periods = periods_before(found)
        last = periods[-1]
        data = {
            'source': {'dahir': '/ma/dahir/1-84-177/art_5', 'in_force': '1984-12-01', 'until': UNTIL,
                       'law': '/ma/loi/70-24/art_7'},
            **{k: last[k] for k in ('earnings', 'ages', 'capital', 'page', 'issue', 'misprints')},
            'holes': [],
            # The lowest row of each period, the way compensation.json holds law 70.24's transitional rows.
            'minimum': [{'from': p['from'], 'earnings': p['earnings'][0], 'capital': p['capital'][str(p['earnings'][0])]}
                        for p in periods],
            'periods': periods,
        }
        OUT_BEFORE.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
        for p in periods:
            self.stdout.write(f'{p["from"]} to {p["to"]}: {len(p["earnings"])} earnings ({p["earnings"][0]} to '
                              f'{p["earnings"][-1]}) × {len(p["ages"])} ages; {len(p["misprints"])} cells breaking the steps')
            for m in p['misprints']:
                self.stdout.write(f'  {m}')
