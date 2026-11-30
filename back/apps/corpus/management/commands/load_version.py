"""A text's version read by a person on the Bulletin's page images, from a file under apps/corpus/data/versions/: the
words of one version whole (its visas, its articles, its closing), for a version the site did not hold or held cut
wrong. Two uses so far: the accident-compensation dahir 1.84.177 as it stood from 1984 until law 70.24 rewrote it
(a reading of an earlier day returns it), and orders of the 1980s and 1990s whose articles the cut of their issue had
given to the text beside them.

    load_version apps/corpus/data/versions/dahir_1_84_177_1984.yaml            # what it would write
    load_version apps/corpus/data/versions/dahir_1_84_177_1984.yaml --write

A file holds one text per YAML document (`---`):

    text: /ma/dahir/1-84-177            # the text's address on the site
    language: ar
    consolidation: as_published         # as the Bulletin printed it
    valid_from: '1984-12-01'            # the day it took effect; `valid_to` the last day it stood, when known
    issue: {edition: general_ar, number: 3753}     # the issue whose pages were read (its file is the version's)
    pages: 930-936
    preamble: …                         # the visas, one a line
    closing: …                          # place, date and signatures
    articles:
      - {label: المادة الأولى, number: '1', page: 930, headings: [الباب الأول: أحكام عامة], body: …}
      - {label: جدول ملحق …, number: annex, page: 934, body: …}      # an annex keeps the address «annex»

The version with the same text, language, first day and kind is replaced, articles and all; any other version of the
text is left as it is. Running a file again changes nothing. The words a person put right in another version of the
text (apply_page_reading) are not applied to this one: it is read on its own pages.

A text the site does not hold yet is created at its address when the file says so (a text known by a name, not a
number, like the court-fee tariff that was annexed to decree 2.58.1151):

    create: {type: decree, title: …, title_fr: …, published: {edition: general_ar, number: 3730, suffix: bis, page: 520}}

(`published`: the issue and page where the text as it now stands was printed, which its references cite).

A version consolidated from an official copy names that copy instead of an issue: `document: sources/adala/…pdf` (a
file already registered, e.g. with fetch_adala --kept); its pages were read against the Bulletin's.
"""
from datetime import date
from pathlib import Path

import yaml
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.corpus.models import Article, Consolidation, Status, Text, TextType, Version
from apps.corpus.services.addresses import split_path
from apps.sources.models import Document, Issue


def _articles(spec: dict) -> list[dict]:
    """The file's articles with their anchors: «art_5», «art_5-bis», and «annex» for the annex."""
    out, seen = [], set()
    for order, a in enumerate(spec.get('articles') or [], 1):
        number = str(a['number'])
        eid = 'annex' if number == 'annex' else f'art_{number}'
        if eid in seen:
            raise CommandError(f'{spec["text"]}: {eid} twice')
        seen.add(eid)
        out.append({'order': order, 'label': a['label'], 'number': number, 'eid': eid, 'page': a.get('page'),
                    'heading_path': list(a.get('headings') or []), 'body': a['body'].strip()})
    if not out:
        raise CommandError(f'{spec["text"]}: no article')
    return out


def _source(spec: dict) -> int:
    """The file the version's words come from: the issue whose pages were read, or a registered official copy."""
    if spec.get('document'):
        doc = Document.objects.filter(path=spec['document']).first()
        if doc is None:
            raise CommandError(f'{spec["document"]}: no such document (register it first)')
        return doc.pk
    return _issue(spec['issue']).document_id


def _issue(key: dict) -> Issue:
    issue = Issue.objects.filter(edition=key['edition'], number=key['number'], suffix=key.get('suffix', '')).first()
    if issue is None or issue.document_id is None:
        raise CommandError(f'{key}: no such issue, or no file for it')
    return issue


class Command(BaseCommand):
    help = "Write a text's version, read on the Bulletin's page images, from a file under apps/corpus/data/versions/."

    def add_arguments(self, parser):
        parser.add_argument('file')
        parser.add_argument('--write', action='store_true', help='write it (without, say what would change)')

    def handle(self, *args, file, write=False, **opts):
        path = Path(file)
        if not path.is_file():
            raise CommandError(f'{file}: no such file.')
        for spec in yaml.safe_load_all(path.read_text(encoding='utf-8')):
            if spec:
                self.one(spec, write)

    def one(self, spec: dict, write: bool) -> None:
        uri, _ = split_path(spec['text'].strip('/'))
        text = Text.objects.filter(akn_uri=uri).first()
        create = spec.get('create') or {}
        if text is None and not create:
            raise CommandError(f'{spec["text"]}: no such text')
        if create and (create.get('type') not in TextType.values or not create.get('title')):
            raise CommandError(f'{spec["text"]}: a text to create needs a type and a title')
        consolidation = spec.get('consolidation', Consolidation.AS_PUBLISHED)
        if consolidation not in Consolidation.values:
            raise CommandError(f'{spec["text"]}: no such kind of version, {consolidation}')
        document_id = _source(spec)
        valid_from = date.fromisoformat(str(spec['valid_from']))
        valid_to = date.fromisoformat(str(spec['valid_to'])) if spec.get('valid_to') else None
        articles = _articles(spec)
        language = spec.get('language', 'ar')
        # The head of a text the file creates (its kind, titles, the issue that printed it) is the file's: kept as it says.
        head = {} if not create else {
            'type': create['type'], 'title_ar': create['title'], 'title_fr': create.get('title_fr', ''),
            'first_published_in': _issue(create['published']) if create.get('published') else None,
            'first_published_page': (create.get('published') or {}).get('page')}
        changed = text is not None and any(getattr(text, k) != v for k, v in head.items())
        if changed:
            self.stdout.write(f'{spec["text"]}: its head as the file says' + ('' if write else ' (not written: --write)'))
        version = None if text is None else Version.objects.filter(
            text=text, language=language, valid_from=valid_from, consolidation=consolidation).first()
        before = list(version.articles.order_by('order').values_list('eid', 'body')) if version else []
        after = [(a['eid'], a['body']) for a in articles]
        same = version is not None and before == after and version.preamble == (spec.get('preamble') or '').strip() \
            and version.closing == (spec.get('closing') or '').strip() and version.valid_to == valid_to
        what = 'unchanged' if same else ('replaced' if version else 'new')
        if text is None:
            self.stdout.write(f'{spec["text"]}: a new text ({create["type"]})')
        self.stdout.write(f'{spec["text"]} [{language}] {consolidation} from {valid_from}'
                          f'{f" to {valid_to}" if valid_to else ""}: {len(articles)} articles, {what}'
                          + ('' if write or same else ' (not written: --write)'))
        if version is not None and not same:
            old, new = dict(before), dict(after)
            for eid in [*new, *(e for e in old if e not in new)]:
                if old.get(eid) != new.get(eid):
                    self.stdout.write(f'  {eid}: ' + ('added' if eid not in old else 'gone' if eid not in new else 'reworded'))
        if (same and not changed) or not write:
            return
        with transaction.atomic():
            if text is None:
                text = Text.objects.create(akn_uri=uri, status=Status.IN_FORCE, **head)
            elif changed:
                Text.objects.filter(pk=text.pk).update(**head, updated_at=timezone.now())
            if same:
                return
            version, _ = Version.objects.update_or_create(
                text=text, language=language, valid_from=valid_from, consolidation=consolidation,
                defaults={'valid_to': valid_to, 'source_document_id': document_id,
                          'source_pages': str(spec.get('pages', ''))[:40],
                          'preamble': (spec.get('preamble') or '').strip(),
                          'closing': (spec.get('closing') or '').strip()})
            version.articles.all().delete()
            Article.objects.bulk_create([
                Article(version=version, order=a['order'], label=a['label'][:80], number=a['number'], eid=a['eid'],
                        heading_path=a['heading_path'], body=a['body'], printed_page=a['page']) for a in articles])
            Text.objects.filter(pk=text.pk).update(updated_at=timezone.now())
