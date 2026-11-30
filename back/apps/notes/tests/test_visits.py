"""The notes' log (apps/notes/services/visits.py): one row a page opened or a file downloaded, with where it came from;
nothing for what a page loads, a HEAD or a 404; old rows deleted once a day; a failure never stops the page."""
import logging
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import DatabaseError
from django.utils import timezone

from apps.notes.models import Visit
from apps.notes.tests.conftest import AR

pytestmark = pytest.mark.django_db

READER = {
    'HTTP_X_FORWARDED_FOR': '203.0.113.50, 198.51.100.7',      # what the visitor wrote, then what nginx appended
    'HTTP_CF_IPCOUNTRY': 'ma',
    'HTTP_USER_AGENT': 'Mozilla/5.0 ' + 'x' * 400,
    'HTTP_REFERER': 'https://mail.example.org/inbox/' + 'y' * 400,
    'HTTP_ACCEPT_LANGUAGE': 'fr-FR,fr;q=0.9,ar-MA;q=0.8,ar;q=0.7,en-US;q=0.6,en;q=0.5,es;q=0.4',
}


def test_a_page_opened_is_written_with_where_it_came_from(client, root):
    assert client.get('/notes/demo/fr', {'r': 'first-reader_1'}, **READER).status_code == 200
    visit = Visit.objects.get()
    assert (visit.note, visit.kind, visit.name) == ('demo', 'page', 'fr')
    assert visit.ip == '198.51.100.7'                   # the one nginx appended, never the visitor's own
    assert visit.country == 'MA' and visit.ref == 'first-reader_1'
    assert visit.agent == READER['HTTP_USER_AGENT'][:300] and len(visit.agent) == 300
    assert visit.referer == READER['HTTP_REFERER'][:300]
    assert visit.language == READER['HTTP_ACCEPT_LANGUAGE'][:60]
    assert abs(visit.at - timezone.now()) < timedelta(minutes=1)


def test_the_default_address_writes_the_language_it_gave(client, root):
    client.get('/notes/demo')
    client.get('/notes/french-only')
    assert sorted(Visit.objects.values_list('note', 'name')) == [('demo', 'ar'), ('french-only', 'fr')]


def test_a_download_is_written_by_its_path(client, root):
    client.get('/notes/demo/files/list.csv', {'r': 'nh'})
    visit = Visit.objects.get()
    assert (visit.kind, visit.name, visit.ref) == ('file', 'files/list.csv', 'nh')


@pytest.mark.parametrize('address', ['/notes/demo/style.css', '/notes/demo/img/one.png', '/notes/nothing',
                                     '/notes/demo/files/out.txt', '/notes/demo/ar.html'])
def test_what_a_page_loads_and_what_leads_nowhere_are_not_written(client, root, address):
    client.get(address)
    assert not Visit.objects.exists()


def test_a_head_is_not_written(client, root):
    assert client.head('/notes/demo').status_code == 200
    assert client.head('/notes/demo/files/list.csv').status_code == 200
    assert not Visit.objects.exists()


@pytest.mark.parametrize('ref', ['a b', 'x' * 41, '<script>', 'نون', ''])
def test_a_links_mark_is_kept_only_in_its_shape(client, root, ref):
    client.get('/notes/demo', {'r': ref})
    assert Visit.objects.get().ref == ''


@pytest.mark.parametrize('sent, kept', [('MA', 'MA'), ('fr', 'FR'), ('T1', 'T1'), ('XX', 'XX'), ('Morocco', ''),
                                        ('1A', ''), ('', '')])
def test_the_country_is_cloudflares_two_letters(client, root, sent, kept):
    client.get('/notes/demo', HTTP_CF_IPCOUNTRY=sent)
    assert Visit.objects.get().country == kept


@pytest.mark.parametrize('meta, kept', [
    ({}, '127.0.0.1'),                                                  # no proxy: the connection's own
    ({'HTTP_X_FORWARDED_FOR': '2001:db8:0:0::1'}, '2001:db8::1'),      # IPv6 whole, never folded to its /64
    ({'HTTP_X_FORWARDED_FOR': 'unknown'}, None),
    ({'HTTP_X_FORWARDED_FOR': '198.51.100.7, not-an-address'}, None),
    ({'REMOTE_ADDR': ''}, None),
])
def test_the_address_is_the_last_nginx_appended_or_unknown(client, root, meta, kept):
    client.get('/notes/demo', **meta)
    assert Visit.objects.get().ip == kept


def test_a_nul_in_a_header_is_left_out(client, root):
    client.get('/notes/demo', HTTP_USER_AGENT='a\x00b')
    assert Visit.objects.get().agent == 'ab'


def test_rows_past_their_days_are_deleted_once_a_day(client, root, settings):
    settings.NOTES_KEEP_DAYS = 180
    now = timezone.now()
    old = Visit.objects.create(at=now - timedelta(days=181), note='demo', kind='page', name='ar')
    recent = Visit.objects.create(at=now - timedelta(days=179), note='demo', kind='page', name='ar')
    client.get('/notes/demo')
    assert not Visit.objects.filter(pk=old.pk).exists() and Visit.objects.filter(pk=recent.pk).exists()
    later = Visit.objects.create(at=now - timedelta(days=200), note='demo', kind='page', name='fr')
    client.get('/notes/demo')
    assert Visit.objects.filter(pk=later.pk).exists()            # the day's DELETE was made already
    cache.clear()                                                # as if a new day had come
    client.get('/notes/demo/files/list.csv')
    assert not Visit.objects.filter(pk=later.pk).exists()
    assert Visit.objects.count() == 4


def test_a_page_opened_costs_one_insert_and_once_a_day_a_delete(client, root, django_assert_max_num_queries,
                                                                django_assert_num_queries):
    with django_assert_max_num_queries(2):
        client.get('/notes/demo')
    with django_assert_num_queries(1):
        client.get('/notes/demo/fr')
    with django_assert_num_queries(0):
        client.get('/notes/demo/style.css')


def test_the_page_answers_when_the_log_cannot_be_written(client, root, monkeypatch, caplog):
    class Away:
        def create(self, **fields):
            raise DatabaseError('the database is away')

    monkeypatch.setattr(Visit, 'objects', Away())
    with caplog.at_level(logging.ERROR, logger='apps.notes.services.visits'):
        page = client.get('/notes/demo', {'r': 'nh'})
    assert page.status_code == 200 and b''.join(page.streaming_content) == AR.encode()
    assert 'was not written' in caplog.text
