"""/notes/: notes sent to one reader by a link (services/pages.py says what an address leads to). GET and HEAD only.

Unlisted: no menu, sitemap or robots.txt names them, and every answer, a 404 and a 405 included, says noindex. A page
and a download are never kept on the way (no-store), so each opening reaches the server and is written in the log
(services/visits.py; a HEAD is answered and not written); what a page loads is kept an hour and not written. A
download is sent as an attachment under the name it has in the note. An address that leads nowhere is the site's
ordinary 404."""
from functools import wraps
from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from django.views.defaults import page_not_found

from apps.notes.services import pages, visits


def _unlisted(view):
    @wraps(view)
    def answer(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        response['X-Robots-Tag'] = 'noindex, nofollow'
        response.setdefault('Cache-Control', 'no-store')
        return response
    return answer


@_unlisted
@require_safe
def note(request, slug: str, name: str = ''):
    found = pages.find(slug, name)
    if found is None:
        return page_not_found(request, Http404())
    download = found.kind == pages.FILE
    response = FileResponse(open(found.path, 'rb'), content_type=found.content_type, as_attachment=download,
                            filename=PurePosixPath(found.name).name)
    if not download:
        del response['Content-Disposition']         # FileResponse names whatever it sends; only a download needs it
    if found.kind == pages.ASSET:
        response['Cache-Control'] = 'public, max-age=3600'
    elif request.method == 'GET':
        visits.record(request, slug, found.kind, found.name)
    return response
