"""`load_version`: a text's version read on the Bulletin's page images, from a file. It says what it would change, writes
only with --write, replaces the version of the same day and kind articles and all, leaves the text's other versions
alone, and changes nothing when run again. The version files the repository holds load as they are."""
from datetime import date
from pathlib import Path

import pytest
import yaml
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.corpus.models import Article, Consolidation, Text, Version
from apps.sources.models import Document, Issue

pytestmark = pytest.mark.django_db

VERSIONS = Path(__file__).resolve().parents[1] / 'data' / 'versions'


@pytest.fixture
def held():
    doc = Document.objects.create(source='sgg_bo', kind='bo_issue', sha256='5' * 64, path='issues/bo_ar/BO_3753_ar.pdf',
                                  mime='application/pdf', bytes=1, language='ar', fetched_at=timezone.now())
    issue = Issue.objects.create(edition='general_ar', number=3753, date=date(1984, 10, 3), document=doc)
    text = Text.objects.create(akn_uri='/akn/ma/act/dahir/1-84-177', type='dahir', number='1-84-177', title_ar='ظهير شريف')
    today = Version.objects.create(text=text, language='ar', valid_from=date(2026, 1, 29), consolidation=Consolidation.ADALA)
    Article.objects.create(version=today, order=1, label='المادة الأولى', number='1', eid='art_1', body='اليوم')
    return text, issue


def spec(**more):
    return {'text': '/ma/dahir/1-84-177', 'language': 'ar', 'consolidation': 'as_published', 'valid_from': '1984-12-01',
            'valid_to': '2026-01-28', 'issue': {'edition': 'general_ar', 'number': 3753}, 'pages': '930-936',
            'preamble': 'بناء على الدستور', 'closing': 'وحرر بفاس',
            'articles': [{'label': 'المادة الأولى', 'number': '1', 'page': 930, 'headings': ['الباب الأول'], 'body': 'أمس'},
                         {'label': 'جدول ملحق', 'number': 'annex', 'page': 934, 'body': '| الأجرة | 21 |'}], **more}


def write(tmp_path, *docs):
    path = tmp_path / 'version.yaml'
    path.write_text(yaml.safe_dump_all(docs, allow_unicode=True), encoding='utf-8')
    return str(path)


def test_it_says_what_it_would_write_and_writes_only_when_asked(held, tmp_path, capsys):
    text, issue = held
    path = write(tmp_path, spec())
    call_command('load_version', path)
    assert 'new (not written: --write)' in capsys.readouterr().out
    assert text.versions.count() == 1
    call_command('load_version', path, write=True)
    v = text.versions.get(consolidation='as_published')
    assert (v.valid_from, v.valid_to, v.source_document_id, v.source_pages, v.preamble, v.closing) == \
        (date(1984, 12, 1), date(2026, 1, 28), issue.document_id, '930-936', 'بناء على الدستور', 'وحرر بفاس')
    assert list(v.articles.values_list('eid', 'number', 'printed_page', 'heading_path', 'body')) == [
        ('art_1', '1', 930, ['الباب الأول'], 'أمس'), ('annex', 'annex', 934, [], '| الأجرة | 21 |')]
    # Today's version is untouched, and a reading of 31 December 2025 finds the earlier one.
    assert text.versions.get(consolidation='adala').articles.get().body == 'اليوم'
    assert text.latest_version().consolidation == 'adala'
    from apps.consolidation.services.history import pick_version
    assert pick_version(text, date(2025, 12, 31))[0].pk == v.pk


def test_run_again_it_changes_nothing_and_a_new_reading_replaces_the_articles(held, tmp_path, capsys):
    text, _ = held
    call_command('load_version', write(tmp_path, spec()), write=True)
    first = text.versions.get(consolidation='as_published').pk
    capsys.readouterr()
    call_command('load_version', write(tmp_path, spec()), write=True)
    assert 'unchanged' in capsys.readouterr().out
    reread = spec(articles=[{'label': 'المادة الأولى', 'number': '1', 'page': 930, 'body': 'أمس، مقروءا على الصفحة'}])
    call_command('load_version', write(tmp_path, reread), write=True)
    v = text.versions.get(consolidation='as_published')
    assert v.pk == first and list(v.articles.values_list('eid', 'body')) == [('art_1', 'أمس، مقروءا على الصفحة')]
    assert 'art_1: reworded' in capsys.readouterr().out


@pytest.mark.parametrize('change, error', [
    ({'text': '/ma/dahir/9-99-999'}, '/ma/dahir/9-99-999: no such text'),
    ({'issue': {'edition': 'general_ar', 'number': 1}}, "{'edition': 'general_ar', 'number': 1}: no such issue, or no file for it"),
    ({'articles': []}, '/ma/dahir/1-84-177: no article'),
    ({'consolidation': 'guessed'}, '/ma/dahir/1-84-177: no such kind of version, guessed'),
], ids=['text', 'issue', 'articles', 'kind'])
def test_a_file_that_names_nothing_held_is_refused(held, tmp_path, change, error):
    with pytest.raises(CommandError) as e:
        call_command('load_version', write(tmp_path, spec(**change)), write=True)
    assert str(e.value) == error


def named(tmp_path, **more):
    """A text known by a name, consolidated from a registered official copy, which the site does not hold yet."""
    Document.objects.create(source='adala', kind='text', sha256='6' * 64, path='sources/adala/court_fees.pdf',
                            mime='application/pdf', bytes=1, language='ar', fetched_at=timezone.now())
    return write(tmp_path, {**spec(text='/ma/code/court-fees', consolidation='checked', valid_from='2008-01-01',
                                   valid_to=None, document='sources/adala/court_fees.pdf',
                                   create={'type': 'decree', 'title': 'الملحق I بالمرسوم رقم 2.58.1151',
                                           'title_fr': 'Annexe I au décret n° 2-58-1151'}), **more})


def test_a_text_held_by_name_is_created_with_its_version_only_when_asked(tmp_path, capsys):
    path = named(tmp_path)
    call_command('load_version', path)
    out = capsys.readouterr().out
    assert 'a new text (decree)' in out and 'new (not written: --write)' in out
    assert not Text.objects.filter(akn_uri='/akn/ma/act/code/court-fees').exists()
    call_command('load_version', path, write=True)
    text = Text.objects.get(akn_uri='/akn/ma/act/code/court-fees')
    assert (text.type, text.title_ar, text.title_fr, text.status) == \
        ('decree', 'الملحق I بالمرسوم رقم 2.58.1151', 'Annexe I au décret n° 2-58-1151', 'in_force')
    v = text.versions.get()
    assert (v.consolidation, v.valid_from, v.valid_to, v.source_document.path) == \
        ('checked', date(2008, 1, 1), None, 'sources/adala/court_fees.pdf')
    assert text.latest_version().pk == v.pk and v.articles.count() == 2
    capsys.readouterr()
    call_command('load_version', path, write=True)
    assert 'unchanged' in capsys.readouterr().out and Text.objects.filter(akn_uri=text.akn_uri).count() == 1
    # The file keeps the head of the text it made: the issue that printed it, given later, is put in; the articles stay.
    issue = Issue.objects.create(edition='general_ar', number=3730, suffix='bis', date=date(1984, 4, 27),
                                 document=Document.objects.create(source='sgg_bo', kind='bo_issue', sha256='7' * 64,
                                                                  path='issues/bo_ar/BO_3730-bis_ar.pdf', bytes=1,
                                                                  mime='application/pdf', language='ar',
                                                                  fetched_at=timezone.now()))
    first = list(v.articles.values_list('pk', flat=True))
    head = yaml.safe_load(open(path, encoding='utf-8'))
    head['create']['published'] = {'edition': 'general_ar', 'number': 3730, 'suffix': 'bis', 'page': 520}
    call_command('load_version', write(tmp_path, head), write=True)
    text.refresh_from_db()
    assert (text.first_published_in_id, text.first_published_page) == (issue.pk, 520)
    assert list(v.articles.values_list('pk', flat=True)) == first
    assert 'its head as the file says' in capsys.readouterr().out


@pytest.mark.parametrize('change, error', [
    ({'create': {'type': 'decree'}}, '/ma/code/court-fees: a text to create needs a type and a title'),
    ({'create': {'type': 'annex', 'title': 'ملحق'}}, '/ma/code/court-fees: a text to create needs a type and a title'),
    ({'document': 'sources/adala/none.pdf'}, 'sources/adala/none.pdf: no such document (register it first)'),
], ids=['title', 'type', 'document'])
def test_a_text_to_create_needs_its_type_title_and_file(tmp_path, change, error):
    with pytest.raises(CommandError) as e:
        call_command('load_version', named(tmp_path, **change), write=True)
    assert str(e.value) == error
    assert not Text.objects.filter(akn_uri='/akn/ma/act/code/court-fees').exists()


def test_the_repositorys_version_files_are_whole():
    """Each file names its text, its issue and its day, and each article its number and words; no anchor twice."""
    files = sorted(VERSIONS.glob('*.yaml'))
    assert files
    for f in files:
        for doc in yaml.safe_load_all(f.read_text(encoding='utf-8')):
            source = doc['issue']['number'] if 'issue' in doc else doc['document']
            assert doc['text'].startswith('/ma/') and source and date.fromisoformat(str(doc['valid_from']))
            numbers = [str(a['number']) for a in doc['articles']]
            assert len(numbers) == len(set(numbers)) and all(a['body'].strip() for a in doc['articles']), f.name
