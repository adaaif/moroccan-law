"""Where /notes/ leads (apps/notes/services/pages.py, views.py): a note's pages in both languages, what they load, the
files to download, and a 404 for anything else, every answer with noindex."""
import pytest

from apps.notes.tests.conftest import AR, CSV, FR, PNG

pytestmark = pytest.mark.django_db


def body(response) -> bytes:
    return b''.join(response.streaming_content) if response.streaming else response.content


def unlisted(response, kept: str = 'no-store'):
    assert response['X-Robots-Tag'] == 'noindex, nofollow'
    assert response['Cache-Control'] == kept


@pytest.mark.parametrize('address', ['/notes/demo', '/notes/demo/', '/notes/demo/ar'])
def test_the_note_opens_on_its_arabic_page(client, root, address):
    page = client.get(address)
    assert page.status_code == 200 and body(page) == AR.encode()
    assert page['Content-Type'] == 'text/html; charset=utf-8'
    assert not page.has_header('Content-Disposition')
    unlisted(page)


def test_the_french_page_is_asked_by_its_language(client, root):
    page = client.get('/notes/demo/fr')
    assert page.status_code == 200 and body(page) == FR.encode()
    unlisted(page)


def test_a_note_with_only_a_french_page_opens_on_it(client, root):
    assert body(client.get('/notes/french-only')) == FR.encode()
    assert client.get('/notes/french-only/ar').status_code == 404


@pytest.mark.parametrize('name, kind, content', [
    ('style.css', 'text/css; charset=utf-8', b'body { margin: 0 }'),
    ('img/one.png', 'image/png', PNG),
])
def test_what_a_page_loads_is_kept_an_hour(client, root, name, kind, content):
    answer = client.get(f'/notes/demo/{name}')
    assert answer.status_code == 200 and body(answer) == content
    assert answer['Content-Type'] == kind and not answer.has_header('Content-Disposition')
    unlisted(answer, kept='public, max-age=3600')


@pytest.mark.parametrize('name, kind, saved', [
    ('files/list.csv', 'text/csv; charset=utf-8', 'list.csv'),
    ('files/tool.py', 'text/x-python; charset=utf-8', 'tool.py'),
    ('files/data.bin1', 'application/octet-stream', 'data.bin1'),
    ('files/same.csv', 'text/csv; charset=utf-8', 'same.csv'),       # a symlink inside the note, by its own name
])
def test_a_download_is_an_attachment_never_kept_on_the_way(client, root, name, kind, saved):
    answer = client.get(f'/notes/demo/{name}')
    assert answer.status_code == 200
    assert answer['Content-Type'] == kind
    assert answer['Content-Disposition'] == f'attachment; filename="{saved}"'
    unlisted(answer)
    if name.endswith('.csv'):
        assert body(answer) == CSV.encode()


@pytest.mark.parametrize('address', [
    '/notes/nothing',                       # no such note
    '/notes/Demo',                          # a slug is lower case
    '/notes/demo_x',
    '/notes/' + 'a' * 61,
    '/notes/demo/en',                       # no such language, no such file
    '/notes/demo/..%2f..%2foutside.txt',    # out of the folder
    '/notes/demo/../outside.txt',
    '/notes/demo/files/../../outside.txt',
    '/notes/demo//etc/passwd',              # an absolute path
    '/notes/demo/.secret',                  # a dotfile
    '/notes/demo/img/.hidden.png',
    '/notes/demo/ar.html',                  # a page only by its language
    '/notes/demo/files/page.html',
    '/notes/demo/FR.HTML',
    '/notes/demo/files/out.txt',            # a symlink leading out
    '/notes/demo/files/loop',               # a symlink to itself
    '/notes/demo/files',                    # a folder
    '/notes/demo/img/',
    '/notes/demo/files/' + 'x' * 200,
])
def test_anything_else_is_the_sites_404_and_still_unlisted(client, root, address):
    answer = client.get(address)
    assert answer.status_code == 404, address
    unlisted(answer)
    assert b'outside the note' not in answer.content


def test_a_head_is_answered_and_a_post_refused(client, root):
    head = client.head('/notes/demo/fr')
    assert head.status_code == 200 and head['Content-Type'] == 'text/html; charset=utf-8'
    for method in (client.post, client.put, client.delete):
        refused = method('/notes/demo/fr')
        assert refused.status_code == 405
        unlisted(refused)


def test_without_its_folder_a_note_is_not_found(client, settings, tmp_path):
    settings.NOTES_ROOT = tmp_path / 'none'
    assert client.get('/notes/demo').status_code == 404
