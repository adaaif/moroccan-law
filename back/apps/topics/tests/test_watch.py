"""The watch on the law a part stands on (apps/topics/services/parts.py, `manage.py watch_parts`; web/src/parts/README.md,
«law.json»): a part's file names its addresses and the day it follows the law to; the watch finds what the Bulletin
changed there after that day, tells the people who run the site once, and the part's door says so. The compensation simulator (the part
`accident`) is the case: the dahir 1.84.177's articles, law 70.24's table, the doctor's scale as a whole text."""
import json
from datetime import date

import pytest
from django.core import mail
from django.core.management import CommandError, call_command

from apps.consolidation.models import Change
from apps.corpus.models import Mention, Text
from apps.sources.models import Edition, Issue
from apps.topics.services import kit, parts

pytestmark = pytest.mark.django_db

DAHIR = '/akn/ma/act/dahir/1-84-177'
AS_OF = '2026-01-29'
STANDS_ON = ['/ma/dahir/1-84-177/art_5', '/ma/dahir/1-84-177/art_9', '/ma/dahir/1-84-177/art_11',
             '/ma/loi/70-24/annex', '/ma/decret/2-84-744']


@pytest.fixture
def part(settings, tmp_path):
    """The part `accident` installed, its law.json on the server, drafts shown (the door is not `open`), a letter
    address set. `write(asOf, addresses)` writes another law.json."""
    settings.CORPUS_DIR = tmp_path
    settings.PARTS_LAW_DIR = ''
    settings.PARTS = ('accident',)
    settings.SHOW_DRAFTS = True
    settings.PARTS_LETTER_TO = ['owner@example.test']
    settings.SITE_URL = 'https://example.test'
    kit.load.cache_clear()

    def write(as_of=AS_OF, addresses=STANDS_ON, name='accident'):
        (tmp_path / 'parts').mkdir(exist_ok=True)
        (tmp_path / 'parts' / f'{name}.law.json').write_text(json.dumps({'asOf': as_of, 'addresses': addresses}))
    write()
    yield write
    kit.load.cache_clear()


def issue(number: int, day: date) -> Issue:
    return Issue.objects.create(edition=Edition.GENERAL_AR, number=number, date=day)


@pytest.fixture
def staged(db):
    """An amending law published after the part's day, its change to article 5; what must not count beside it: law
    70.24's own change (on the day itself), a model's witness, a bill's proposal; a change to an article the part does not
    name (art. 20); a later decree applying article 9."""
    later = issue(7600, date(2027, 2, 10))
    Text.objects.create(akn_uri='/akn/ma/act/loi/12-27', type='law', number='12-27', title_ar='القانون رقم 12.27',
                        first_published_in=later, first_published_page=1234)
    row = dict(text_uri=DAHIR, verb='modified', by_kind='law', by_number='12-27', by_uri='/akn/ma/act/loi/12-27',
               issue=7600, page=1234, published_on=date(2027, 2, 10), effective_on=date(2027, 2, 10))
    Change.objects.create(number='5', source='reading', state='read', **row)
    Change.objects.create(number='20', source='reading', state='read', **row)
    Change.objects.create(number='5', source='model', **{**row, 'by_number': '99-27', 'by_uri': ''})
    Change.objects.create(number='5', source='bill', state='proposed', **{**row, 'by_number': '60-26', 'by_uri': ''})
    Change.objects.create(text_uri=DAHIR, number='5', verb='modified', source='reading', state='confirmed', by_kind='law',
                          by_number='70-24', by_uri='/akn/ma/act/loi/70-24', issue=7478, page=842,
                          published_on=date(2026, 1, 29), effective_on=date(2026, 1, 29))
    decree = Text.objects.create(akn_uri='/akn/ma/act/decret/2-27-10', type='decree', number='2-27-10',
                                 title_ar='مرسوم رقم 2.27.10', first_published_in=issue(7610, date(2027, 3, 1)),
                                 first_published_page=55)
    Mention.objects.create(from_uri=decree.akn_uri, from_eid='preamble', words='بناء على الظهير الشريف رقم 1.84.177',
                           kind='applies', to_uri=DAHIR, to_number='9', state='resolved')
    # An older decree applying the dahir (2.84.744 itself, in 1985) is the law the part already knows.
    old = Text.objects.create(akn_uri='/akn/ma/act/decret/2-84-744', type='decree', number='2-84-744',
                              first_published_in=issue(3768, date(1985, 1, 16)))
    Mention.objects.create(from_uri=old.akn_uri, from_eid='preamble', words='بناء على الظهير الشريف رقم 1.84.177',
                           kind='applies', to_uri=DAHIR, to_number='5', state='resolved')


def state(tmp_path) -> dict:
    return json.loads((tmp_path / 'parts' / 'watch.json').read_text(encoding='utf-8'))


def test_a_staged_change_is_reported_once_kept_and_told_in_one_letter(part, staged, tmp_path, capsys):
    call_command('watch_parts')
    said = capsys.readouterr().out
    assert 'accident: following the law to 2026-01-29; 3 found, 3 not told yet; changed on 2027-02-10 by /ma/loi/12-27' in said
    kept = state(tmp_path)['parts']['accident']
    assert [(f['kind'], f['address'], f['watched']) for f in kept['found']] == [
        ('change', '/ma/dahir/1-84-177/art_20', []),
        ('change', '/ma/dahir/1-84-177/art_5', ['/ma/dahir/1-84-177/art_5']),
        ('applies', '/ma/dahir/1-84-177/art_9', ['/ma/dahir/1-84-177/art_9'])]
    assert sorted(kept['told']) == sorted(f['key'] for f in kept['found'])
    # One letter, naming the part, the article, the text that changed it, its issue and page, and links.
    assert len(mail.outbox) == 1
    letter = mail.outbox[0]
    assert letter.to == ['owner@example.test'] and letter.subject == 'The law a part stands on moved: accident (3)'
    assert '- /ma/dahir/1-84-177/art_5: modified by law 12-27 «القانون رقم 12.27»; BO 7600, page 1234; published 2027-02-10' \
        in letter.body
    assert 'https://example.test/ma/dahir/1-84-177/art_5\n  https://example.test/ma/loi/12-27' in letter.body
    assert '- /ma/dahir/1-84-177/art_9: applied by decree 2-27-10 «مرسوم رقم 2.27.10»; BO 7610, page 55' in letter.body
    assert 'the part does not name' in letter.body.split('art_20')[1].split('\n- ')[0]
    # The door is told the first day, with the text that did it.
    assert parts.law('accident') == {'asOf': AS_OF, 'changed': {'on': '2027-02-10', 'by': '/ma/loi/12-27'}}
    # Run again: nothing new, no second letter, the same state.
    before = state(tmp_path)['parts']
    call_command('watch_parts')
    assert 'nothing new: no letter' in capsys.readouterr().out
    assert len(mail.outbox) == 1 and state(tmp_path)['parts'] == before


def test_the_watch_takes_the_same_queries_whatever_the_number_of_addresses(part, staged, django_assert_max_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    counts = []
    for addresses in (STANDS_ON, [*STANDS_ON, *(f'/ma/dahir/1-84-177/art_{n}' for n in range(30, 70)),
                                  *(f'/ma/loi/{n}-26/art_1' for n in range(10, 30))]):
        own = {'accident': {'asOf': AS_OF, 'addresses': addresses}}
        with CaptureQueriesContext(connection) as seen:
            found = parts.watch(own)
        counts.append(len(seen))
        assert any(f['address'] == '/ma/dahir/1-84-177/art_5' for f in found['accident'])
    assert counts[0] == counts[1] <= 5, counts


def test_with_no_part_installed_the_watch_does_nothing(part, staged, settings, tmp_path, capsys,
                                                       django_assert_num_queries):
    settings.PARTS = ()
    with django_assert_num_queries(0):
        call_command('watch_parts')
    assert 'nothing watched' in capsys.readouterr().out
    assert not (tmp_path / 'parts' / 'watch.json').exists() and not mail.outbox


def test_a_part_without_its_file_is_not_watched(part, staged, settings, tmp_path, capsys):
    settings.PARTS = ('accident', 'irth')
    call_command('watch_parts')
    assert 'irth: no irth.law.json' in capsys.readouterr().out
    assert list(state(tmp_path)['parts']) == ['accident']


def test_a_dry_run_prints_the_letter_and_writes_and_sends_nothing(part, staged, tmp_path, capsys):
    call_command('watch_parts', '--dry-run')
    said = capsys.readouterr().out
    assert 'the letter, not sent:' in said and 'modified by law 12-27' in said and 'changed on 2027-02-10' in said
    assert not (tmp_path / 'parts' / 'watch.json').exists() and not mail.outbox


def test_without_an_address_the_door_is_told_and_the_letter_waits(part, staged, settings, tmp_path, capsys):
    settings.PARTS_LETTER_TO = []
    call_command('watch_parts')
    assert 'PARTS_LETTER_TO is empty' in capsys.readouterr().out
    assert not mail.outbox and state(tmp_path)['parts']['accident']['told'] == {}
    assert parts.law('accident')['changed'] == {'on': '2027-02-10', 'by': '/ma/loi/12-27'}
    settings.PARTS_LETTER_TO = ['owner@example.test']
    call_command('watch_parts')
    assert len(mail.outbox) == 1


def test_a_letter_the_mail_did_not_take_is_tried_again(part, staged, monkeypatch, tmp_path):
    from apps.accounts.services import mail as letters
    monkeypatch.setattr(letters, 'plain', lambda to, subject, body: False)
    with pytest.raises(CommandError, match='not sent'):
        call_command('watch_parts')
    assert state(tmp_path)['parts']['accident']['told'] == {}


def test_a_state_it_cannot_read_stops_the_watch_and_stays(part, staged, tmp_path):
    (tmp_path / 'parts' / 'watch.json').write_text('{half', encoding='utf-8')
    with pytest.raises(CommandError, match='could not be read'):
        call_command('watch_parts')
    assert (tmp_path / 'parts' / 'watch.json').read_text() == '{half' and not mail.outbox


def test_a_part_that_followed_the_change_is_told_nothing_more(part, staged):
    call_command('watch_parts')
    # The engine follows law 12.27: its asOf moves past the change, and the door says nothing at once, before any run.
    part(as_of='2027-02-10')
    assert parts.law('accident') == {'asOf': '2027-02-10', 'changed': {'on': '2027-03-01', 'by': '/ma/decret/2-27-10'}}
    part(as_of='2027-03-01')
    assert parts.law('accident') == {'asOf': '2027-03-01', 'changed': None}
    # An address it no longer names does not count either.
    part(addresses=['/ma/dahir/1-84-177/art_11'])
    assert parts.law('accident') == {'asOf': AS_OF, 'changed': None}


def test_a_change_to_the_text_as_a_whole_reaches_every_article_named(part, tmp_path):
    Change.objects.create(text_uri=DAHIR, number='', verb='modified', source='reading', state='unclear', by_kind='order',
                          by_number='1-27', issue=7620, page=9, published_on=date(2027, 5, 3))
    found = parts.watch({'accident': parts.stands_on('accident')})['accident']
    assert [(f['address'], f['watched'], f['by'], f['settled']) for f in found] == [
        ('/ma/dahir/1-84-177', ['/ma/dahir/1-84-177/art_5', '/ma/dahir/1-84-177/art_9', '/ma/dahir/1-84-177/art_11'],
         None, False)]
    # A whole text named (the doctor's scale) is reached by a change to any of its articles.
    Change.objects.create(text_uri='/akn/ma/act/decret/2-84-744', number='3', verb='modified', source='reading',
                          by_kind='decree', by_number='2-27-50', published_on=date(2027, 6, 1))
    found = parts.watch({'accident': parts.stands_on('accident')})['accident']
    assert ('/ma/decret/2-84-744/art_3', ['/ma/decret/2-84-744']) in [(f['address'], f['watched']) for f in found]


def test_the_topics_answer_carries_the_parts_law_on_its_door_in_as_many_queries(part, staged, settings, api):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    call_command('watch_parts')
    counts = []
    for names in ((), ('accident',)):
        settings.PARTS = names
        kit.load.cache_clear()
        with CaptureQueriesContext(connection) as seen:
            r = api.get('/api/topics/road/')
        assert r.status_code == 200
        counts.append(len(seen))
        tools = {t['key']: t for t in r.json()['module']['tools']}
        assert ('compensation' in tools) is bool(names)
    assert counts[0] == counts[1], counts
    assert tools['compensation']['law'] == {'asOf': AS_OF, 'changed': {'on': '2027-02-10', 'by': '/ma/loi/12-27'}}
    assert 'law' not in tools['points']            # a door that needs no part is as it was


def test_the_door_says_none_when_the_server_holds_no_file_for_its_part(part, tmp_path):
    (tmp_path / 'parts' / 'accident.law.json').unlink()
    door = next(t for t in kit.hub('road')['tools'] if t['key'] == 'compensation')
    assert door['law'] is None


def test_the_apps_file_takes_the_watchs_day_unless_the_setting_says_one(part, settings, client, tmp_path):
    (tmp_path / 'parts' / 'irth.law.json').write_text(json.dumps({'asOf': '2026-11-01', 'addresses': ['/ma/loi/70-03']}))
    (tmp_path / 'parts' / 'watch.json').write_text(json.dumps({'parts': {'irth': {'asOf': '2026-11-01', 'told': {}, 'found': [
        {'key': 'k', 'kind': 'change', 'address': '/ma/loi/70-03/art_332', 'watched': ['/ma/loi/70-03'],
         'by': '/ma/loi/1-27', 'day': '2027-04-02'}]}}}))
    settings.APP_LAW_CHANGED = ''
    assert client.get('/app/irth.json').json()['law']['changed'] == '2027-04-02'
    settings.APP_LAW_CHANGED = '2027-01-31'
    assert client.get('/app/irth.json').json()['law']['changed'] == '2027-01-31'
    (tmp_path / 'parts' / 'irth.law.json').unlink()
    settings.APP_LAW_CHANGED = ''
    assert client.get('/app/irth.json').json()['law']['changed'] is None


def test_the_watch_never_empties_the_kept_answers_and_runs_after_each_fetch_and_deploy():
    """It writes only its own file, which the topic's kept answer names in its key: after any command not in READ_ONLY,
    manage.py empties every kept answer, and the fetch runs twice a day."""
    import manage
    from django.conf import settings
    assert 'watch_parts' in manage.READ_ONLY
    deploy = settings.BASE_DIR.parent / 'deploy'
    if not deploy.is_dir():
        pytest.skip('the repository is not beside the app')
    fetch = (deploy / 'fetch.sh').read_text(encoding='utf-8')
    assert 'manage.py watch_parts' in fetch and 'trap watch EXIT' in fetch
    assert 'manage.py watch_parts' in (deploy / 'deploy.sh').read_text(encoding='utf-8')
