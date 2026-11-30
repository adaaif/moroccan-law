"""A door that needs a part (`part: <name>` in a topic's hub.yaml): its tool is built into the site from a folder kept
outside this repository (web/src/parts/README.md), and the server gives the door only where PARTS names the part,
whatever `open`, a check or SHOW_DRAFTS say. The family's inheritance calculator is the part `irth`, the road's
compensation tool the part `accident`. Both states are read from the real folders; no query is added."""
import pytest

from apps.seo.services import phone_app
from apps.topics.services import cards, kit

pytestmark = pytest.mark.django_db

CALCULATOR = '/topics/family/tools/inheritance'


@pytest.fixture
def parts(settings, tmp_path):
    """The real folders, drafts shown (as in development: the most a reader could be shown), PARTS set per test."""
    settings.CORPUS_DIR = tmp_path
    settings.SHOW_DRAFTS = True
    kit.load.cache_clear()

    def install(*names):
        settings.PARTS = tuple(sorted(names))
        kit.load.cache_clear()
    yield install
    kit.load.cache_clear()


def _tools(slug):
    return [t['key'] for t in kit.hub(slug)['tools']]


def test_an_item_that_needs_a_part_shows_only_where_the_part_is_installed(settings):
    settings.SHOW_DRAFTS = True
    for parts, shown in (((), False), (('accident',), False), (('irth',), True), (('accident', 'irth'), True)):
        settings.PARTS = parts
        assert kit.shown({'part': 'irth', 'open': True, 'checked': {'by': 'a reviewer'}}) is shown, parts
    settings.PARTS = ()
    assert kit.shown({'open': True}) and kit.shown({})            # an item that needs no part is as it was


def test_without_its_part_the_calculator_has_no_door_anywhere(parts):
    parts()
    assert 'inheritance' not in _tools('family') and 'compensation' not in _tools('road')
    assert {'dates', 'support'} <= set(_tools('family'))               # the topic's own tools stay
    # Not in search's doors.
    assert CALCULATOR not in [m['path'] for m in kit.matching('كيفاش نقسمو الورث')]
    # Not in a journey's links: the page takes a step's tool from the hub's titles, which no longer hold it.
    assert all(t['key'] != 'inheritance' for t in kit.hub('family')['tools'])
    assert 'tools/inheritance' not in [step['to'] for step in kit.hub('family')['learn']]
    # Not in the link pictures, not among what cites an article, not on the reviewer's desk.
    assert cards.content('family', 'tools/inheritance') is None and cards.content('road', 'tools/compensation') is None
    assert all(e['ref'] != 'tools/inheritance' for arts in kit.citing().values() for es in arts.values() for e in es)
    assert 'tools/inheritance' not in [i['ref'] for i in kit.review('family')['items']]
    # /app keeps its words and links no calculator.
    assert 'calculator' not in phone_app.links()


def test_with_its_part_the_calculator_is_where_it_was(parts):
    parts('irth')
    assert 'inheritance' in _tools('family')
    assert [m['path'] for m in kit.matching('كيفاش نقسمو الورث')][:1] == [CALCULATOR]
    assert cards.content('family', 'tools/inheritance')['name'] == 'حاسبة الإرث'
    assert 'tools/inheritance' in [i['ref'] for i in kit.review('family')['items']]
    assert phone_app.links() == {'calculator': CALCULATOR}
    # Another part's door stays away: the road's compensation needs `accident`.
    assert 'compensation' not in _tools('road')
    parts('irth', 'accident')
    assert 'compensation' in _tools('road')


def test_the_topics_answer_takes_as_many_queries_with_its_part_as_without(parts, api):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    counts = []
    for names in ((), ('irth',)):
        parts(*names)
        with CaptureQueriesContext(connection) as seen:
            r = api.get('/api/topics/family/')
        assert r.status_code == 200
        counts.append(len(seen))
        assert ('inheritance' in [t['key'] for t in r.json()['module']['tools']]) is bool(names)
    assert counts[0] == counts[1], counts


def test_the_dahirs_articles_lead_to_the_simulator_only_where_its_part_is_installed(parts, api):
    """The way back from the law: the articles the compensation simulator computes with lead to it on their pages, as an
    article leads to every item that cites it, and only where its part is installed (drafts shown: it is not `open`)."""
    def leads(text, eid):
        return [e['ref'] for e in kit.cites_of(text)['articles'].get(eid, [])]
    parts('accident')
    for eid in ('art_3', 'art_4', 'art_5', 'art_9', 'art_10', 'art_11', 'art_12', 'art_13', 'art_15'):
        assert 'tools/compensation' in leads('/ma/dahir/1-84-177', eid), eid
    assert leads('/ma/dahir/1-84-177', 'art_5')[0] == 'tools/compensation'           # a tool before the journeys
    assert 'tools/compensation' in leads('/ma/loi/70-24', 'art_5') and 'tools/compensation' in leads('/ma/loi/70-24', 'annex')
    answer = api.get('/api/topics/cites/?text=/ma/dahir/1-84-177').json()['articles']['art_5'][0]
    assert answer['path'] == '/topics/road/tools/compensation' and answer['title']['ar'] == 'حاسبة التعويض عن حوادث السير'
    parts()
    assert 'tools/compensation' not in leads('/ma/dahir/1-84-177', 'art_5')
    assert 'tools/compensation' not in leads('/ma/loi/70-24', 'annex')
    assert all(e['ref'] != 'tools/compensation'
               for e in api.get('/api/topics/cites/?text=/ma/dahir/1-84-177').json()['articles'].get('art_5', []))
    # The victim's journey still leads from article 5 without the part.
    assert 'journeys/victim' in leads('/ma/dahir/1-84-177', 'art_5')
