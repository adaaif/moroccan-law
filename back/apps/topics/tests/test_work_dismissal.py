"""The door of the tool that computes what the Labour Code gives at the end of a contract: a part shown only where the
server installs it, reached from the dismissal's journey, beside the open end-of-contract tool, which stays."""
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


def _tools():
    return {t['key']: t for t in kit.hub('work')['tools']}


def test_the_tools_door_shows_only_where_its_part_is_installed(drafts):
    assert 'dismissal' not in _tools() and _tools()['end'].get('open')
    assert all(e['ref'] != 'tools/dismissal' for arts in kit.citing().values() for es in arts.values() for e in es)
    drafts.PARTS = ('dismissal',)
    kit.load.cache_clear()
    tools = _tools()
    assert tools['dismissal']['part'] == 'dismissal' and not tools['dismissal'].get('open')
    assert tools['dismissal']['title'] == {'ar': 'حاسبة مستحقات نهاية العقد', 'fr': 'Calculer ce qui est dû en fin de contrat'}
    assert 'end' in tools        # the open tool stays beside it


def test_it_is_reached_from_the_dismissal_door_through_its_journey_beside_the_open_tool(drafts):
    door = next(d for d in kit.hub('work')['events'] if d['key'] == 'dismissed')
    assert door['to'] == 'journeys/dismissed'
    steps = kit.load('work')['journeys']['dismissed']['steps']
    assert [s.get('tool') for s in steps if s.get('tool')] == ['tools/dismissal', 'tools/end', 'tools/cnss']
    court = next(s for s in steps if s.get('tool') == 'tools/dismissal')
    assert court['delay']['days'] == 90 and '/ma/loi/65-99/art_65' in court['cites']


def test_the_articles_it_computes_with_lead_to_it_only_where_its_part_is_installed(drafts):
    cites = next(t for t in kit.load('work')['hub']['tools'] if t['key'] == 'dismissal')['cites']
    assert {'/ma/loi/65-99/art_53', '/ma/loi/65-99/art_252', '/ma/decret/2-04-469/art_1'} <= set(cites)
    drafts.PARTS = ('dismissal',)
    kit.load.cache_clear()
    led = {(text, art) for text, arts in kit.citing().items() for art, es in arts.items()
           for e in es if e['ref'] == 'tools/dismissal'}
    assert ('/ma/loi/65-99', 'art_252') in led and ('/ma/decret/2-04-469', 'art_1') in led
