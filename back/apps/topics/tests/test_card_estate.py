"""The inheritance calculator's link picture (HR28 of «Inheritance, the one», 23 Nov 2026): the estate cut into five
bands inside the arch, as the phone app's icon draws it, and the line «نصيب كل وارث، بمادته» under its name. Only this
card changes."""
import io
from itertools import pairwise

import pytest
from PIL import Image, ImageColor

from apps.topics.services import cards, kit

pytestmark = pytest.mark.django_db


@pytest.fixture
def drafts(settings, tmp_path):
    settings.CORPUS_DIR = tmp_path
    settings.SHOW_DRAFTS = True
    settings.PARTS = ('irth',)          # the calculator is a part's, installed here (test_parts.py has it absent)
    kit.load.cache_clear()
    yield
    kit.load.cache_clear()


def test_the_calculator_says_its_line_and_no_other_card_changes(drafts):
    c = cards.content('family', 'tools/inheritance')
    assert c['lead'] == 'نصيب كل وارث، بمادته' and c['estate'] is True
    assert c['name'] == 'حاسبة الإرث' and c['doors'] == ['الأسرة']
    # The topic's own card, another tool's and a journey's are what they were: no estate, their own lines.
    for other in (cards.content('family'), cards.content('family', 'tools/dates'), cards.content('work', 'journeys/dismissed')):
        assert other is not None and 'estate' not in other


@pytest.mark.needs('fribidi')
def test_the_card_cuts_the_estate_in_the_arch_in_the_icons_colours(drafts, api):
    r = api.get('/api/topics/family/card/', {'item': 'tools/inheritance'})
    assert r.status_code == 200 and r['Content-Type'] == 'image/png'
    img = Image.open(io.BytesIO(b''.join(r.streaming_content))).convert('RGB')
    assert img.size == (1200, 630)
    # Across the arch's shaft, near the card's foot, left to right: each band at its middle, in the icon's colour.
    left, k = 72, 6.4
    for (x, colour), (nxt, _) in pairwise(cards.BANDS):
        lo, hi = max(x, 25), min(nxt, 75)                  # the shaft stands between the icon's jambs, 25 and 75
        middle = round(left + ((lo + hi) / 2 - 22) * k)
        assert img.getpixel((middle, 560)) == ImageColor.getrgb(colour), (x, colour)
    # Outside the arch, the paper.
    assert img.getpixel((40, 560)) == ImageColor.getrgb(cards.PAPER)
    # The topic's card keeps its pale arch: no band of the estate where the calculator's are.
    topic = Image.open(io.BytesIO(b''.join(api.get('/api/topics/family/card/').streaming_content))).convert('RGB')
    assert topic.getpixel((125, 560)) != ImageColor.getrgb('#c2417a')
