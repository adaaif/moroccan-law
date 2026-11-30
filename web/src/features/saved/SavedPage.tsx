import { lazy, Suspense, type ComponentType } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { AR, longDate, paragraphs } from '@/features/corpus/format';
import { forgetArticle, useFamilies, useSaved, type SavedFamily } from '@/shared/services/saved';
import { usePageTitle } from '@/shared/services/title';
import { Button, EmptyState, Page } from '@/shared/components/ui';
import { EmptyArt } from '@/shared/components/EmptyArt';
import { dayIn } from '@/shared/services/today';
import '@/shared/locales/pages';

/** What the parts in the slot list here: each part's `saved.tsx` (topics/kit/part.ts), the cases a tool of theirs kept
 *  on this device, loaded once the device keeps some. Found by a glob of its own: this page never reads a descriptor.
 *  Each is given the cases its part kept (their `kind` is the part's folder name) and those kept before a case said its
 *  part; a part whose list is then empty is not drawn. */
const SECTIONS = Object.entries(import.meta.glob<{ default: ComponentType<{ families: SavedFamily[] }> }>('../../parts/*/saved.tsx'))
  .map(([file, load]) => ({ name: file.split('/')[3], Section: lazy(load) }));
const theirs = (families: SavedFamily[], name: string) => families.filter((f) => !f.kind || f.kind === name);

/** /saved, «محفوظاتي»: the articles kept on this device, whole, readable without a connection (row 14), and the cases
 *  a part's tool kept here, each opening that tool on it. A case kept by a part not in the slot is not listed. */
export default function SavedPage() {
  const { t, i18n } = useTranslation();
  usePageTitle([t('pages:saved.title')]);
  const saved = useSaved();
  const kept = useFamilies();
  const families = SECTIONS.length ? kept : [];
  return (
    <Page width="reading" className="gap-6">
      <header className="flex flex-col gap-2">
        <h1 className="m-0 font-law text-h1 font-semibold">{t('pages:saved.title')}</h1>
        <p className="m-0 max-w-[60ch] text-ink-soft">{t('pages:saved.lead')}</p>
      </header>
      {saved.length ? (
        <ol className="m-0 flex list-none flex-col gap-4 p-0">
          {saved.map((s) => (
            <li key={s.path} className="rounded-control border border-rule bg-sheet px-5 py-5 sm:px-7">
              <p {...AR} className="m-0 text-meta text-ink-soft">
                <Link to={s.textPath} className="text-ink-soft no-underline hover:text-stamp">{s.text}</Link>
              </p>
              <h2 {...AR} className="m-0 mt-1 font-law text-h2 font-semibold">
                <Link to={s.path} className="text-ink no-underline hover:text-stamp">{s.label}</Link>
              </h2>
              {s.source ? <p className="m-0 mt-1 text-meta text-ink-soft">{s.source}</p> : null}
              <details className="mt-3">
                <summary className="flex min-h-11 cursor-pointer items-center text-body font-medium text-stamp">{t('pages:saved.read')}</summary>
                <div {...AR} className="mt-2 max-w-[70ch] font-law text-law leading-[1.85]">
                  {paragraphs(s.body.replace(/\*\*/g, '')).map((p, i) => <p key={i} className="m-0 mt-2 first:mt-0">{p}</p>)}
                </div>
              </details>
              <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-meta text-ink-soft">
                <span>{t('pages:saved.on', { date: longDate(dayIn(new Date(s.savedAt)), i18n.language) })}</span>
                <button type="button" onClick={() => void forgetArticle(s.path)} className="h-11 text-stamp hover:text-stamp-deep">
                  {t('pages:saved.forget')}
                </button>
              </div>
            </li>
          ))}
        </ol>
      ) : families.length ? null : (
        <EmptyState art={<EmptyArt kind="saved" />} title={t('pages:saved.empty')} lead={t('pages:saved.howTo')}>
          <Button variant="primary" to="/codes">{t('pages:saved.first')}</Button>
        </EmptyState>
      )}
      {SECTIONS.map(({ name, Section }) => {
        const own = theirs(families, name);
        return own.length ? <Suspense key={name} fallback={null}><Section families={own} /></Suspense> : null;
      })}
    </Page>
  );
}
