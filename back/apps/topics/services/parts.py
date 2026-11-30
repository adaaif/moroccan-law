"""What each part installed with the site stands on, and the watch on that law (web/src/parts/README.md, «law.json»).

A part names the addresses its figures, rules and words stand on (articles, or whole texts) and the day through which it
follows the law (`asOf`). The deploy writes that file to PARTS_LAW_DIR as <name>.law.json. After each fetch of the
Bulletin, `run` (`manage.py watch_parts`) finds in the corpus what moved that law after that day:

- a change of the consolidation (an amendment, a repeal, words replaced) to one of its articles, or to one of its texts
  as a whole, published or taking effect after `asOf`; never a bill's proposal or a model's witness, as an article's
  history leaves them out;
- a text published after `asOf` that applies or corrects one of its texts (a decree «بتطبيق», a correction);
- and, for the letter only, a change after `asOf` to another article of one of its texts.

What it finds is kept in watch.json beside the parts' files, with what a letter already told, so a run made again
tells nothing twice. The topic's answer reads both files (`law`: no query, read again when a file changes) and gives a
part's door `law: {asOf, changed}`, so the part's screens can say that the law moved until the part follows it."""
import json
import logging
import os
import re
import tempfile
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.utils import timezone

log = logging.getLogger(__name__)

STATE = 'watch.json'
# An article (/ma/dahir/1-84-177/art_5, …/annex) or a whole text (/ma/decret/2-84-744, /ma/decision/1986/907-86).
ADDRESS = re.compile(r'/ma(?:/[\w.-]+){2,4}')
# What a text published later does to one of the texts watched (apps.corpus's Mention kinds).
AROUND = ('applies', 'corrects')


def folder() -> Path:
    return Path(settings.PARTS_LAW_DIR) if settings.PARTS_LAW_DIR else Path(settings.CORPUS_DIR) / 'parts'


def _read(path: Path):
    """A JSON file as it stands now, read once for each time it is written; None when it is not there or not JSON."""
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        return None
    return _parsed(str(path), stamp)


@lru_cache(maxsize=32)
def _parsed(path: str, stamp: int):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        log.warning('parts: %s could not be read as JSON', path)
        return None


def stands_on(name: str) -> dict | None:
    """A part's law.json as the server holds it, {asOf, addresses}; None when the server holds none for it, or one that
    does not say a day."""
    found = _read(folder() / f'{name}.law.json')
    if not isinstance(found, dict):
        return None
    try:
        as_of = date.fromisoformat(str(found.get('asOf'))).isoformat()
    except ValueError:
        log.warning('parts: %s.law.json says no day as asOf', name)
        return None
    addresses = [a for a in found.get('addresses') or [] if isinstance(a, str) and ADDRESS.fullmatch(a)]
    return {'asOf': as_of, 'addresses': list(dict.fromkeys(addresses))}


def law(name: str) -> dict | None:
    """What a part's door carries in the topic's answer: {asOf, changed}, where `changed` is None or the first day after
    asOf on which one of its addresses changed, with the address of the text that did it ({on, by}; `by` is None when the
    site does not hold that text). None for a part the server holds no law.json for. From the files alone: no query. A
    finding the part has caught up with (its asOf moved past it, or the address left its list) no longer counts."""
    own = stands_on(name)
    if own is None:
        return None
    found = (((_read(folder() / STATE) or {}).get('parts') or {}).get(name) or {}).get('found') or []
    return {'asOf': own['asOf'], 'changed': _changed(own, found)}


def _changed(own: dict, found: list[dict]) -> dict | None:
    """The first finding after asOf that reaches one of the part's addresses, as {on, by}; None when there is none."""
    watched = set(own['addresses'])
    hits = [f for f in found if str(f.get('day', '')) > own['asOf'] and watched & set(f.get('watched') or [])]
    first = min(hits, key=lambda f: (f['day'], f.get('by') or ''), default=None)
    return first and {'on': first['day'], 'by': first.get('by')}


def stamp() -> str:
    """When the files `law` reads for the installed parts were last written: part of a kept answer's key."""
    from apps.corpus.services import generation

    root = folder()
    return generation.files(root / STATE, *(root / f'{name}.law.json' for name in settings.PARTS))


def _targets(addresses: list[str]) -> dict[str, dict]:
    """{text's AKN URI: {'whole': the address when the whole text is watched, 'numbers': {article number: address}}}."""
    from apps.corpus.services.addresses import split_path

    out: dict[str, dict] = {}
    for a in addresses:
        uri, eid = split_path(a)
        t = out.setdefault(uri, {'whole': None, 'numbers': {}})
        if eid:
            t['numbers'][eid.removeprefix('art_')] = a
        else:
            t['whole'] = a
    return out


def _touched(target: dict, number: str) -> list[str]:
    """The watched addresses a change to `number` of the text reaches: the whole text when it is watched; every watched
    article when the change names none (the text as a whole: a table's bounds, a repeal); else that article."""
    out = [target['whole']] if target['whole'] else []
    if number:
        out += [target['numbers'][number]] if number in target['numbers'] else []
    else:
        out += list(target['numbers'].values())
    return out


def _address(uri: str, number: str) -> str:
    from apps.corpus.services.addresses import article_path, text_path

    if not number:
        return text_path(uri)
    return article_path(uri, number if number in ('annex', 'preamble') else f'art_{number}')


def _day(value) -> str | None:
    return value.isoformat() if value else None


def watch(own: dict[str, dict]) -> dict[str, list[dict]]:
    """{name: [what moved its law after its asOf]} for the parts given with their law.json ({name: {asOf, addresses}}),
    in five queries whatever the number of parts and addresses: the texts' changes as an article's history reads them
    (three), the later texts that apply or correct them, and those texts. Each finding: key (the same across a reload
    of the changes), kind ('change', 'applies', 'corrects'), address (what was changed or named), watched (the part's
    addresses it reaches; empty for another article of the same text), verb, by (the site's address of the text that did
    it, or None), by_name, by_title, issue, page, bo (the issue's page on the site), published, effective, day (the first
    day after asOf it counts from: the day it takes effect when that is after asOf, else the day it was published) and
    settled (False when the reading is unclear or a source disagrees)."""
    from django.db.models import Exists, F, OuterRef, Q

    from apps.consolidation.services import history
    from apps.corpus.models import Mention, Text, TextType
    from apps.corpus.services.addresses import text_path
    from apps.corpus.services.works.identity import fold

    targets = {name: _targets(o['addresses']) for name, o in own.items()}
    uris = sorted({uri for t in targets.values() for uri in t})
    if not uris:
        return {name: [] for name in own}
    table = history.changes_of(uris)
    earliest = min(o['asOf'] for o in own.values())
    later = Text.objects.filter(akn_uri=OuterRef('from_uri')).exclude(type=TextType.BILL).filter(
        Q(first_published_in__date__gt=earliest) | Q(first_published_in__isnull=True, signed_on__gt=earliest))
    mentions = list(Mention.objects.filter(kind__in=AROUND, to_uri__in=uris).exclude(from_uri=F('to_uri'))
                    .filter(Exists(later)).values('from_uri', 'kind', 'to_uri', 'to_number').order_by('from_uri', 'id'))
    texts = {t.akn_uri: t for t in Text.objects.filter(akn_uri__in={m['from_uri'] for m in mentions})
             .select_related('first_published_in')} if mentions else {}

    out: dict[str, list[dict]] = {}
    for name, o in own.items():
        as_of = date.fromisoformat(o['asOf'])
        found: dict[str, dict] = {}
        for uri, target in targets[name].items():
            for number, entries in table.get(uri, {}).items():
                for e in entries:
                    effective, published = e.get('effective_on'), e['on']
                    day = effective if effective and effective > as_of else published
                    if not day or day <= as_of:
                        continue
                    address = _address(uri, number)
                    by, issue = e['by'], e['issue']
                    key = f"{address}|{by['kind']}:{fold(by['number'])}:{issue['number'] or ''}"
                    found.setdefault(key, {
                        'key': key, 'kind': 'change', 'address': address, 'watched': _touched(target, number),
                        'verb': e['verb'], 'by': by['path'], 'by_name': f"{by['kind']} {by['number']}",
                        'by_title': by['title'], 'issue': _issue(issue['number'], issue['bis']), 'page': issue['page'],
                        'bo': issue['path'], 'published': _day(published), 'effective': _day(effective), 'day': day.isoformat(),
                        'settled': e.get('state') not in ('unclear', 'conflict')})
        for m in mentions:
            target, t = targets[name].get(m['to_uri']), texts.get(m['from_uri'])
            if target is None or t is None:
                continue
            issue = t.first_published_in
            day = issue.date if issue else t.signed_on
            if not day or day <= as_of:
                continue
            address = _address(m['to_uri'], m['to_number'])
            key = f"{address}|{m['kind']}:{t.akn_uri}"
            # A text that applies the law in general reaches the part only where it watches the whole text.
            watched = ([target['whole']] if target['whole'] else []) + (
                [target['numbers'][m['to_number']]] if m['to_number'] in target['numbers'] else [])
            found.setdefault(key, {
                'key': key, 'kind': m['kind'], 'address': address, 'watched': watched, 'verb': None,
                'by': text_path(t.akn_uri), 'by_name': f'{t.type} {t.number}'.strip(), 'by_title': t.title_ar,
                'issue': issue.key if issue else None, 'page': t.first_published_page,
                'bo': f'/bo/{issue.edition}/{issue.key}' if issue else None, 'published': _day(day), 'effective': None,
                'day': day.isoformat(), 'settled': True})
        out[name] = sorted(found.values(), key=lambda f: (f['day'], f['address'], f['key']))
    return out


def _issue(number, bis: bool) -> str | None:
    """An issue as it is cited and addressed: «7533», «7465-bis»."""
    return None if not number else f'{number}-bis' if bis else str(number)


class Unreadable(Exception):
    """watch.json is there but cannot be read: the run stops rather than forget what its letters told."""


def _state() -> dict:
    """watch.json as it stands, read afresh (the run writes it); {} before the first run."""
    path = folder() / STATE
    try:
        found = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Unreadable(f'{path} could not be read ({e}): move it aside to start the watch again') from e
    if not isinstance(found, dict):
        raise Unreadable(f'{path} holds no watch: move it aside to start the watch again')
    return found


def _write(state: dict) -> None:
    """watch.json replaced whole, so the server never reads half of it."""
    root = folder()
    root.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=root, prefix='.watch-', suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
        os.chmod(tmp, 0o644)
        os.replace(tmp, root / STATE)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def letter(new: dict[str, list[dict]], own: dict[str, dict]) -> tuple[str, str]:
    """The letter to the people who run the site (plain text, as the site's other letters to them): each part, then each
    thing found, with the article, the text that changed it, its Bulletin issue and page, and links."""
    site = settings.SITE_URL.rstrip('/')
    count = ', '.join(f'{name} ({len(found)})' for name, found in new.items() if found)
    lines = ['The Bulletin printed what follows after the day each part follows the law to (the asOf of its law.json).',
             'Until the part follows it and its asOf moves past these days, its door tells the part that the law moved.']
    for name, found in new.items():
        if not found:
            continue
        lines += ['', f"{name}, following the law to {own[name]['asOf']}:"]
        for f in found:
            what = {'change': f"{f['verb'] or 'changed'} by", 'applies': 'applied by', 'corrects': 'corrected by'}[f['kind']]
            where = f"BO {f['issue']}" if f['issue'] else 'no Bulletin issue recorded'
            if f['issue'] and f['page']:
                where += f", page {f['page']}"
            when = f"published {f['published']}" if f['published'] else 'no publication day recorded'
            if f['effective'] and f['effective'] != f['published']:
                when += f", in effect {f['effective']}"
            title = f" «{f['by_title'][:140]}»" if f['by_title'] else ''
            lines.append(f"- {f['address']}: {what} {f['by_name']}{title}; {where}; {when}")
            if not f['watched']:
                lines.append('  (an article of the same text the part does not name: for your reading, not its door)')
            elif not f['settled']:
                lines.append('  (the reading of this change is unclear or a source disagrees: check its page)')
            lines.append(f"  {site}{f['address']}")
            if f['by']:
                lines.append(f"  {site}{f['by']}")
            elif f['bo']:
                lines.append(f"  {site}{f['bo']}")
    return f'The law a part stands on moved: {count}', '\n'.join(lines) + '\n'


def run(dry_run: bool = False) -> dict:
    """The watch's run, after each fetch of the Bulletin: for each installed part with a law.json, what moved its law
    after its asOf; watch.json written with it; one letter to PARTS_LETTER_TO with what no letter told yet, its things
    then marked told. Nothing installed, or no part with a law.json: nothing read, written or sent. `dry_run`: found and
    composed, never written or sent.
    {'parts': {name: {'asOf', 'found', 'new', 'changed'}}, 'missing': [installed parts without a law.json],
     'letter': None | 'sent' | 'not sent' | 'no address' | 'dry run', 'subject', 'body'}."""
    held = {name: stands_on(name) for name in settings.PARTS}
    own = {name: o for name, o in held.items() if o is not None}
    missing = [name for name, o in held.items() if o is None]
    report = {'parts': {}, 'missing': missing, 'letter': None, 'subject': '', 'body': ''}
    if not own:
        return report
    found = watch(own)
    state = _state()
    kept = state.get('parts') if isinstance(state.get('parts'), dict) else {}
    told = {name: dict((kept.get(name) or {}).get('told') or {}) for name in own}
    new = {name: [f for f in found[name] if f['key'] not in told[name]] for name in own}
    if any(new.values()):
        report['subject'], report['body'] = letter(new, own)
        if dry_run:
            report['letter'] = 'dry run'
        elif not settings.PARTS_LETTER_TO:
            report['letter'] = 'no address'
        else:
            from apps.accounts.services import mail

            sent = mail.plain(settings.PARTS_LETTER_TO, report['subject'], report['body'])
            report['letter'] = 'sent' if sent else 'not sent'
            if sent:
                today = timezone.localdate().isoformat()
                for name, items in new.items():
                    told[name].update((f['key'], today) for f in items)
    for name, o in own.items():
        report['parts'][name] = {'asOf': o['asOf'], 'found': found[name], 'new': new[name],
                                 'changed': _changed(o, found[name])}
    if not dry_run:
        # A part not installed today keeps what was told of it: put back, it is not told again.
        _write({'at': timezone.now().isoformat(timespec='seconds'),
                'parts': {**kept, **{name: {'asOf': o['asOf'], 'found': found[name], 'told': told[name]}
                                     for name, o in own.items()}}})
    return report
