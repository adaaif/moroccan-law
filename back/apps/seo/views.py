"""robots.txt, the sitemaps and IndexNow's key (the search-engines review, 9 Nov 2026), security.txt, the three files the
phone app «الإرث المغربي» and the phones read (services/phone_app.py, 18 Nov 2026), and the app's update check
(services/app_updates.py). nginx sends these addresses here."""
import re
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.seo.services import app_updates, indexnow, phone_app
from config.inside import inside

# The crawlers that gather pages to train AI models are asked to keep away (C4 of the search-engines review: training no,
# answers yes). The answering ones (OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot) cite and
# link to the article, and stay under `*`. Google-Extended is Gemini's training, never Google Search. The site's own
# fetchers read the robots.txt of the sites they fetch from and obey it too (apps/sources/services/fetch.py).
TRAINING = ['GPTBot', 'ClaudeBot', 'CCBot', 'Google-Extended', 'Applebot-Extended', 'Meta-ExternalAgent', 'Bytespider']

# What no crawler reads (IX5): people's words, voices and pictures, which a law's page asks for while Google renders it
# (D9, 19 Oct 2026: a case someone wrote about must not follow them on Google); accounts, sign-in, the admin, the MCP;
# the measures' door (apps.analytics), where a crawler rendering a page is no reader and would only be dropped.
# The discussion's own pages are not here: nginx says noindex on them, which a crawler only sees on a page it may
# fetch (a blocked address can still show in results as a bare link, and on /people/ that is a name).
# The Bulletin's printed pages one by one (/pages/<issue>/<page>, 430,056 addresses): a picture and no words, noindex
# already, and every law's page links to dozens of them. On 16 and 17 Nov 2026 Applebot asked for 125,000 of them while
# Googlebot had not yet read one law: a crawler's visits go to the law, not to learn «noindex» 430,000 times.
CLOSED = ['/api/discussion/', '/api/explain/', '/api/media/', '/api/follows/', '/api/auth/', '/api/oauth/', '/admin/',
          '/gate/', '/oauth/', '/mcp', '/api/measure/', '/pages/']


def robots(request):
    site = settings.SITE_URL.rstrip('/')
    lines = ['# قانون · 3adala.com: the law is open to every search engine and every answering assistant (apps/seo/views.py).',
             'User-agent: *', 'Allow: /', *[f'Disallow: {p}' for p in CLOSED], '',
             '# Crawlers that train AI models.', *[f'User-agent: {name}' for name in TRAINING], 'Disallow: /', '',
             f'Sitemap: {site}/sitemap.xml', '']
    response = HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response


def _file(path: Path):
    if not path.is_file():
        raise Http404
    response = FileResponse(open(path, 'rb'), content_type='application/xml; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response


def sitemap_index(request):
    return _file(Path(settings.SITEMAPS_DIR) / 'sitemap.xml')


def sitemap(request, name):
    path = inside(Path(settings.SITEMAPS_DIR) / 'sitemaps', name) if re.fullmatch(r'[a-z]{1,20}-\d{1,5}\.xml', name) else None
    if path is None:
        raise Http404
    return _file(path)


def indexnow_key(request):
    return HttpResponse(indexnow.key(), content_type='text/plain; charset=utf-8')


def security_txt(request):
    """/.well-known/security.txt (RFC 9116): where to report a flaw without a public issue, CONTACT_EMAIL. Without an
    address there is no file. Expires is written at each request, at midnight UTC a day short of a year ahead (the RFC
    asks for less than a year), so it never lapses while the address stands."""
    if not settings.CONTACT_EMAIL:
        raise Http404
    site = settings.SITE_URL.rstrip('/')
    expires = (timezone.now() + timedelta(days=364)).replace(hour=0, minute=0, second=0, microsecond=0)
    lines = [f'Contact: mailto:{settings.CONTACT_EMAIL}', f'Expires: {expires:%Y-%m-%dT%H:%M:%SZ}',
             'Preferred-Languages: ar, fr, en', f'Canonical: {site}/.well-known/security.txt', '']
    response = HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=86400'
    return response


@require_safe
def phone_update(request):
    """GET /app/irth.json: what the app reads once a day (phone_app.update_file). The same for everyone and kept an hour
    by any cache on the way, whatever the gate or the drafts say; no cookie is read or set. Any origin may read it: the
    app's build for a browser asks from its own."""
    response = JsonResponse(phone_app.update_file())
    response['Cache-Control'] = 'public, max-age=3600'
    response['Access-Control-Allow-Origin'] = '*'
    return response


def _link_file(body):
    if body is None:
        raise Http404
    response = JsonResponse(body, safe=False)
    response['Cache-Control'] = 'public, max-age=3600'
    return response


@require_safe
def asset_links(request):
    """/.well-known/assetlinks.json: Android's App Links, once APP_PACKAGE and APP_ANDROID_SHA256 are set."""
    return _link_file(phone_app.asset_links())


@require_safe
def site_association(request):
    """/.well-known/apple-app-site-association: Apple's Universal Links, once APP_PACKAGE and APP_IOS_TEAM_ID are set.
    Apple reads it as JSON, with no redirect and no extension."""
    return _link_file(phone_app.site_association())


def _update_headers(response):
    response['expo-protocol-version'] = '1'
    response['expo-sfv-version'] = '0'
    # The answer depends on headers a shared cache does not key on (the runtime, the update the phone runs): kept by
    # nobody on the way, asked again at each start.
    response['Cache-Control'] = 'private, max-age=0'
    return response


@require_safe
def app_update_manifest(request):
    """GET /api/app/updates/manifest: expo-updates' question, «is there a newer script for my runtime?»
    (app_updates.answer). Read from four headers, and no other; answered with the publisher's signed part as a
    multipart/mixed body, a 204 when there is nothing new, a 400 in the one error shape when a header is wrong."""
    try:
        found = app_updates.answer(platform=request.headers.get('expo-platform'),
                                   runtime=request.headers.get('expo-runtime-version'),
                                   protocol=request.headers.get('expo-protocol-version'),
                                   current_update_id=request.headers.get('expo-current-update-id'))
    except app_updates.Refused as refused:
        return _update_headers(JsonResponse({'errors': [{'field': refused.field, 'code': 'invalid'}]}, status=400))
    if found.kind is None:
        return _update_headers(HttpResponse(status=204))
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\n'
            'content-type: application/json; charset=utf-8\r\n'
            f'content-disposition: form-data; name="{found.kind}"\r\n'
            f'expo-signature: {found.signature}\r\n'
            '\r\n').encode() + found.body + f'\r\n--{boundary}--\r\n'.encode()
    return _update_headers(HttpResponse(body, content_type=f'multipart/mixed; boundary={boundary}'))
