"""/privacy says what the notes' log keeps and for how long, in both languages, from the setting the log is pruned by
(apps/notes/services/visits.py): a change to one without the other fails here."""
import json
import re

import pytest
from django.conf import settings

LOCALES = settings.BASE_DIR.parent / 'web' / 'src' / 'features' / 'discussion' / 'locales'

pytestmark = pytest.mark.skipif(not LOCALES.is_dir(), reason='the web is not beside the back')


@pytest.mark.parametrize('lang', ['ar', 'fr'])
def test_the_privacy_page_says_a_note_logs_each_opening_for_its_days(lang):
    said = json.loads((LOCALES / f'{lang}.json').read_text(encoding='utf-8'))['privacy']['acts']['read']['items']['web']['d']
    assert '/notes/' in said and 'IP' in said
    assert re.search(rf'(?<![\d.,]){settings.NOTES_KEEP_DAYS}(?![\d.,])', said)
