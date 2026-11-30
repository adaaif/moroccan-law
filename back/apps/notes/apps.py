from django.apps import AppConfig


class NotesConfig(AppConfig):
    """Notes sent to one reader by a link: whole pages and their files from a folder each (NOTES_ROOT), unlisted and
    never indexed, with a log of each opening and each download (models.Visit)."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notes'
