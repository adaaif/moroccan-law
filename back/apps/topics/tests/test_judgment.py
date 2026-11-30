"""A judgment's account held as data (justice/judgment.yaml) and the official witnesses' cases (judgment_examples.yaml):
every row whole, an address for every rule and a page or a sentence saying why not, the legal rate's rows running day
after day from 15 October 1913 to today, the bands of a wage as the Labour Code prints them, and the cases worked by hand
from the articles. No database: the addresses' presence in the corpus is checked by `check_topic justice` for those the
tool's door cites, and was checked for all of them on the development database when the file was written."""
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ACCOUNT = yaml.safe_load((ROOT / 'topics' / 'justice' / 'judgment.yaml').read_text(encoding='utf-8'))
EXAMPLES = yaml.safe_load((ROOT / 'topics' / 'justice' / 'judgment_examples.yaml').read_text(encoding='utf-8'))
FEES = yaml.safe_load((ROOT / 'topics' / 'justice' / 'court_fees.yaml').read_text(encoding='utf-8'))
WORK_RATES = yaml.safe_load((ROOT / 'topics' / 'work' / 'rates.yaml').read_text(encoding='utf-8'))
ADDRESS = re.compile(r'^/ma/[a-z-]+/[\w./-]+/(art_[\w-]+|annex)$')
READINGS = {r['key']: r for r in ACCOUNT['readings']}


def rows():
    """Every row of the file that cites articles, wherever it stands."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if 'cites' in x:
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk({k: v for k, v in ACCOUNT.items() if k != 'readings'})
    return out


def cent(x) -> Decimal:
    return Decimal(x).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def test_every_row_has_addresses_and_a_page_or_says_why_not():
    found = rows()
    assert len(found) >= 90
    for r in found:
        assert r['cites'] and all(ADDRESS.match(c) for c in r['cites']), r['cites']
        page = r.get('page') or {}
        has_page = bool(page.get('page')) and bool(page.get('issue') or page.get('document'))
        if r.get('read'):
            assert has_page and isinstance(page['page'], int), r['cites']
        elif not has_page:
            assert r.get('doubt'), f'{r["cites"]}: no page and no word on why'


def test_the_legal_rate_runs_day_after_day_from_1913_to_today():
    rate = ACCOUNT['legal_rate']
    days = [(date.fromisoformat(r['from']), r['to'] and date.fromisoformat(r['to'])) for r in rate['rows']]
    assert days[0][0] == date(1913, 10, 15) and days[-1][1] is None
    for (_, end), (start, _) in pairwise(days):
        assert end + timedelta(days=1) == start
    today = rate['rows'][-1]
    assert today['from'] == rate['in_force'] and (today['civil'], today['commercial']) == (6, 6)
    assert [(r['civil'], r['commercial']) for r in rate['rows']] == [(6, 6), (7, 8), (6, 6), (5, 5), (4, 4), (5, 5), (6, 6)]
    assert [r['ceiling']['civil'] for r in rate['rows']] == [12, 12, 10, 9, 7, 8.5, 10]
    assert all(r['read'] for r in rate['rows'])
    assert '٦ ٠/٠' in today['says'] and '١٠ ٠/٠' in today['says']


def test_a_wages_bands_are_the_labour_codes():
    bands = ACCOUNT['wage']['bands']
    assert [b['upto'] for b in bands] == [4, 8, 12, 16, 20, None]
    assert [Fraction(*b['share']) for b in bands] == [Fraction(1, 20), Fraction(1, 10), Fraction(1, 5), Fraction(1, 4),
                                                       Fraction(1, 3), Fraction(1)]
    assert 'من الأجر السنوي' in ACCOUNT['wage']['says'] and ACCOUNT['wage']['base'] == 'yearly'
    assert len(ACCOUNT['wage']['not_counted']['items']) == 6
    civil = ACCOUNT['civil_servant_bands']
    assert [b['upto'] for b in civil] == [2000, 4000, 6000, 8000, 10000, None]
    assert [Fraction(*b['share']) for b in civil] == [Fraction(1, 10), Fraction(1, 5), Fraction(2, 5), Fraction(1, 2),
                                                       Fraction(2, 3), Fraction(1)]


def smig_hour(on: date) -> Decimal:
    smig = next(r for r in WORK_RATES if r['key'] == 'smig')
    return Decimal(str(max((r for r in smig['rows'] if date.fromisoformat(r['from']) <= on), key=lambda r: r['from'])['values']['hour']))


def seizable(yearly: Decimal, year_min: Decimal, bands) -> Decimal:
    """The seizable part of a yearly amount, slice by slice (art. 387); `upto` in multiples of `year_min`."""
    total, low = Decimal(0), Decimal(0)
    for b in bands:
        high = None if b['upto'] is None else year_min * b['upto']
        top = yearly if high is None else min(yearly, high)
        if top > low:
            total += (top - low) * b['share'][0] / b['share'][1]
        if high is None or yearly <= high:
            break
        low = high
    return total


def test_the_wage_cases_worked_by_hand():
    """3,500, 8,000 and 40,000 DH a month in 2026, the minimum wage × 2,288 hours (readings R7 to R10 by default)."""
    hours = ACCOUNT['wage']['minimum_wage']['hours_a_year']['amount']
    year_min = smig_hour(date(2026, 11, 30)) * hours
    assert year_min == Decimal('41000.96')
    bands = ACCOUNT['wage']['bands']
    assert cent(seizable(Decimal(3500 * 12), year_min, bands) / 12) == Decimal('175.00')
    assert cent(seizable(Decimal(8000 * 12), year_min, bands) / 12) == Decimal('400.00')
    assert cent(seizable(Decimal(40000 * 12), year_min, bands)) == Decimal('54999.04')
    assert cent(seizable(Decimal(40000 * 12), year_min, bands) / 12) == Decimal('4583.25')
    # The other reading of the year's minimum (191 hours × 12, R10) moves only the 40,000 case.
    other = smig_hour(date(2026, 11, 30)) * 191 * 12
    assert cent(seizable(Decimal(40000 * 12), other, bands) / 12) == Decimal('4577.28')
    # A civil servant at 9,000 a month under the 1962 dahir (R11 by default).
    assert cent(seizable(Decimal(9000 * 12), Decimal(1), [{'upto': b['upto'], 'share': b['share']} for b in
                                                          ACCOUNT['civil_servant_bands']]) / 12) == Decimal('8477.78')


def interest(capital: Decimal, rate: int, start: date, end: date) -> Decimal:
    """Legal interest by readings R1 (days ÷ 365) and R2 (the starting day not counted)."""
    return cent(capital * rate / 100 * (end - start).days / 365)


def test_the_interest_cases_worked_by_hand():
    assert interest(Decimal(100000), 6, date(2022, 3, 15), date(2026, 11, 30)) == Decimal('28290.41')
    # A deposit on 20 May 2025 stops the interest of 80,000 DH running since 10 January 2024 (DOC art. 283).
    assert interest(Decimal(80000), 6, date(2024, 1, 10), date(2025, 5, 20)) == Decimal('6522.74')


def collection_fee(amount: int, least_on_whole_fee: bool = True) -> Decimal:
    tariff = ACCOUNT['bailiff']['collection']
    fee = Decimal(tariff['fixed']['amount'])
    slices = []
    for b in tariff['bands']:
        low = b.get('from', (b.get('over') or 0) + 1) - 1
        high = b.get('to', amount)
        slices.append(Decimal(max(0, min(amount, high) - low)) * Decimal(str(b['rate'])) / 100)
    top = tariff['bands'][-1]
    if amount > top['over']:
        if least_on_whole_fee:
            return min(max(fee + sum(slices), Decimal(top['least'])), Decimal(tariff['most']))
        slices[-1] = max(slices[-1], Decimal(top['least']))
    return min(fee + sum(slices), Decimal(tariff['most']))


def test_the_bailiffs_collection_fee():
    assert collection_fee(50000) == Decimal('1290') and collection_fee(50000, least_on_whole_fee=False) == Decimal('1490')
    assert collection_fee(20000) == Decimal('690') and collection_fee(20001) == Decimal('800')
    assert collection_fee(600000) == Decimal('10000')
    assert ACCOUNT['bailiff']['collection']['borne_by'] == 'creditor'


def test_the_readings_and_the_registrys_rows_point_at_what_exists():
    for r in ACCOUNT['readings']:
        assert r['default'] in {o['key'] for o in r['options']} and len(r['options']) >= 2, r['key']
        assert all(ADDRESS.match(c) for c in r['cites']), r['key']
    assert len(READINGS) == len(ACCOUNT['readings'])
    fee_rules = {r['key'] for r in FEES['rules']}
    assert set(ACCOUNT['bailiff']['registry_fees']) <= fee_rules


def test_the_witnesses_cases():
    witnesses = {w['key']: w for w in EXAMPLES['witnesses']}
    for w in witnesses.values():
        assert (w['file'] and re.fullmatch(r'[0-9a-f]{64}', w['sha256'])) or (w['page']['issue'] and w['page']['page'])
    cases = {c['key']: c for c in EXAMPLES['cases']}
    assert all(c['witness'] in witnesses for c in cases.values())
    assert cases['legal_rate_today']['rate'] == ACCOUNT['legal_rate']['rows'][-1]['civil']
    travel = next(r for r in ACCOUNT['bailiff']['rows'] if r['key'] == 'travel')
    assert travel['per_km'] * cases['travel_one_kilometre']['km'] == cases['travel_one_kilometre']['fee']
