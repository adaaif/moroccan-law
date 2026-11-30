"""Who opened a note (apps.notes): a row for each page of a note opened and each of its files downloaded, never for
what a page loads (its style, its pictures), a HEAD request or an address that leads nowhere.

Unlike the site's counts (apps.analytics, which keep no address and no visitor), a note is sent to one reader, and its
log is how the sender knows it arrived and was read: the row keeps the address it came from, Cloudflare's country, the
browser, the page that linked to it, the browser's languages and the mark of the link sent (`?r=`). Rows are kept
NOTES_KEEP_DAYS days (services/visits.py deletes the older ones once a day). /privacy says so."""
from django.db import models
from django.utils import timezone


class Visit(models.Model):
    class Kind(models.TextChoices):
        PAGE = 'page', 'a page opened'
        FILE = 'file', 'a file downloaded'

    at = models.DateTimeField(default=timezone.now)
    note = models.CharField(max_length=60, help_text="The note's folder (its slug).")
    kind = models.CharField(max_length=4, choices=Kind.choices)
    name = models.CharField(max_length=200, help_text="«ar» or «fr» for a page, the file's path inside the note.")
    ip = models.GenericIPAddressField(null=True, blank=True,
                                      help_text='The address nginx saw the request come from (Cloudflare\'s view).')
    country = models.CharField(max_length=2, blank=True, default='', db_default='',
                               help_text="Cloudflare's CF-IPCountry (XX unknown, T1 Tor), else empty.")
    agent = models.CharField(max_length=300, blank=True, default='', db_default='', help_text='The User-Agent, cut.')
    referer = models.CharField(max_length=300, blank=True, default='', db_default='', help_text='The Referer, cut.')
    language = models.CharField(max_length=60, blank=True, default='', db_default='',
                                help_text='The Accept-Language, cut.')
    ref = models.CharField(max_length=40, blank=True, default='', db_default='',
                           help_text='The link\'s own mark, ?r=…, given to each recipient.')

    class Meta:
        db_table = 'notes_visit'
        indexes = [models.Index(fields=['at'], name='notes_visit_at_idx')]

    def __str__(self):
        return f'{self.note} {self.kind} {self.name} at {self.at:%Y-%m-%d %H:%M}'
