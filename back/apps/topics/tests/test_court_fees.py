"""The court-fee tariff held as data (justice/court_fees.yaml) and the official witnesses' cases (court_fee_examples.yaml):
every rule whole, every article it cites present in the tariff's text as the repository holds it, a page for every rule
or a sentence saying why not, every figure of a fixed rule printed in the article it cites, and the scale counting the
witnesses' cases as they say. No database: the tariff's articles are read from its version file."""
import re
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FEES = yaml.safe_load((ROOT / 'topics' / 'justice' / 'court_fees.yaml').read_text(encoding='utf-8'))
EXAMPLES = yaml.safe_load((ROOT / 'topics' / 'justice' / 'court_fee_examples.yaml').read_text(encoding='utf-8'))
TARIFF = yaml.safe_load((ROOT / 'corpus' / 'data' / 'versions' / 'court_fees_annex_1.yaml').read_text(encoding='utf-8'))
ARTICLES = {f'/ma/code/court-fees/art_{a["number"]}': a['body'] for a in TARIFF['articles']}
COURTS = {'first_instance', 'appeal', 'cassation', 'president', 'registry', 'any'}
COUNTS = {'fixed', 'scale', 'rate', 'share', 'per', 'exempt', 'deferred', 'surcharge', 'deposit', 'rule'}
ADDRESS = re.compile(r'^/ma/[a-z-]+/[\w-]+/art_[\w-]+$')
RULES = {r['key']: r for r in FEES['rules']}


def printed(n: float) -> str:
    """A figure as the Bulletin prints it: «1.500», «2.000», «750»."""
    return f'{int(n):,}'.replace(',', '.')


def test_every_rule_is_whole():
    assert len(RULES) == len(FEES['rules'])
    for r in FEES['rules']:
        assert r['act']['ar'] and r['act']['fr'], r['key']
        assert r['court'] in COURTS and r['count'] in COUNTS, r['key']
        assert r['cites'] and all(ADDRESS.match(c) for c in r['cites']), r['key']
        assert date.fromisoformat(r['since']), r['key']
        if r['count'] in ('fixed', 'per', 'deposit') and 'rate' not in r:
            assert r['amount'] > 0, r['key']
        if r['count'] == 'rate':
            assert r.get('rate') or r.get('per_mille'), r['key']
        if r['count'] == 'scale':
            assert r.get('bands') or r.get('scale_of') in RULES, r['key']


def test_every_rule_has_its_page_or_says_why_not():
    for r in FEES['rules']:
        page = r['page']
        if r['read']:
            assert page['issue'] and isinstance(page['page'], int), r['key']
        elif not (page['issue'] and page['page']):
            assert r.get('doubt'), f'{r["key"]}: no page and no word on why'


def test_the_costs_of_a_lawsuit_were_all_read_on_their_page():
    """Every rule citing articles 21 to 53 of the tariff (Part I, chapter II, section 1) was read on its page."""
    section = {f'/ma/code/court-fees/art_{n}' for n in range(21, 54)}
    rows = [r for r in FEES['rules'] if set(r['cites']) & section]
    assert len(rows) >= 50 and all(r['read'] for r in rows)


def test_the_tariffs_articles_cited_exist_and_stand():
    for r in FEES['rules']:
        for c in r['cites']:
            if c.startswith('/ma/code/court-fees/'):
                assert c in ARTICLES and ARTICLES[c] != '(نسخ).', (r['key'], c)


def test_a_fixed_rules_figure_is_printed_in_its_article():
    for r in FEES['rules']:
        if r['count'] not in ('fixed', 'per') or 'amount' not in r:
            continue
        body = ' '.join(ARTICLES.get(c, '') for c in r['cites'] if c.startswith('/ma/code/court-fees/'))
        if body:
            words = 'عشرة دراهم' if r['amount'] == 10 else ''
            assert re.search(rf'(?<![\d.]){re.escape(printed(r["amount"]))}(?![\d.])', body) or (words and words in body), r['key']


def test_the_scale_is_the_pages():
    bands = RULES['claim_fixed_amount']['bands']
    assert bands == [{'from': 1000, 'to': 5000, 'rate': 4, 'least': 50}, {'over': 5000, 'to': 20000, 'rate': 2.5, 'least': 200},
                     {'over': 20000, 'rate': 1, 'plus': 300}]
    art24 = ARTICLES['/ma/code/court-fees/art_24']
    for words in ('من 1.000 إلى 5.000 درهم: 4 %', 'وأدنى ما يستوفى 50 درهما', '2،5 %', 'وأدنى ما يستوفى 200 درهم',
                  'إذا تجاوز 20.000 درهم: 1 %', 'مع زيادة 300 درهم'):
        assert words in art24, words
    assert '0،5 ‰' in ARTICLES['/ma/code/court-fees/art_63'] and '0،50 ‰' in ARTICLES['/ma/code/court-fees/art_64']
    assert 'ك) الطلبات المتعلقة بالنفقة؛' in ARTICLES['/ma/code/court-fees/art_2']
    assert 'م) جميع الدعاوي المرتبطة بقضايا الأحوال الشخصية' in ARTICLES['/ma/code/court-fees/art_2']
    assert '750 درهما' in ARTICLES['/ma/code/court-fees/art_33']


def scale(amount: float) -> float:
    """Art. 24's scale as the rows hold it, the reading defaults: a claim under 1,000 DH pays the least amount (R1),
    centimes kept (R2)."""
    for b in RULES['claim_fixed_amount']['bands']:
        if amount <= b.get('to', float('inf')):
            return round(max(amount * b['rate'] / 100 + b.get('plus', 0), b.get('least', 0)), 2)
    raise AssertionError


def test_the_scale_counts_the_witnesses_cases():
    assert scale(500) == 50 and scale(1250) == 50 and scale(5000) == 200 and scale(8000) == 200
    assert scale(20000) == 500 and scale(20001) == 500.01
    cases = {c['key']: c for c in EXAMPLES['cases']}
    assert scale(30000) == cases['several_plaintiffs_one_subject']['fee'] < 3 * scale(10000)
    assert scale(cases['cross_appeal_difference']['base']) == cases['cross_appeal_difference']['fee']
    assert scale(cases['cross_appeal_no_deduction']['base']) == cases['cross_appeal_no_deduction']['fee']
    assert round(scale(60000) * (1 + RULES['appeal_final']['increase'] / 100), 2) == cases['original_appeal_final_judgment']['fee']
    assert RULES['cassation']['amount'] == cases['cassation_today']['fee']
    assert {h['amount'] for h in RULES['cassation']['history']} == {300, cases['cassation_1997']['fee']}
    assert RULES['notification']['amount'] == cases['notification_of_final_judgment']['fee']


def test_the_witnesses_and_readings_point_at_what_exists():
    witnesses = {w['key'] for w in EXAMPLES['witnesses']}
    assert all(re.fullmatch(r'[0-9a-f]{64}', w['sha256']) for w in EXAMPLES['witnesses'])
    for c in EXAMPLES['cases']:
        assert c['witness'] in witnesses and c['act'] in RULES and c['figure'] in ('witness', 'bulletin', 'computed'), c['key']
    for r in FEES['readings']:
        assert set(r['rows']) <= set(RULES), r['key']
        assert r['default'] in {o['key'] for o in r['options']}, r['key']


def test_the_chain_runs_in_time():
    days = [date.fromisoformat(c['from']) for c in FEES['chain']]
    assert days == sorted(days) and days[0] == date(1984, 5, 1)
