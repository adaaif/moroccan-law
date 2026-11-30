import type { ComponentType, LazyExoticComponent } from 'react';

/** A tool's page: loaded only on its page, so the first load stays at its budget. */
type ToolPage = LazyExoticComponent<ComponentType<{ slug: string }>>;

/**
 * A part: a folder of screens and logic kept outside this repository and built into the site at deploy, in the slot
 * web/src/parts/<name>/ (its README says how one plugs in). The site finds a part by its part.ts or part.tsx, whose
 * default export is this, and adds what it brings to the registry (topics/registry.ts). A part imports the site's
 * modules by `@/…`, never by a relative path out of its folder.
 *
 * A topic's door that needs a part says `part: <name>` in its hub.yaml, and the server gives that door only when its
 * setting PARTS names the part. With the slot empty nothing here is used: the site builds and runs without the part,
 * and shows none of its doors.
 *
 * Only the topics' pages read the descriptor (the registry, the instruments, the prerender): it holds the tools' lazy
 * pages, and a page that reached it from elsewhere would split the topics' shared code into more files the first load
 * names. So a part's section of «محفوظاتي» (/saved), listing the cases kept on the device in its `families` store, is a
 * file of its own beside it, `saved.tsx`, whose default export takes { families }: /saved loads it when the device
 * keeps some.
 */
export type Part = {
  /** The folder's name in the slot, the name PARTS gives the server and a door's `part:`. */
  name: string;
  /** Its tools' pages, by topic and tool («family» → «x»). */
  tools: Record<string, Record<string, ToolPage>>;
  /** The tools whose page also answers the addresses under its own («…/tools/<key>/<name>»), by topic. */
  under?: Record<string, string[]>;
  /** The small drawing a topic's page shows for one of these tools among its instruments, by topic and tool. Only a
   *  topic that draws instruments (INSTRUMENTS in the registry) shows one. */
  instruments?: Record<string, Record<string, ComponentType>>;
  /** Addresses under a tool's page that the deploy's prerender writes with heads of their own: files of the part (beside
   *  its part.ts) each holding a list of { slug, title: { ar }, lead: { ar } }, by topic and tool. Written only when the
   *  server gives the tool's door. */
  landings?: Record<string, Record<string, string[]>>;
  /** The addresses on which Safari may offer the phone app, once its App Store number is set (`app` in what is open). */
  app?: RegExp;
};
