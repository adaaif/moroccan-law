"""Who opened a note, in the admin: the log's rows, newest first, read only (services/visits.py writes them). The city
and the network operator are read from each row's address as the list is shown (corpus/services/operators.py: DB-IP's
databases on the disk, no query), never kept."""
from django.contrib import admin

from apps.corpus.services import operators
from apps.notes.models import Visit
from config.admin import ReadOnly

AGENT_SHOWN = 60


@admin.register(Visit)
class VisitAdmin(ReadOnly):
    list_display = ('at', 'note', 'kind', 'name', 'ip', 'country', 'city', 'operator', 'ref', 'browser')
    list_filter = ('note', 'kind', 'country', 'ref')
    date_hierarchy = 'at'
    search_fields = ('ip', 'agent')
    search_help_text = 'An address (IP), whole or in part, or a word of the browser\'s User-Agent.'
    ordering = ('-at', '-pk')

    @admin.display(description='city (DB-IP)')
    def city(self, obj):
        return operators.city(obj.ip) if obj.ip else ''

    @admin.display(description='operator (DB-IP)')
    def operator(self, obj):
        return operators.operator_name(obj.ip) if obj.ip else ''

    @admin.display(description='browser', ordering='agent')
    def browser(self, obj):
        return obj.agent if len(obj.agent) <= AGENT_SHOWN else obj.agent[:AGENT_SHOWN - 1] + '…'
