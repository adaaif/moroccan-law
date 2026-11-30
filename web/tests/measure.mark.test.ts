import { test } from 'node:test';
import assert from 'node:assert/strict';
import { APP_MARK, unmarked } from '../src/shared/analytics/mark.ts';

// The phone app's mark on the links it opens (18 Nov 2026, AP18 of the review «Inheritance, in the pocket»): the address
// bar loses it and nothing else, a family's code after «#» least of all; an address without it is left alone.

test('the app’s mark is taken off the address, and only the mark', () => {
  const site = 'https://3adala.com';
  const cases: [string, string | null][] = [
    [`${site}/ma/loi/70-03/art_342?ref=${APP_MARK}`, `${site}/ma/loi/70-03/art_342`],
    [`${site}/topics/family/tools/inheritance?ref=${APP_MARK}#v2~m~w1~s2~d1~mo~e80000000`,
      `${site}/topics/family/tools/inheritance#v2~m~w1~s2~d1~mo~e80000000`],
    [`${site}/topics/family/journeys/heirs?d=2026-11-01&ref=${APP_MARK}`, `${site}/topics/family/journeys/heirs?d=2026-11-01`],
    [`${site}/bo/general_ar/2371?ref=${APP_MARK}&p=819`, `${site}/bo/general_ar/2371?p=819`],
    [`${site}/ma/loi/70-03/art_342`, null],
    [`${site}/ma/loi/70-03/art_342?ref=whatsapp`, null],
    [`${site}/topics/family/tools/inheritance#ref=${APP_MARK}`, null],                 // after «#» it is the page's own
  ];
  for (const [href, want] of cases) assert.equal(unmarked(href), want, href);
});
