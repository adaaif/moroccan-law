"""The note's log (apps.notes): one row a page opened or a file downloaded, written while the answer is made.

The address is the last one nginx appended to X-Forwarded-For: nginx takes it from Cloudflare's CF-Connecting-IP, and
only for a request that reached it through the tunnel on 127.0.0.1 (deploy/nginx.conf, `set_real_ip_from`), so a
visitor cannot write it; what a visitor put in X-Forwarded-For comes before it and is never read. It is the address
the public API's limits count (apps/opendata/throttles.py, NUM_PROXIES 1) and the gate's tries (apps/gate), here kept
whole, never folded to a network. Without nginx (development, the tests) it is REMOTE_ADDR. One that does not parse is
kept as unknown.

Old rows go in one DELETE, at most once a day: the first write of each of Morocco's days takes a key in the default
cache (`cache.add`, which one worker wins) and deletes the rows older than NOTES_KEEP_DAYS. A cache emptied in between
only means one more DELETE.

Writing the log never stops a page: a failure is logged with its trace and the reader gets the page all the same."""
import ipaddress
import logging
import re
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.notes.models import Visit

log = logging.getLogger(__name__)

COUNTRY = re.compile(r'[A-Z][A-Z0-9]')         # Cloudflare's two letters, XX for unknown, T1 for Tor
REF = re.compile(r'[A-Za-z0-9_-]{1,40}')
AGENT_MOST, REFERER_MOST, LANGUAGE_MOST = 300, 300, 60


def client(request) -> str | None:
    """The reader's address as nginx resolved it, whole; None when there is none that parses."""
    meta = request.META
    written = meta.get('HTTP_X_FORWARDED_FOR', '').split(',')[-1].strip() or meta.get('REMOTE_ADDR', '')
    try:
        return str(ipaddress.ip_address(written.strip()))
    except ValueError:
        return None


def _header(request, name: str, most: int) -> str:
    return request.META.get(name, '').replace('\x00', '')[:most]


def _prune(now) -> None:
    """The rows past NOTES_KEEP_DAYS, deleted once a day."""
    if cache.add(f'notes:pruned:{timezone.localdate(now).isoformat()}', 1, 2 * 86400):
        Visit.objects.filter(at__lt=now - timedelta(days=settings.NOTES_KEEP_DAYS)).delete()


def record(request, note: str, kind: str, name: str) -> None:
    """A row for a page opened or a file downloaded (`kind`: Visit.Kind)."""
    country = request.META.get('HTTP_CF_IPCOUNTRY', '').strip().upper()
    ref = request.GET.get('r', '')
    now = timezone.now()
    try:
        Visit.objects.create(at=now, note=note, kind=kind, name=name, ip=client(request),
                             country=country if COUNTRY.fullmatch(country) else '',
                             agent=_header(request, 'HTTP_USER_AGENT', AGENT_MOST),
                             referer=_header(request, 'HTTP_REFERER', REFERER_MOST),
                             language=_header(request, 'HTTP_ACCEPT_LANGUAGE', LANGUAGE_MOST),
                             ref=ref if REF.fullmatch(ref) else '')
        _prune(now)
    except Exception:       # the log is the sender's, the page the reader's: a failure here never reaches them
        log.exception('a visit to note %s was not written', note)
