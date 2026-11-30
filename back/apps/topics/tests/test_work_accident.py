"""The figures of a work accident's compensation (law 18.12), held in the work topic's rates, and the door of the
tool that computes it, a part shown only where the server installs it."""
from decimal import Decimal
from itertools import pairwise

import pytest

from apps.topics.services import kit

pytestmark = pytest.mark.django_db


@pytest.fixture
def drafts(settings):
    settings.SHOW_DRAFTS = True
    settings.PARTS = ()
    kit.load.cache_clear()
    yield settings
    kit.load.cache_clear()


def _rows(key):
    return kit.load('work')['rates'][key]['rows']


def _on(key, day):
    return [r for r in _rows(key) if r['from'] <= day][-1]['values']


def test_the_yearly_wage_has_its_four_rows_and_its_minimum_is_the_hourly_minimum_times_2288(drafts):
    rows = _rows('accident_wage')
    assert [r['from'] for r in rows] == ['2014-07-01', '2015-07-01', '2019-07-01', '2020-07-01']
    for r in rows:
        v = r['values']
        assert v['minimum'] < v['whole'] < v['third']
        # The orders' own arithmetic: the minimum yearly wage is the legal hourly minimum of the same day × 2,288.
        hour = Decimal(str(_on('smig', r['from'])['hour']))
        assert hour * 2288 == Decimal(str(v['minimum'])), r['from']
    assert _on('accident_wage', '2026-03-10') == {'minimum': 33885.28, 'whole': 147524.77, 'third': 590099.08}


def test_the_increase_for_another_persons_help_follows_the_yearly_minimum_from_2014(drafts):
    help_rows = _rows('accident_help')
    assert [r['from'] for r in help_rows] == ['2012-07-01', '2014-07-01', '2015-07-01', '2019-07-01', '2020-07-01']
    assert all(r['values']['share'] == 40 for r in help_rows)
    for r in help_rows[1:]:
        assert r['values']['minimum'] == _on('accident_wage', r['from'])['minimum']
    assert help_rows[0]['values']['minimum'] == 28005.12
    assert _on('accident_funeral', '2016-03-13') == {'amount': 750, 'ceiling': 1}
    assert _on('accident_funeral', '2016-03-14') == {'amount': 5000, 'ceiling': 0}


def test_the_minimum_wage_goes_back_to_july_2014(drafts):
    assert [(r['from'], r['values']['hour']) for r in _rows('smig')[:2]] == [('2014-07-01', 12.85), ('2015-07-01', 13.46)]
    assert [(r['from'], r['values']['day']) for r in _rows('smag')[:2]] == [('2014-07-01', 66.56), ('2015-07-01', 69.73)]


def test_the_tariffs_table_1_checks_itself():
    import json
    from pathlib import Path
    table = json.loads((Path(kit.folder('work')) / 'annuity_tariff.json').read_text(encoding='utf-8'))
    rows = table['rows']
    assert [r['age'] for r in rows] == list(range(15, 107)) and rows[0]['upTo'] and not any(r['upTo'] for r in rows[1:])
    prices = [Decimal(r['price']) for r in rows]
    assert all(len(r['price'].split('.')[1]) == 3 for r in rows)
    steps = [a - b for a, b in pairwise(prices)]
    assert all(s > 0 for s in steps)                                     # the price falls as the age rises
    second = [b - a for a, b in pairwise(steps)]
    # Smooth to age 102; the mortality table's last ages bend (0,980 0,866 0,702 0,386, as printed).
    assert all(abs(d) <= Decimal('0.013') for d in second[:87])
    assert (prices[20], prices[0], prices[-1]) == (Decimal('22.107'), Decimal('25.683'), Decimal('0.386'))


def test_the_rates_endpoint_gives_the_rows_and_the_table_in_a_few_queries(drafts, api, django_assert_max_num_queries):
    with django_assert_max_num_queries(4):
        wage = api.get('/api/topics/work/rates/accident_wage/')
    assert wage.status_code == 200 and len(wage.json()['rows']) == 4
    with django_assert_max_num_queries(4):
        tariff = api.get('/api/topics/work/rates/accident_tariff/')
    assert tariff.status_code == 200
    (row,) = tariff.json()['rows']
    assert row['from'] == '2010-12-03' and len(row['values']['rows']) == 92
    assert row['values']['rows'][20] == {'age': 35, 'price': '22.107', 'upTo': False, 'page': 5138}


def test_the_tools_door_shows_only_where_its_part_is_installed(drafts):
    def tools():
        return [t['key'] for t in kit.hub('work')['tools']]
    assert 'accident' not in tools()
    assert all(e['ref'] != 'tools/accident' for arts in kit.citing().values() for es in arts.values() for e in es)
    drafts.PARTS = ('workaccident',)
    kit.load.cache_clear()
    assert 'accident' in tools()
    tool = next(t for t in kit.hub('work')['tools'] if t['key'] == 'accident')
    assert tool['part'] == 'workaccident' and tool['title']['ar'] == 'حاسبة التعويض عن حادثة الشغل'
    # Reached from the accident's door, through its journey.
    door = next(d for d in kit.hub('work')['events'] if d['key'] == 'accident')
    assert door['to'] == 'journeys/accident'
    assert 'tools/accident' in [s.get('tool') for s in kit.load('work')['journeys']['accident']['steps']]
