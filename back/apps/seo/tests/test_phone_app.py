"""The site's side of the phone app «الإرث المغربي» (apps/seo/services/phone_app.py, 18 Nov 2026): the file it reads once
a day, the two files that let it open the calculator's links, and where the site says the app is."""
import json
from datetime import date

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from apps.analytics.services import machines
from apps.corpus.services import heads
from apps.sources.models import Edition, Issue
from apps.sources.services import coverage
from config.settings import base

pytestmark = pytest.mark.django_db

PRINT = ':'.join(['AB'] * 32)
APP = 'org.example.inheritance'


@pytest.fixture(autouse=True)
def app_id(settings):
    settings.APP_PACKAGE = APP


@pytest.fixture
def ledger(settings, tmp_path):
    """A Bulletin read to `keys` (each listing nothing, so read), as the links pipeline writes coverage.json."""
    settings.CORPUS_DIR = tmp_path

    def read(*keys_and_days):
        runs = tmp_path / 'reports' / 'runs'
        runs.mkdir(parents=True, exist_ok=True)
        (runs / coverage.QUEUE).write_text(''.join(f'{k} {d} u\n' for k, d in keys_and_days))
        (tmp_path / 'reports' / 'coverage.json').write_text(json.dumps(
            {k: {'date': d, 'listed': 0, 'loaded': 0, 'unfound': 0} for k, d in keys_and_days}))
        coverage._cache.clear()

    coverage._cache.clear()
    yield read
    coverage._cache.clear()


def test_the_update_file_has_the_shape_the_app_reads(client, ledger):
    ledger(('7558', '2026-11-12'), ('7559', '2026-11-16'))
    r = client.get('/app/irth.json')
    assert r.status_code == 200 and r['Content-Type'] == 'application/json'
    assert r.json() == {'engine': {'min': '2.1'}, 'law': {'code': '70-03', 'read_to': 7559, 'changed': None},
                        'at': timezone.localdate().isoformat()}


def test_read_to_is_the_issue_every_laws_page_says_was_read_last(client, ledger):
    # «قرينا الجريدة الرسمية حتى العدد …» (features/corpus/Currency.tsx) reads coverage.since()['latest'].
    ledger(('7556', '2026-11-02'), ('7556-bis', '2026-11-03'))
    said = coverage.since(date(2026, 1, 1))['latest']['key']
    assert said == '7556-bis' and client.get('/app/irth.json').json()['law']['read_to'] == 7556
    ledger()
    assert client.get('/app/irth.json').json()['law']['read_to'] is None          # nothing read yet


def test_the_settings_say_the_engine_and_the_day_a_new_law_applies(client, ledger, settings):
    settings.APP_ENGINE_MIN, settings.APP_LAW_CHANGED = '2.1', '2027-01-31'
    assert client.get('/app/irth.json').json()['engine'] == {'min': '2.1'}
    assert client.get('/app/irth.json').json()['law']['changed'] == '2027-01-31'


def test_the_update_file_is_kept_an_hour_carries_an_etag_and_sets_no_cookie(client, ledger):
    ledger(('7559', '2026-11-16'))
    r = client.get('/app/irth.json')
    assert r['Cache-Control'] == 'public, max-age=3600' and r['ETag'] and not r.cookies
    assert r['Access-Control-Allow-Origin'] == '*'
    assert client.get('/app/irth.json', HTTP_IF_NONE_MATCH=r['ETag']).status_code == 304
    assert client.post('/app/irth.json').status_code == 405


def test_the_update_file_is_the_same_whatever_the_gate_or_the_drafts(client, ledger, settings):
    ledger(('7559', '2026-11-16'))
    open_ = client.get('/app/irth.json').json()
    settings.GATE_PASSWORD, settings.SHOW_DRAFTS = 'closed', True
    r = client.get('/app/irth.json')
    assert r.status_code == 200 and r.json() == open_
    assert client.get('/library').status_code == 302                              # the rest stays behind the gate


def test_the_update_file_costs_one_query_cold_and_none_warm(client, ledger, django_assert_max_num_queries,
                                                            django_assert_num_queries):
    # Sixty issues the site holds: the ledger reads them in one query, whatever their number.
    Issue.objects.bulk_create(Issue(edition=Edition.GENERAL_AR, number=n, date=date(2026, 1, 1)) for n in range(7500, 7560))
    ledger(('7559', '2026-11-16'))
    with django_assert_max_num_queries(1):
        client.get('/app/irth.json')
    with django_assert_num_queries(0):
        assert client.get('/app/irth.json').json()['law']['read_to'] == 7559


def test_the_update_file_is_a_file_for_the_nights_counts_and_app_a_page():
    # count_machines reads nginx's log: the app's daily request is never counted as a page shown.
    assert machines.kind_of('/app/irth.json') == 'file' and machines.kind_of('/app') == 'page'
    assert machines.kind_of('/app/elsewhere') == 'other'


def test_androids_file_answers_404_until_the_certificates_are_named(client, settings):
    settings.APP_ANDROID_SHA256 = []
    assert client.get('/.well-known/assetlinks.json').status_code == 404
    settings.APP_ANDROID_SHA256, settings.APP_PACKAGE = [PRINT], ''
    assert client.get('/.well-known/assetlinks.json').status_code == 404        # nor without the app's id
    settings.APP_PACKAGE = APP
    settings.APP_ANDROID_SHA256 = [PRINT]
    r = client.get('/.well-known/assetlinks.json')
    assert r.status_code == 200 and r['Content-Type'] == 'application/json'
    assert r.json() == [{'relation': ['delegate_permission/common.handle_all_urls'],
                         'target': {'namespace': 'android_app', 'package_name': APP,
                                    'sha256_cert_fingerprints': [PRINT]}}]


def test_apples_file_answers_404_until_the_team_is_named_and_claims_the_calculator(client, settings):
    settings.APP_IOS_TEAM_ID = ''
    assert client.get('/.well-known/apple-app-site-association').status_code == 404
    settings.APP_IOS_TEAM_ID, settings.APP_PACKAGE = 'A1B2C3D4E5', ''
    assert client.get('/.well-known/apple-app-site-association').status_code == 404
    settings.APP_PACKAGE = APP
    settings.APP_IOS_TEAM_ID = 'A1B2C3D4E5'
    r = client.get('/.well-known/apple-app-site-association')
    assert r.status_code == 200 and r['Content-Type'] == 'application/json'          # no redirect, no extension
    [detail] = r.json()['applinks']['details']
    assert detail['appIDs'] == [f'A1B2C3D4E5.{APP}']
    first = [{k: v for k, v in c.items() if k != 'comment'} for c in detail['components']]
    assert first == [{'/': '/topics/family/tools/inheritance/choices', 'exclude': True},
                     {'/': '/topics/family/tools/inheritance', '#': 'v*'},
                     {'/': '/topics/family/tools/inheritance'},
                     {'/': '/topics/family/tools/inheritance/*'}]


def test_the_link_files_are_read_while_the_gate_is_closed(client, settings):
    settings.GATE_PASSWORD, settings.APP_ANDROID_SHA256, settings.APP_IOS_TEAM_ID = 'closed', [PRINT], 'A1B2C3D4E5'
    assert client.get('/.well-known/assetlinks.json').status_code == 200
    assert client.get('/.well-known/apple-app-site-association').status_code == 200


def test_where_the_app_is_comes_with_what_is_open(api, settings):
    assert api.get('/api/auth/register/').json()['app'] == {}
    settings.APP_TESTERS_URL = f'https://play.google.com/apps/testing/{APP}'
    settings.APP_IOS_ID = '6700000000'
    said = {'testers': f'https://play.google.com/apps/testing/{APP}', 'ios_id': '6700000000'}
    assert api.get('/api/auth/register/').json()['app'] == said
    flags = json.loads(heads.flags().split('>', 1)[1].rsplit('<', 1)[0])
    assert flags['app'] == said


@pytest.mark.parametrize('value, kept', [('', ''), ('2027-01-31', '2027-01-31')])
def test_the_day_a_new_law_applies_is_empty_or_a_real_day(value, kept):
    assert base._day(value) == kept


@pytest.mark.parametrize('value', ['2027-02-30', '31/01/2027', '20270131', '2027-W05-1', 'tomorrow'])
def test_a_wrong_day_stops_the_start(value):
    with pytest.raises(ImproperlyConfigured):
        base._day(value)


def test_the_other_settings_are_checked_when_they_are_read():
    assert base._fingerprints(f' {PRINT.lower()} ,{PRINT}') == [PRINT, PRINT]
    assert base._fingerprints('') == [] and base._version('2.0') == '2.0'
    for wrong in (lambda: base._fingerprints('AB:CD'), lambda: base._version('2'), lambda: base._version('v2.0'),
                  lambda: base._matching('APP_PLAY_URL', base._HTTPS, 'https')('javascript:alert(1)'),
                  lambda: base._matching('APP_IOS_ID', r'[0-9]{6,12}', 'digits')('id123')):
        with pytest.raises(ImproperlyConfigured):
            wrong()
    assert base._matching('APP_IOS_URL', base._HTTPS, 'https')('') == ''
    package = base._matching('APP_PACKAGE', r'[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+', 'an app id')
    assert package(APP) == APP
    for wrong in ('Org.Example', 'example', '3adala.app', 'org.example.app/x'):
        with pytest.raises(ImproperlyConfigured):
            package(wrong)
