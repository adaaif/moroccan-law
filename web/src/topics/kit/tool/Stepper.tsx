import { useKitT } from '../api';
import { noteUse } from '../use';

/** A count to set with two 44 px buttons, its number read out as it changes; `step` moves it by more than one, and
 *  `format` says it with its unit («6 سنين»). One counter for the site and the phone app (23 Nov 2026): it reads
 *  «− 2 +» left to right in Arabic too, as a figure reads, and each button is named for a screen reader with what it
 *  counts («زيد واحد: الأبناء»). `bare` draws the counter alone, its label heard and not shown, for a row that already
 *  names who is counted. */
export default function Stepper({ label, value, min = 0, max = 20, step = 1, format, onChange, note, faded, bare = false }: {
  label: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  format?: (v: number) => string;
  onChange: (v: number) => void;
  note?: string;
  faded?: boolean;
  bare?: boolean;
}) {
  const { t, i18n } = useKitT();
  // Inside the button's name the label is in a sentence: French lowers its capital («Un de plus : les fils»), never an
  // acronym's («CNSS»).
  const name = i18n.language === 'fr' && !/^.[A-Z]/.test(label) ? label.charAt(0).toLowerCase() + label.slice(1) : label;
  const by = (way: 'more' | 'less') => (step === 1 ? t(`tool.${way}`, { name }) : t(`tool.${way}By`, { name, n: step }));
  const counter = (
    // Alone, it stands at the start of the line, where the reading begins (the right in Arabic).
    <span dir="ltr" className={`flex shrink-0 items-center gap-1 ${bare ? 'self-start' : ''}`} role="group" aria-label={label}>
      <button type="button" aria-label={by('less')} disabled={value <= min} onClick={() => { noteUse('answered'); onChange(Math.max(min, value - step)); }}
              className="size-11 rounded-full border border-rule text-lead disabled:opacity-40 hover:border-stamp">−</button>
      {/* A count said with its unit («6 سنين») keeps the reading order of its own words inside the left-to-right counter. */}
      <output dir="auto" aria-live="polite" style={{ minWidth: 32 }} className="px-1 text-center text-lead font-semibold tabular-nums">{format ? format(value) : value}</output>
      <button type="button" aria-label={by('more')} disabled={value >= max} onClick={() => { noteUse('answered'); onChange(Math.min(max, value + step)); }}
              className="size-11 rounded-full border border-rule text-lead disabled:opacity-40 hover:border-stamp">+</button>
    </span>
  );
  if (bare) return counter;
  return (
    <div className={`flex min-h-14 items-center gap-3 border-t border-rule py-2 first:border-t-0 ${faded ? 'opacity-60' : ''}`}>
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="text-body">{label}</span>
        {note ? <span className="text-meta text-ink-soft">{note}</span> : null}
      </span>
      {counter}
    </div>
  );
}
