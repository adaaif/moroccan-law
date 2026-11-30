"""The site's side of the phone app «الإرث المغربي» (its id on both stores: APP_PACKAGE), the inheritance calculator of
the Family Code on a phone (the review «Inheritance, in the pocket», 18 Nov 2026: AP17, AP18, AP20, AP21, AP32). Three
files the app or the phone reads, and the addresses /app offers; none reads anything of who asks.

- The update file (GET /app/irth.json), which the app reads at most once a day: the oldest engine whose results are
  still trusted (APP_ENGINE_MIN, against the `ENGINE` the calculator and the app carry), the day from which a law
  applies that older apps do not know (APP_LAW_CHANGED, else the day the watch on the calculator's law found it moved,
  or null), and the last Bulletin issue the site has read: the
  number «قرينا الجريدة الرسمية حتى العدد …» says on every law's page, from the same ledger
  (apps/sources/services/coverage.py), kept in the process as that line's is.
- Android's App Links file (/.well-known/assetlinks.json) and Apple's Universal Links file
  (/.well-known/apple-app-site-association): with them a phone that has the app opens a family shared as the
  calculator's own address («…/tools/inheritance#<code>») in the app. Each is None, and answers 404, until the app's id
  and its own setting are set.
- `links()`: where /app and the calculator's line send a reader, carried with what is open (/api/auth/register/ and the
  pages' flags).

The calculator's page is a part of the site's web build (web/src/parts/README.md), shown where PARTS names `irth`;
the app and these files do not depend on it."""
from django.conf import settings
from django.utils import timezone

from apps.sources.models import Issue
from apps.sources.services import coverage

# The law the app counts by, as its address names it (/ma/loi/70-03).
LAW = '70-03'
CALCULATOR = '/topics/family/tools/inheritance'


def update_file() -> dict:
    """What the app reads once a day. `read_to` is the issue's number alone («7556-bis» is 7556), or null while the
    site has read none. `changed` is APP_LAW_CHANGED when it is set; else the day the watch on the law of the part `irth`
    found it moved after the day the calculator follows it to (apps/topics/services/parts.py), or null."""
    from apps.topics.services import parts

    latest = coverage.ledger()['latest']
    watched = (parts.law(PART) or {}).get('changed')
    return {
        'engine': {'min': settings.APP_ENGINE_MIN},
        'law': {'code': LAW, 'read_to': Issue.parse_key(latest['key'])[0] if latest else None,
                'changed': settings.APP_LAW_CHANGED or (watched and watched['on']) or None},
        'at': timezone.localdate().isoformat(),
    }


def asset_links() -> list | None:
    """Android's statement that the app may open the site's links (Digital Asset Links); which addresses it opens is
    the app's own manifest's to say."""
    if not (settings.APP_PACKAGE and settings.APP_ANDROID_SHA256):
        return None
    return [{'relation': ['delegate_permission/common.handle_all_urls'],
             'target': {'namespace': 'android_app', 'package_name': settings.APP_PACKAGE,
                        'sha256_cert_fingerprints': settings.APP_ANDROID_SHA256}}]


def site_association() -> dict | None:
    """Apple's list of the addresses the app opens: the calculator, a family after its «#» as the site shares it, and
    the common families under it. The readings' page (…/choices) stays the site's: the app links to it, and it would
    come back into the app."""
    if not (settings.APP_PACKAGE and settings.APP_IOS_TEAM_ID):
        return None
    return {'applinks': {'details': [{
        'appIDs': [f'{settings.APP_IOS_TEAM_ID}.{settings.APP_PACKAGE}'],
        'components': [
            {'/': f'{CALCULATOR}/choices', 'exclude': True, 'comment': 'the readings, a page of the site'},
            {'/': CALCULATOR, '#': 'v*', 'comment': 'a family shared, its code after «#»'},
            {'/': CALCULATOR, 'comment': 'the calculator'},
            {'/': f'{CALCULATOR}/*', 'comment': 'a common family by its own address'},
        ],
    }]}}


# The part that brings the calculator's page to the site (web/src/parts/README.md): its door is given only where PARTS
# names it.
PART = 'irth'


def links() -> dict:
    """The app's addresses that are set: the testers' group, the two stores, the App Store's number for Safari's
    banner, and the site's calculator, which /app links to, while PARTS names the part that brings it. Nothing set,
    nothing said."""
    found = {'testers': settings.APP_TESTERS_URL, 'play': settings.APP_PLAY_URL, 'ios': settings.APP_IOS_URL,
             'ios_id': settings.APP_IOS_ID, 'calculator': CALCULATOR if PART in settings.PARTS else ''}
    return {key: value for key, value in found.items() if value}
