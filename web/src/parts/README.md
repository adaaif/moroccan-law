# The slot for parts

A part is a folder of screens and logic kept outside this repository and built into the site at deploy. This folder
is its slot: in this repository it holds only this file, and the site builds, runs and passes its checks with it empty.
A topic's door that needs a part is then never shown.

## How a part plugs in

- **Its folder.** `web/src/parts/<name>/`, named as the part is. Git ignores everything in this folder but this file.
  In development it can be a link to the part's own folder; a deploy writes a copy of it at a fixed commit.
- **Its descriptor.** `part.ts` (or `part.tsx`) at the top of the folder, whose default export is a `Part`
  (`web/src/topics/kit/part.ts`): its tools' pages by topic and tool, the addresses under a tool's page, the small
  drawing a topic shows among its instruments, the addresses the prerender writes, and the addresses where the phone
  app may be offered. `web/src/topics/slot.ts` finds every descriptor when the site is built, and
  `web/src/topics/registry.ts` adds what it brings. Only the topics' pages read it.
- **Its section of «محفوظاتي».** `saved.tsx` beside the descriptor, if the part keeps cases on the device (the
  `families` store of `web/src/shared/services/saved.ts`): /saved finds it by its name and loads it when the device
  keeps some.
- **Its imports.** A part imports the site's modules by `@/…` (`@/shared/components/ui`, `@/topics/kit/parts`), never
  by a relative path out of its folder, and it brings no packages of its own: it uses the site's.
- **Its pages load apart.** Each tool's page is a lazy import, so the first load does not grow; the descriptor itself
  stays small.
- **Its classes.** `vite.config.ts` names each part's folder to the stylesheet as a source (Tailwind skips what git
  ignores, and follows no link inside a source), and the 14 px floor of `npm run check:budget` holds in it too.
- **On the server.** A door in a topic's `hub.yaml` says `part: <name>`, and the server gives it only when its setting
  `PARTS` (comma-separated names, empty by default) names the part: on the topic's page, in search, in a journey's
  links, in the link pictures and in the sitemap. Without the door the tool's page answers «not found». The slot and
  `PARTS` go together: a deploy (`deploy/deploy.sh`) stops when they differ.

## What a part stands on: `law.json`

A part that computes with the law names the law it computes with, so the site can tell it when the Bulletin changes it.
The file is `law.json` at the top of the part's folder, beside its descriptor:

```json
{"asOf": "2026-01-29", "addresses": ["/ma/dahir/1-84-177/art_5", "/ma/loi/70-24/annex", "/ma/decret/2-84-744"]}
```

- **`addresses`**: every address the part's figures, rules and words stand on, as the site writes them: an article
  (`/ma/<kind>/<number>/art_<n>`, or a text's `…/annex` or `…/preamble`), or a whole text (`/ma/<kind>/<number>`), which
  stands for every one of its articles. At least one.
- **`asOf`**: the day (`YYYY-MM-DD`) through which the part follows the law: every text the Bulletin printed up to that
  day, and every change in effect by then, is in it. When the part follows a newer text, its day moves forward.
- **Made by the part, from its own list**: the part's logic already names these addresses; the file is that list
  written out and kept in the folder at the commit the deploy copies, never a second list kept by hand.
- **On the server.** The deploy (`deploy/deploy.sh`) checks the file's shape before anything moves, copies it to the
  server's `PARTS_LAW_DIR` (empty: `CORPUS_DIR/parts`) as `<name>.law.json`, removes the file of a part no longer
  deployed, and runs `manage.py watch_parts`, which runs again after each fetch of the Bulletin (`deploy/fetch.sh`). The
  watch finds what moved that law after `asOf`: a change to one of the addresses (or to one of its texts as a whole)
  published or taking effect after that day, a later text that applies or corrects one of the texts; and, for the
  letter only, a change to another article of the same texts. It keeps what it found in `watch.json` beside the
  parts' files and writes to the people who run the site once for each thing (`PARTS_LETTER_TO`). A part without the
  file is not watched.
- **What the part's screens are told.** In the topic's answer (`/api/topics/<slug>/`, `module.tools` or
  `module.events`), the part's door carries `law`: `{"asOf": "2026-01-29", "changed": null}`, or once the law moved
  `{"asOf": …, "changed": {"on": "2027-02-10", "by": "/ma/loi/12-27"}}`: `on` is the first day after `asOf` one of its
  addresses changed (the day the change takes effect when that is after `asOf`, else the day it was printed), `by` the
  address of the text that changed it, or null when the site does not hold that text. `law` is null when the server
  holds no file for the part. While `changed` is set the screens say that the law moved on that day; it goes away by
  itself when the part's new `asOf` passes it.

## A link in development, a copy at deploy

In development the part's folder is best a link to the part's own checkout: an edit there shows at once in
`npm run dev`. `vite.config.ts` keeps a linked file's path as it is written (`preserveSymlinks`), so the part's
packages (react…) are the site's, found from here; without it the build looks for them beside the part's real folder
and fails. TypeScript reads the linked files by the paths under this folder as they are. A deploy writes a copy of the
part at the commit its lock names, and builds from it.
