import type { Part } from './kit/part';

/** The parts in the slot (web/src/parts/<name>/part.ts or part.tsx), found when the site is built. An empty slot gives
 *  none, and the site is built without them. Each part's descriptor is small: its pages load only where they show. */
export const PARTS: Part[] = Object.values(import.meta.glob<Part>('../parts/*/part.{ts,tsx}', { eager: true, import: 'default' }));
