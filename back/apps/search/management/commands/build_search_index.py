"""Rebuild the search index from the corpus (all texts, or the texts first published in the given issues, or the texts
named by their address with --text, after their words were mended: `build_search_index --text /ma/dahir/1-84-177`)."""
from django.core.management.base import BaseCommand, CommandError

from apps.corpus.models import Text
from apps.corpus.services.addresses import split_path
from apps.search.services.index import rebuild
from apps.sources.models import Issue


class Command(BaseCommand):
    help = 'Rebuild the search index.'

    def add_arguments(self, parser):
        parser.add_argument('issues', nargs='*', help='issue keys (7533, 7465-bis); none = every text')
        parser.add_argument('--text', action='append', default=[], help='a text by its address (/ma/loi/70-24); repeat it')

    def handle(self, *args, issues, text=(), **opts):
        texts = None
        if text:
            uris = [split_path(t.strip('/'))[0] for t in text]
            texts = list(Text.objects.filter(akn_uri__in=uris))
            if missing := sorted(set(uris) - {t.akn_uri for t in texts}):
                raise CommandError(f'no such text: {missing}')
        elif issues:
            keys = [Issue.parse_key(k) for k in issues]
            texts = [t for n, s in keys for t in Text.objects.filter(first_published_in__number=n,
                                                                     first_published_in__suffix=s)]
        rebuild(texts, log=self.stdout.write)
