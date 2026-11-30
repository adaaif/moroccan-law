"""DB-IP's free databases (CC BY 4.0, NOTICE), monthly, no account, read by apps/corpus/services/operators.py: «IP to
ASN Lite», the network operator of an address for the day of reading's READING_OPERATOR_CEILING, and on ask «IP to City
Lite» (about 130 MB), the city of an address for the notes' log. The newest month that answers is written to GEOIP_DIR
under its fixed name (dbip-asn-lite.mmdb, dbip-city-lite.mmdb), the month's file kept beside it.

    fetch_geoip [--city]"""
import gzip
import shutil
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.corpus.services.operators import ASN, CITY
from apps.sources.services import fetch

URL = 'https://download.db-ip.com/free/dbip-{kind}-lite-{month}.mmdb.gz'


class Command(BaseCommand):
    help = ("Fetch DB-IP's free ASN database (CC BY 4.0) for the day of reading's ceiling per network operator; with "
            "--city, its city database too, for the notes' log.")

    def add_arguments(self, parser):
        parser.add_argument('--city', action='store_true', help="Also fetch «IP to City Lite», for the notes' log.")

    def handle(self, *args, city=False, **opts):
        try:
            name = fetch.agent()
        except fetch.Unnamed as exc:
            raise CommandError(str(exc)) from exc
        folder = Path(settings.GEOIP_DIR)
        folder.mkdir(parents=True, exist_ok=True)
        for kind, current in (('asn', ASN), *((('city', CITY),) if city else ())):
            self._fetch(folder, kind, current, name)

    def _fetch(self, folder: Path, kind: str, current: str, name: str) -> None:
        today = date.today()
        for month in (today.strftime('%Y-%m'), (today.replace(day=1) - timedelta(days=1)).strftime('%Y-%m')):
            url = URL.format(kind=kind, month=month)
            kept = folder / f'dbip-{kind}-lite-{month}.mmdb'
            try:
                if not kept.exists():
                    request = urllib.request.Request(url, headers={'User-Agent': name})
                    with urllib.request.urlopen(request, timeout=120) as answer, open(f'{kept}.tmp', 'wb') as out:
                        shutil.copyfileobj(gzip.GzipFile(fileobj=answer), out)
                    Path(f'{kept}.tmp').replace(kept)
            except OSError as e:
                self.stderr.write(f'{url}: {e}')
                continue
            shutil.copyfile(kept, f'{folder / current}.tmp')
            Path(f'{folder / current}.tmp').replace(folder / current)
            self.stdout.write(f'{kind}: {month}, {kept.stat().st_size // 2**20} MB')
            return
        raise CommandError(f'no {kind} database could be fetched')
