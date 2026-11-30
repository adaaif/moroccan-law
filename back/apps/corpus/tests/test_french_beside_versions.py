"""An article's French beside the version shown (the accident dahir's two versions, 29 Nov 2026): the French the 1984
Bulletin printed stands beside the 1984 version as it is, and beside the version law 70.24 made in 2026 it is marked
older wherever that law changed the article; an article no law changed keeps it as it is."""
from datetime import date

import pytest

from apps.consolidation.models import Change
from apps.corpus.api.views.answer import fr_article, text_payload
from apps.corpus.models import Article, Consolidation, Text, Version
from apps.translations.models import FrenchArticle, FrenchText

pytestmark = pytest.mark.django_db


@pytest.fixture
def dahir():
    text = Text.objects.create(akn_uri='/akn/ma/act/dahir/1-84-177', type='dahir', number='1-84-177', title_ar='ظهير شريف')
    for valid_from, valid_to, kind, words in ((date(1984, 12, 1), date(2026, 1, 28), Consolidation.AS_PUBLISHED, 'كما صدر'),
                                              (date(2026, 1, 29), None, Consolidation.ADALA, 'كما غيره القانون')):
        v = Version.objects.create(text=text, language='ar', valid_from=valid_from, valid_to=valid_to, consolidation=kind)
        Article.objects.bulk_create([
            Article(version=v, order=1, label='المادة الخامسة', number='5', eid='art_5', body=f'المادة 5 {words}'),
            Article(version=v, order=2, label='المادة الثانية عشرة', number='12', eid='art_12', body='المادة 12')])
    FrenchText.objects.create(text_uri=text.akn_uri, type='dahir', number='1-84-177', title='Dahir portant loi n° 1-84-177',
                              issue_number=3753, issue_date=date(1984, 10, 3), document_sha='0' * 64, pages='388-394')
    FrenchArticle.objects.bulk_create([
        FrenchArticle(text_uri=text.akn_uri, order=1, label='Article 5', number='5', body='L’indemnisation de 1984'),
        FrenchArticle(text_uri=text.akn_uri, order=2, label='Article 12', number='12', body='Lorsque le montant global')])
    Change.objects.create(text_uri=text.akn_uri, number='5', verb='modified', source=Change.Source.READING, by_kind='law',
                          by_number='70-24', issue=7478, page=842, published_on=date(2026, 1, 29),
                          effective_on=date(2026, 1, 29), state=Change.State.CONFIRMED)
    return text


def french(payload):
    return {a['number']: (a['body'], a['french']['older']) for a in payload['articles']}


def test_the_1984_french_stands_beside_the_1984_version_and_is_older_beside_2026(dahir):
    assert french(text_payload(dahir, on=date(2025, 12, 31))) == {'5': ('المادة 5 كما صدر', False), '12': ('المادة 12', False)}
    assert french(text_payload(dahir)) == {'5': ('المادة 5 كما غيره القانون', True), '12': ('المادة 12', False)}


def test_a_change_the_version_shown_does_not_hold_yet_does_not_make_its_french_older():
    a = FrenchArticle(label='Article 5', number='5', body='…')
    later = [{'on': date(2027, 2, 1), 'effective_on': date(2027, 2, 1)}]
    assert fr_article(a, later, date(2011, 10, 26), shown=date(2026, 1, 29))['older'] is False
    assert fr_article(a, later, date(2011, 10, 26), shown=date(2027, 2, 1))['older'] is True
    assert fr_article(a, later, date(2011, 10, 26))['older'] is True          # no version named: any later change counts
