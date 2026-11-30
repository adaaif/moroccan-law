"""The watch on the law each installed part stands on (apps/topics/services/parts.py; web/src/parts/README.md,
«law.json»), run after each fetch of the Bulletin (deploy/fetch.sh) and at each deploy:

    watch_parts             # what moved each part's law after its asOf: watch.json written, one letter for what is new
    watch_parts --dry-run   # the same found and the letter composed, printed; nothing written, nothing sent

Safe to run again: a change a letter told is never told twice. With no part installed (PARTS empty), or none with a
law.json on the server, it reads, writes and sends nothing."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.topics.services import parts


class Command(BaseCommand):
    help = ("Find what the Bulletin changed in the law each installed part stands on, and tell the people who run the "
            "site once.")

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='print what was found and the letter; write nothing and send nothing')

    def handle(self, *args, dry_run=False, **opts):
        if not settings.PARTS:
            self.stdout.write('no part is installed (PARTS is empty): nothing watched')
            return
        try:
            report = parts.run(dry_run=dry_run)
        except parts.Unreadable as e:
            raise CommandError(str(e)) from e
        for name in report['missing']:
            self.stdout.write(f'{name}: no {name}.law.json in {parts.folder()}: not watched')
        for name, p in report['parts'].items():
            changed = p['changed']
            said = f"changed on {changed['on']} by {changed['by'] or 'a text the site does not hold'}" if changed \
                else 'unchanged for its door'
            self.stdout.write(f"{name}: following the law to {p['asOf']}; {len(p['found'])} found, "
                              f"{len(p['new'])} not told yet; {said}")
        if report['letter'] is None:
            self.stdout.write('nothing new: no letter')
        elif report['letter'] == 'dry run':
            self.stdout.write(f"the letter, not sent:\n\n{report['subject']}\n\n{report['body']}")
        elif report['letter'] == 'no address':
            self.stdout.write('PARTS_LETTER_TO is empty: no letter sent; what is new stays to be told')
        elif report['letter'] == 'sent':
            to = settings.PARTS_LETTER_TO
            self.stdout.write(f"«{report['subject']}» sent to {len(to)} address{'es' if len(to) > 1 else ''}")
        else:
            raise CommandError('the letter was not sent: the log says why; what is new stays to be told')
        if report['parts'] and not dry_run:
            self.stdout.write(f'written: {parts.folder() / parts.STATE}')
