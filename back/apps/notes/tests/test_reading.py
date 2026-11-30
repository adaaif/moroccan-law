"""Reading the notes' log: the admin's list (read only, the same queries for 3 rows as for 30) and `note_visits`, each
row with the city and the operator its address gives when DB-IP's databases are there."""
import re
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse
from django.utils import timezone

import manage
from apps.corpus.services import operators
from apps.corpus.tests.test_operators import CITIES, NAMED, database
from apps.notes.models import Visit

pytestmark = pytest.mark.django_db

LIST = reverse('admin:notes_visit_changelist')


def visits(n: int, **fields) -> list[Visit]:
    now = timezone.now()
    return [Visit.objects.create(**{'at': now - timedelta(minutes=i), 'note': 'demo', 'kind': 'page', 'name': 'ar',
                                    'ip': f'192.0.2.{i % 250 + 1}', 'country': 'MA', 'ref': 'nh',
                                    'agent': 'Mozilla/5.0 (Linux; Android 14) ' + 'x' * 100, **fields})
            for i in range(n)]


@pytest.fixture
def geo(settings, tmp_path, monkeypatch):
    """DB-IP's two databases as the tests write them: 41.92.10.7 is in Rabat on Maroc Telecom, 196.200.1.7 in Paris on
    an operator without a name."""
    folder = tmp_path / 'geo'
    folder.mkdir()
    (folder / operators.ASN).write_bytes(database(records=NAMED))
    (folder / operators.CITY).write_bytes(database(records=CITIES))
    settings.GEOIP_DIR = str(folder)
    monkeypatch.setattr(operators, '_readers', {})


def shapes(admin_client, params=None) -> list[str]:
    with CaptureQueriesContext(connection) as queries:
        page = admin_client.get(LIST, params or {})
    assert page.status_code == 200
    return [re.sub(r"'[^']*'|\b\d+\b", '?', q['sql']) for q in queries.captured_queries]


def test_the_admins_list_costs_the_same_for_3_rows_as_for_30(admin_client):
    visits(3)
    admin_client.get(LIST)
    three = shapes(admin_client)
    visits(27)
    thirty = shapes(admin_client)
    assert len(thirty) == len(three)
    page = admin_client.get(LIST)
    assert len(page.context['cl'].result_list) == 30
    text = page.content.decode()
    assert 'Mozilla/5.0 (Linux; Android 14) xxx' in text and 'x' * 100 not in text       # the browser, shortened
    for params in ({'note': 'demo'}, {'kind__exact': 'page'}, {'country': 'MA'}, {'ref': 'nh'}, {'q': '192.0.2.4'},
                   {'q': 'Android'}, {'at__year': timezone.now().year}):
        assert len(shapes(admin_client, params)) <= len(three) + 1, params


def test_the_admins_list_is_read_only(admin_client):
    visit = visits(1)[0]
    assert admin_client.get(reverse('admin:notes_visit_add')).status_code == 403
    assert admin_client.post(reverse('admin:notes_visit_delete', args=[visit.pk]), {'post': 'yes'}).status_code == 403
    assert Visit.objects.filter(pk=visit.pk).exists()


def test_the_command_prints_the_log_newest_first():
    now = timezone.now()
    Visit.objects.create(at=now - timedelta(days=10), note='demo', kind='page', name='fr', ip='198.51.100.7',
                         agent='Old/1.0')
    Visit.objects.create(at=now - timedelta(hours=1), note='demo', kind='file', name='files/list.csv', country='MA',
                         ref='nh', referer='https://mail.example.org/', agent='Mozilla/5.0 (X11; Linux x86_64)')
    Visit.objects.create(at=now, note='other', kind='page', name='ar', ip='2001:db8::1', agent='')
    out = StringIO()
    call_command('note_visits', stdout=out)
    lines = out.getvalue().splitlines()
    assert lines[0].split() == ['when', 'note', 'kind', 'name', 'ip', 'country', 'city', 'operator', 'ref', 'referer',
                                'agent']
    assert [line.split()[2] for line in lines[1:4]] == ['other', 'demo', 'demo']                # newest first
    assert lines[2].endswith('Mozilla/5.0 (X11; Linux x86_64)') and 'files/list.csv' in lines[2]
    assert lines[-2:] == ['2 page(s) opened, 1 file(s) downloaded.',
                          'City and operator: IP Geolocation by DB-IP (https://db-ip.com).']
    assert str(Visit.objects.get(note='other')) == f'other page ar at {now:%Y-%m-%d %H:%M}'

    out = StringIO()
    call_command('note_visits', 'demo', '--days', '2', stdout=out)
    lines = out.getvalue().splitlines()
    assert len(lines) == 4 and 'files/list.csv' in lines[1] and lines[-2] == '0 page(s) opened, 1 file(s) downloaded.'

    out = StringIO()
    call_command('note_visits', 'nothing', stdout=out)
    assert out.getvalue() == 'No visit.\n'


def test_a_rows_city_and_operator_are_read_from_its_address_and_never_kept(admin_client, geo):
    now = timezone.now()
    Visit.objects.create(at=now, note='demo', kind='page', name='fr', ip='41.92.10.7', country='MA', agent='A/1')
    Visit.objects.create(at=now - timedelta(minutes=1), note='demo', kind='page', name='fr', ip='196.200.1.7',
                         country='FR', agent='B/1')
    Visit.objects.create(at=now - timedelta(minutes=2), note='demo', kind='page', name='fr', ip=None, agent='C/1')
    out = StringIO()
    call_command('note_visits', 'demo', stdout=out)
    named, bare, unknown = out.getvalue().splitlines()[1:4]
    assert 'Rabat, Rabat-Salé-Kénitra' in named and 'Maroc Telecom' in named
    assert 'Paris' in bare and 'Maroc Telecom' not in bare
    assert unknown.split()[5:9] == ['-', '-', '-', '-']                     # no address: no country, city or operator
    page = admin_client.get(LIST).content.decode()
    assert 'Rabat, Rabat-Salé-Kénitra' in page and 'Maroc Telecom' in page and 'city (db-ip)' in page.lower()
    assert not any(f.name in ('city', 'operator') for f in Visit._meta.get_fields())      # read, never written


def test_the_command_reads_only():
    """It writes nothing an answer reads: after any command not in READ_ONLY, manage.py empties every kept answer."""
    assert 'note_visits' in manage.READ_ONLY
