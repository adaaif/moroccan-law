"""What an address says of where it comes from, read locally from DB-IP's free databases (CC BY 4.0, NOTICE) in
GEOIP_DIR, where `fetch_geoip` writes them. Nothing is kept of the address here.

- Its network operator's number (ASN), for the day of reading's READING_OPERATOR_CEILING (apps/corpus/services/reading.py).
- Its operator's name and its city, for the notes' log alone (apps/notes: who opened a page sent by a link), read when
  the log is shown. The city database is fetched only on ask (`fetch_geoip --city`)."""
from pathlib import Path

from django.conf import settings

ASN = 'dbip-asn-lite.mmdb'
CITY = 'dbip-city-lite.mmdb'

_readers: dict = {}


def _reader(name: str):
    """The database, opened once a process; a missing one is looked for again (fetch_geoip may come after the start)."""
    if name not in _readers:
        path = Path(settings.GEOIP_DIR) / name
        if not path.exists():
            return None
        import maxminddb

        _readers[name] = maxminddb.open_database(str(path))
    return _readers[name]


def _found(name: str, ip: str) -> dict:
    """An address's record in one database; empty when the database is not there or says nothing of it."""
    reader = _reader(name)
    try:
        found = reader.get(ip) if reader else None
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def operator(ip: str) -> int | None:
    """The number (ASN) of the network operator an address belongs to, from DB-IP's database; None when unknown."""
    return _found(ASN, ip).get('autonomous_system_number')


def operator_name(ip: str) -> str:
    """The network operator's name as DB-IP writes it («Maroc Telecom», a ministry's own network); '' when unknown."""
    return _found(ASN, ip).get('autonomous_system_organization') or ''


def city(ip: str) -> str:
    """An address's city and its region, «Rabat, Rabat-Salé-Kénitra», from DB-IP's «IP to City Lite»; '' when unknown
    or when the database was never fetched. A city read from an address is where its operator hands it out, often the
    right city, never a street."""
    found = _found(CITY, ip)
    names = [((found.get('city') or {}).get('names') or {}).get('en'),
             *(((part or {}).get('names') or {}).get('en') for part in found.get('subdivisions') or [])]
    return ', '.join(dict.fromkeys(name for name in names if name))
