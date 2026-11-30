/** The mark the phone app «الإرث المغربي» puts on every link it opens (`?ref=irth-app`, 18 Nov 2026), so the
 *  measures can count how many readers it sends to the law. Pure, with no import
 *  (tests/measure.mark.test.ts), and in the first load: main.tsx takes the mark off the address before the app reads
 *  it, and the measures' engine reads it from the navigation's own address, which keeps it. */
export const APP_MARK = 'irth-app';

/** The address without the app's mark, or null when it carries none. A case's code after «#» stays as it is. */
export function unmarked(href: string): string | null {
  const url = new URL(href);
  if (url.searchParams.get('ref') !== APP_MARK) return null;
  url.searchParams.delete('ref');
  return url.href;
}
