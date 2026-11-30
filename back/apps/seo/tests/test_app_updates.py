"""The phone app's own updates (apps/seo/services/app_updates.py and app_manifest.py, 18 Nov 2026, AP20): the answer to
expo-updates' question, the publisher's signing, and the folder nginx serves the files from."""
import email
import hashlib
import json
import re
import uuid
from base64 import b64decode, urlsafe_b64encode
from pathlib import Path

import pytest
from django.conf import settings

from apps.analytics.services import machines
from apps.seo.services import app_manifest

pytestmark = pytest.mark.django_db

URL = '/api/app/updates/manifest'
RUNTIME = 'a' * 40                       # a fingerprint, as `runtimeVersion: {policy: fingerprint}` gives it
BASE_URL = 'https://3adala.com/app/updates'
BUNDLE = b'hermes bytecode, pretend'
FONT = b'a font, pretend'
EXPECT = 'sig, keyid="main", alg="rsa-v1_5-sha256"'       # what a phone with the certificate sends
REPO = Path(settings.BASE_DIR).parent


@pytest.fixture(scope='module')
def key():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    return pem, private.public_key()


@pytest.fixture
def root(tmp_path, settings):
    settings.APP_UPDATES_ROOT = tmp_path
    return tmp_path


def _publish(root, key, *, created, runtime=RUNTIME, platform='android', directive=False, signed=True):
    """An update staged as publish-ota.sh stages it, signed as it signs it; its id."""
    uid = str(uuid.uuid4())
    folder = root / runtime / platform / uid
    folder.mkdir(parents=True)
    info = {'id': uid, 'createdAt': created, 'runtimeVersion': runtime, 'platform': platform}
    if directive:
        info['directive'] = 'rollBackToEmbedded'
    else:
        info['expoClient'] = {'name': 'الإرث المغربي', 'version': '1.1.0', 'android': {'versionCode': 1}}
        (folder / '_expo/static/js' / platform).mkdir(parents=True)
        (folder / '_expo/static/js' / platform / 'entry-abc.hbc').write_bytes(BUNDLE)
        (folder / 'assets').mkdir()
        (folder / 'assets' / hashlib.md5(FONT).hexdigest()).write_bytes(FONT)
        (folder / 'metadata.json').write_text(json.dumps({'version': 0, 'bundler': 'metro', 'fileMetadata': {platform: {
            'bundle': f'_expo/static/js/{platform}/entry-abc.hbc',
            'assets': [{'path': f'assets/{hashlib.md5(FONT).hexdigest()}', 'ext': 'ttf'}]}}}))
    (folder / 'update.json').write_text(json.dumps(info))
    if signed:
        app_manifest.sign_update(folder, root=root, base_url=BASE_URL, key_pem=key[0])
    return uid


def _get(client, *, platform='android', runtime=RUNTIME, protocol='1', **headers):
    sent = {'HTTP_EXPO_PLATFORM': platform, 'HTTP_EXPO_RUNTIME_VERSION': runtime,
            'HTTP_ACCEPT': 'multipart/mixed,application/expo+json,application/json', 'HTTP_EXPO_EXPECT_SIGNATURE': EXPECT}
    if protocol is not None:
        sent['HTTP_EXPO_PROTOCOL_VERSION'] = protocol
    sent.update(headers)
    return client.get(URL, **sent)


def _parts(response) -> dict[str, tuple[bytes, str]]:
    """{name: (body, expo-signature)} of a multipart/mixed answer, read as a MIME reader reads it."""
    raw = f"Content-Type: {response['Content-Type']}\r\n\r\n".encode() + response.content
    message = email.message_from_bytes(raw)
    assert message.is_multipart()
    found = {}
    for part in message.get_payload():
        assert part.get_content_type() == 'application/json'
        found[part.get_param('name', header='content-disposition')] = (part.get_payload(decode=True),
                                                                      part.get('expo-signature'))
    return found


def _verify(public_key, body: bytes, header: str):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding

    fields = dict(re.findall(r'(\w+)="([^"]*)"', header))
    assert fields['keyid'] == 'main' and fields['alg'] == 'rsa-v1_5-sha256'
    public_key.verify(b64decode(fields['sig']), body, padding.PKCS1v15(), hashes.SHA256())    # raises when wrong


def _hash(data: bytes) -> str:
    return urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()


def test_the_signed_manifest_is_sent_as_the_publisher_wrote_it_and_verifies(client, root, key):
    uid = _publish(root, key, created='2026-11-18T10:00:00.000Z')
    response = _get(client)
    assert response.status_code == 200 and response['Content-Type'].startswith('multipart/mixed; boundary=')
    assert response['expo-protocol-version'] == '1' and response['expo-sfv-version'] == '0'
    assert response['Cache-Control'] == 'private, max-age=0' and not response.cookies
    [(name, (body, signature))] = _parts(response).items()
    assert name == 'manifest'
    _verify(key[1], body, signature)
    assert body == (root / RUNTIME / 'android' / uid / 'signed-manifest.json').read_bytes()
    manifest = json.loads(body)
    assert manifest['id'] == uid and manifest['createdAt'] == '2026-11-18T10:00:00.000Z'
    assert manifest['runtimeVersion'] == RUNTIME and manifest['metadata'] == {}
    assert manifest['extra']['expoClient']['name'] == 'الإرث المغربي'
    assert body.isascii()                                   # no charset on the way can change a signed byte
    base = f'{BASE_URL}/{RUNTIME}/android/{uid}'
    launch = manifest['launchAsset']
    assert launch == {'hash': _hash(BUNDLE), 'key': hashlib.md5(BUNDLE).hexdigest(), 'contentType': 'application/javascript',
                      'fileExtension': '.bundle', 'url': f'{base}/_expo/static/js/android/entry-abc.hbc'}
    [font] = manifest['assets']
    assert font['hash'] == _hash(FONT) and font['url'] == f"{base}/assets/{hashlib.md5(FONT).hexdigest()}"
    assert font['fileExtension'] == '.ttf' and font['contentType'] == 'application/octet-stream'


def test_the_newest_update_of_the_asking_runtime_wins(client, root, key):
    _publish(root, key, created='2026-11-18T10:00:00.000Z')
    newest = _publish(root, key, created='2026-11-19T10:00:00.000Z')
    _publish(root, key, created='2026-11-20T10:00:00.000Z', runtime='b' * 40)
    _publish(root, key, created='2026-11-21T10:00:00.000Z', platform='ios')
    assert json.loads(_parts(_get(client))['manifest'][0])['id'] == newest


def test_another_runtime_or_platform_has_nothing_new(client, root, key):
    _publish(root, key, created='2026-11-18T10:00:00.000Z')
    for response in (_get(client, runtime='b' * 40), _get(client, platform='ios')):
        # «No update» is a 204: it needs no signature, which an unsigned directive would.
        assert response.status_code == 204 and response['expo-protocol-version'] == '1' and not response.content
    assert _get(client, runtime='c' * 40).status_code == 204                      # a runtime with no folder at all


def test_a_phone_running_the_newest_is_told_nothing_new(client, root, key):
    uid = _publish(root, key, created='2026-11-18T10:00:00.000Z')
    assert _get(client, HTTP_EXPO_CURRENT_UPDATE_ID=uid.upper()).status_code == 204
    assert _get(client, HTTP_EXPO_CURRENT_UPDATE_ID=str(uuid.uuid4())).status_code == 200


def test_an_update_half_uploaded_or_unsigned_is_never_offered(client, root, key):
    good = _publish(root, key, created='2026-11-18T10:00:00.000Z')
    # Its files came, update.json (uploaded last) did not yet.
    (root / RUNTIME / 'android' / str(uuid.uuid4()) / 'assets').mkdir(parents=True)
    # Not signed: a phone with the certificate would refuse it.
    _publish(root, key, created='2026-11-19T10:00:00.000Z', signed=False)
    # An update.json that does not read.
    broken = root / RUNTIME / 'android' / str(uuid.uuid4())
    broken.mkdir()
    (broken / 'update.json').write_text('{"id": "not an id", "createdAt": "2026-11-20T10:00:00.000Z"}')
    assert json.loads(_parts(_get(client))['manifest'][0])['id'] == good


def test_a_rollback_is_the_signed_directive_to_go_back_to_the_apps_own_script(client, root, key):
    _publish(root, key, created='2026-11-18T10:00:00.000Z')
    _publish(root, key, created='2026-11-19T10:00:00.000Z', directive=True)
    [(name, (body, signature))] = _parts(_get(client)).items()
    assert name == 'directive'
    _verify(key[1], body, signature)
    assert json.loads(body) == {'type': 'rollBackToEmbedded', 'parameters': {'commitTime': '2026-11-19T10:00:00.000Z'}}
    # A newer update after it is offered again.
    after = _publish(root, key, created='2026-11-20T10:00:00.000Z')
    assert json.loads(_parts(_get(client))['manifest'][0])['id'] == after


def test_a_body_changed_on_the_server_fails_on_the_phone(client, root, key):
    from cryptography.exceptions import InvalidSignature

    uid = _publish(root, key, created='2026-11-18T10:00:00.000Z')
    signed = root / RUNTIME / 'android' / uid / 'signed-manifest.json'
    signed.write_bytes(signed.read_bytes().replace(b'"metadata":{}', b'"metadata":{"x":1}'))
    body, signature = _parts(_get(client))['manifest']
    with pytest.raises(InvalidSignature):
        _verify(key[1], body, signature)


def test_a_signature_that_is_not_one_line_is_never_sent_as_a_header(client, root, key):
    uid = _publish(root, key, created='2026-11-18T10:00:00.000Z')
    (root / RUNTIME / 'android' / uid / 'signed-manifest.sig').write_text('sig="x"\r\nset-cookie: a=b\n')
    assert _get(client).status_code == 204


@pytest.mark.parametrize('headers, field', [
    ({'platform': 'windows'}, 'expo-platform'),
    ({'runtime': '../../etc'}, 'expo-runtime-version'),
    ({'runtime': ''}, 'expo-runtime-version'),
    ({'protocol': '0'}, 'expo-protocol-version'),
    ({'protocol': None}, 'expo-protocol-version'),
])
def test_a_request_expo_updates_would_not_make_is_refused_in_the_one_error_shape(client, root, headers, field):
    response = _get(client, **headers)
    assert response.status_code == 400
    assert response.json() == {'errors': [{'field': field, 'code': 'invalid'}]}
    assert client.post(URL).status_code == 405


def test_nothing_of_the_phone_is_read_and_no_query_is_made(client, root, key, django_assert_num_queries):
    _publish(root, key, created='2026-11-18T10:00:00.000Z')
    plain = _parts(_get(client))
    with django_assert_num_queries(0):
        # expo-updates' per-install header (the app sends a constant in its place: the app's app.json `requestHeaders`),
        # a crash's message and a cookie: the same answer, whatever they say.
        marked = _get(client, HTTP_EAS_CLIENT_ID=str(uuid.uuid4()), HTTP_EXPO_FATAL_ERROR='TypeError: x',
                      HTTP_COOKIE='reader=1')
    assert _parts(marked) == plain and not marked.cookies


def test_the_check_is_answered_while_the_gate_is_closed(client, root, key, settings):
    _publish(root, key, created='2026-11-18T10:00:00.000Z')
    settings.GATE_PASSWORD = 'closed'
    assert _get(client).status_code == 200
    assert client.get('/api/corpus/texts/').status_code == 401                       # the rest stays behind it


def test_the_publishers_command_signs_and_says_where_never_the_key(root, key, tmp_path_factory, capsys):
    uid = _publish(root, key, created='2026-11-18T10:00:00.000Z', signed=False)
    pem = tmp_path_factory.mktemp('key') / 'private-key.pem'
    pem.write_bytes(key[0])
    folder = root / RUNTIME / 'android' / uid
    assert app_manifest.main(['sign', str(folder), '--root', str(root), '--base-url', BASE_URL, '--key', str(pem)]) == 0
    said = capsys.readouterr().out
    assert said == f'[ota] signed the manifest in {folder}\n'
    body, signature = app_manifest.read_signed(folder, 'manifest')
    _verify(key[1], body, signature)


def test_the_files_are_files_for_the_nights_counts():
    assert machines.kind_of(f'/app/updates/{RUNTIME}/android/{uuid.uuid4()}/assets/0123abcd') == 'file'
    assert machines.kind_of(URL) == 'api' and machines.kind_of('/app') == 'page'


def test_nginx_serves_the_files_from_the_folder_django_reads_outside_the_gate():
    from config.settings import base

    conf = (REPO / 'deploy' / 'nginx.conf').read_text(encoding='utf-8')
    location = re.search(r'\n    location \^~ /app/updates/ \{\n(.*?)\n    \}', conf, re.S).group(1)
    assert 'alias @ROOT@/data/app/updates/;' in location and 'auth_request' not in location
    assert 'add_header Cache-Control "public, max-age=31536000, immutable";' in location
    # The server's CORPUS_DIR is @ROOT@/data (deploy/deploy.sh), which the setting's default is under.
    assert base.APP_UPDATES_ROOT == base.CORPUS_DIR / 'app' / 'updates'
    assert 'mkdir -p "$ROOT/data/app/updates"' in (REPO / 'deploy' / 'deploy.sh').read_text(encoding='utf-8')


@pytest.mark.skipif(not (REPO / 'mobile' / 'app.json').exists(), reason='the app is not beside the site')
def test_the_app_asks_this_address_and_expects_this_signature():
    from django.urls import resolve

    from apps.seo import views

    updates = json.loads((REPO / 'mobile' / 'app.json').read_text(encoding='utf-8'))['expo']['updates']
    assert updates['url'] == f"{BASE_URL.removesuffix('/app/updates')}{URL}"
    assert resolve(URL).func is views.app_update_manifest
    assert updates['codeSigningMetadata'] == {'keyid': app_manifest.KEY_ID, 'alg': app_manifest.ALG}
    certificate = (REPO / 'mobile' / updates['codeSigningCertificate']).read_text(encoding='ascii')
    assert certificate.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE KEY' not in certificate
