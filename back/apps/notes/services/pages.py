"""Where a note's address leads (apps.notes): a page of the note, a file its pages load, a file a reader downloads, or
nothing.

A note is a folder, `<NOTES_ROOT>/<slug>/`, written by hand and sent to one reader by a link:

    ar.html, fr.html     one whole HTML document per language; either may be missing
    style.css, img/…     what the pages load (an asset)
    files/…              what a reader downloads (a file)

`/notes/<slug>` (or `/notes/<slug>/`) is the Arabic page, else the French one; `/notes/<slug>/ar` and `…/fr` name the
language. Any other `/notes/<slug>/<path>` is the file at that path, only if it really lies inside the note's folder:
no part of the path may be empty or start with a dot («..», a dotfile, a hidden folder), the path is joined and
normalised inside the folder (config.inside), and a symlink must lead to a file inside it too. A page is never a file:
an `.html` is reached by its language alone. Nothing is listed and nothing is kept between requests, so a note is
answered as soon as its folder is written and gone as soon as it is removed."""
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from config.inside import inside

SLUG = re.compile(r'[a-z0-9-]{1,60}')
LANGUAGES = ('ar', 'fr')
DOWNLOADS = 'files/'
NAME_MOST = 200                 # the longest path inside a note (Visit.name's column)
PAGE = 'page'
FILE = 'file'                   # a download: logged, never kept on the way, sent as an attachment
ASSET = 'asset'                 # what a page loads: kept an hour, not logged
# The standard library's own table, never the machine's /etc/mime.types: every server says the same type.
_TYPES = mimetypes.MimeTypes()


@dataclass(frozen=True)
class Found:
    path: Path
    kind: str                   # PAGE, FILE or ASSET
    name: str                   # 'ar' or 'fr' for a page, the path inside the note for the others
    content_type: str


def _content_type(name: str) -> str:
    kind = _TYPES.guess_type(name, strict=False)[0] or 'application/octet-stream'
    return f'{kind}; charset=utf-8' if kind.startswith('text/') else kind


def _inside(folder: Path, name: str) -> Path | None:
    """The file at `name` inside `folder`, a symlink's target included, or None."""
    joined = inside(folder, name)
    if joined is None:
        return None
    try:
        real, base = joined.resolve(strict=True), folder.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):     # missing, a loop of symlinks, a NUL
        return None
    return real if real.is_relative_to(base) and real.is_file() else None


def _page(folder: Path, language: str) -> Found | None:
    path = _inside(folder, f'{language}.html')
    return Found(path, PAGE, language, 'text/html; charset=utf-8') if path else None


def find(slug: str, name: str = '') -> Found | None:
    """What `/notes/<slug>/<name>` answers with; None for a 404."""
    if not SLUG.fullmatch(slug):
        return None
    folder = Path(settings.NOTES_ROOT) / slug
    if not name:
        return next((found for language in LANGUAGES if (found := _page(folder, language))), None)
    if name in LANGUAGES:
        return _page(folder, name)
    parts = name.split('/')
    if len(name) > NAME_MOST or any(not part or part.startswith('.') for part in parts) \
            or name.lower().endswith(('.html', '.htm')):
        return None
    path = _inside(folder, name)
    if path is None:
        return None
    return Found(path, FILE if name.startswith(DOWNLOADS) else ASSET, name, _content_type(name))
