"""A made-up note in a folder of the test's own (NOTES_ROOT), never a real one."""
import pytest

AR = '<!doctype html><html lang="ar" dir="rtl"><head><title>مذكرة</title></head><body>نص المذكرة</body></html>'
FR = '<!doctype html><html lang="fr"><head><title>Note</title></head><body>Le texte de la note</body></html>'
CSV = 'name,count\nا,1\n'
PNG = b'\x89PNG\r\n\x1a\n pretend'


@pytest.fixture
def root(tmp_path, settings):
    settings.NOTES_ROOT = tmp_path / 'notes'
    folder = settings.NOTES_ROOT / 'demo'
    (folder / 'img').mkdir(parents=True)
    (folder / 'files').mkdir()
    (folder / 'ar.html').write_text(AR, encoding='utf-8')
    (folder / 'fr.html').write_text(FR, encoding='utf-8')
    (folder / 'style.css').write_text('body { margin: 0 }', encoding='utf-8')
    (folder / 'img' / 'one.png').write_bytes(PNG)
    (folder / 'files' / 'list.csv').write_text(CSV, encoding='utf-8')
    (folder / 'files' / 'tool.py').write_text('print(1)\n', encoding='utf-8')
    (folder / 'files' / 'data.bin1').write_bytes(b'\x00\x01')
    (folder / 'files' / 'page.html').write_text(FR, encoding='utf-8')
    (folder / '.secret').write_text('no', encoding='utf-8')
    (folder / 'img' / '.hidden.png').write_bytes(PNG)
    (tmp_path / 'outside.txt').write_text('outside the note', encoding='utf-8')
    (folder / 'files' / 'out.txt').symlink_to(tmp_path / 'outside.txt')
    (folder / 'files' / 'same.csv').symlink_to(folder / 'files' / 'list.csv')
    (folder / 'files' / 'loop').symlink_to(folder / 'files' / 'loop')
    french = settings.NOTES_ROOT / 'french-only'
    french.mkdir()
    (french / 'fr.html').write_text(FR, encoding='utf-8')
    return settings.NOTES_ROOT
