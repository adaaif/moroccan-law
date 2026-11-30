"""Who opened a note, as a plain table, newest first: `manage.py note_visits [slug] [--days N]`. Read only (manage.py's
READ_ONLY: it leaves the kept answers as they are). Each row's city and network operator are read from its address as
the table is printed (DB-IP's databases, corpus/services/operators.py); «-» where a database is missing or silent."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.corpus.services import operators
from apps.notes.models import Visit

COLUMNS = ('when', 'note', 'kind', 'name', 'ip', 'country', 'city', 'operator', 'ref', 'referer', 'agent')


class Command(BaseCommand):
    help = "Print a note's log, newest first: each page opened and each file downloaded."

    def add_arguments(self, parser):
        parser.add_argument('slug', nargs='?', help='One note (its folder\'s name); every note without it.')
        parser.add_argument('--days', type=int, help='Only the last N days.')

    def handle(self, *args, slug=None, days=None, **options):
        rows = Visit.objects.order_by('-at', '-pk')
        if slug:
            rows = rows.filter(note=slug)
        if days is not None:
            rows = rows.filter(at__gte=timezone.now() - timedelta(days=days))
        lines = [(f'{timezone.localtime(v.at):%Y-%m-%d %H:%M:%S}', v.note, v.kind, v.name, v.ip or '-',
                  v.country or '-', (operators.city(v.ip) if v.ip else '') or '-',
                  (operators.operator_name(v.ip) if v.ip else '') or '-', v.ref or '-', v.referer or '-',
                  v.agent or '-') for v in rows]
        if not lines:
            self.stdout.write('No visit.')
            return
        widths = [max(len(c), *(len(line[i]) for line in lines)) for i, c in enumerate(COLUMNS[:-1])]
        for line in (COLUMNS, *lines):        # the last column, the browser, unpadded: it is the long one
            self.stdout.write('  '.join([*(cell.ljust(w) for cell, w in zip(line[:-1], widths, strict=True)),
                                         line[-1]]))
        pages = sum(1 for line in lines if line[2] == Visit.Kind.PAGE)
        self.stdout.write(f'{pages} page(s) opened, {len(lines) - pages} file(s) downloaded.')
        self.stdout.write('City and operator: IP Geolocation by DB-IP (https://db-ip.com).')
