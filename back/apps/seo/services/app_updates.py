"""What the phone app «الإرث المغربي» is told when it asks for an update of its script (AP20 of the review «Inheritance,
in the pocket», 18 Nov 2026): GET /api/app/updates/manifest, the Expo Updates protocol v1, self-hosted. Only Play builds
ask (the app's app.config.js), at each cold start.

The updates are files, never rows: a publish is an upload (the app's publish-ota.sh), a rollback another publish.
They lie under APP_UPDATES_ROOT as `<runtime>/<platform>/<update id>/` (services/app_manifest.py has a folder's
contents); nginx serves their files at /app/updates/ from the same folder, and Django never does. For the asking
runtime and platform the newest `createdAt` wins, and a phone already running it is told there is nothing new.

Every phone the app ships to carries the code-signing certificate, so an answer is always the publisher's signed bytes,
sent as they are: this server builds no manifest and holds no key. A folder without its update.json (update.json is
uploaded last) or without its signed answer is not an update yet, and is passed over. «No update» is a 204, which
needs no signature.

Nothing of the phone is read: the view takes the platform, the runtime, the update it runs and the protocol, and
leaves every other header (expo-updates' EAS-Client-ID among them) unread. Each request lists one small folder and
reads two or three small files; nothing is kept between requests, so a publish is seen at once."""
import re
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from apps.seo.services.app_manifest import kind_of, read_signed, read_update

PLATFORMS = ('android', 'ios')
# A runtime is the native side's fingerprint (40 hex digits) or a version; the pattern also keeps a header from
# walking the folder tree.
RUNTIME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')


class Refused(ValueError):
    """A request expo-updates would not make; `field` names the header, for the one error shape."""

    def __init__(self, field: str):
        super().__init__(field)
        self.field = field


@dataclass(frozen=True)
class Answer:
    """The signed part to send ('manifest' or 'directive', its body and its signature's header), or nothing new."""
    kind: str | None = None
    body: bytes = b''
    signature: str = ''


def _newest(runtime: str, platform: str) -> tuple[dict, str, bytes, str] | None:
    """The newest complete update in the runtime's folder for the platform: its update.json, its kind and its signed
    answer."""
    base = Path(settings.APP_UPDATES_ROOT) / runtime / platform
    if not base.is_dir():
        return None
    found = [(info, folder) for folder in base.iterdir() if folder.is_dir() and (info := read_update(folder))]
    for info, folder in sorted(found, key=lambda pair: pair[0]['createdAt'], reverse=True):
        kind = kind_of(info)
        signed = read_signed(folder, kind)
        if signed is not None:
            return info, kind, *signed
    return None


def answer(*, platform: str | None, runtime: str | None, protocol: str | None,
           current_update_id: str | None) -> Answer:
    """The whole decision for one request, from the four headers it is read by."""
    if protocol != '1':
        raise Refused('expo-protocol-version')
    if platform not in PLATFORMS:
        raise Refused('expo-platform')
    if not runtime or not RUNTIME.fullmatch(runtime):
        raise Refused('expo-runtime-version')
    newest = _newest(runtime, platform)
    if newest is None:
        return Answer()
    info, kind, body, signature = newest
    if kind == 'manifest' and (current_update_id or '').lower() == info['id'].lower():
        return Answer()
    return Answer(kind, body, signature)
