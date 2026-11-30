import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { Page } from '@/shared/components/ui';
import { buttonClass } from '@/shared/components/buttons';
import { useRegistration } from '@/features/accounts/registration';
import { usePageTitle } from '@/shared/services/title';
import './locales/phone';
import './phone.css';

/**
 * /app, the page of the phone app «الإرث المغربي» (the review «Inheritance, in the pocket», 18 Nov 2026: AP18, AP23,
 * AP32). What the app is, in four plain sentences; who makes it and what it is not, said once; then where to get it,
 * as the server's settings have it (`app` in what is open, apps/seo/services/phone_app.py): the stores' pages once
 * there are any, else the testers' group with what Google keeps of it, else «قريبا» and nothing to tap. On a desk where
 * to get it stands beside the sentences. Its words, styles and code load with it, never with the first load.
 */
export default function PhoneAppPage() {
  const { t } = useTranslation('phone');
  usePageTitle([t('title')]);
  // The site's own calculator, which the app counts as, where the server shows it (`calculator` in what is open, only
  // while its PARTS names the part that brings it): else the sentence keeps its words and loses its link.
  const calculator = useRegistration().data?.app?.calculator ?? null;
  return (
    <Page width="reading" className="ph" aside={<Get />}>
      <header className="ph-head">
        <Icon label={t('icon')} />
        <div className="ph-name">
          <h1>{t('title')}</h1>
          <p>{t('lead')}</p>
        </div>
      </header>
      <ul className="ph-what">
        <li>{linked(t('what.count'), calculator)}</li>
        <li>{t('what.offline')}</li>
        <li>{t('what.share')}</li>
        <li>{t('what.free')}</li>
      </ul>
      <p className="ph-who">
        {t('who')} <Link to="/privacy#app" data-hit>{t('privacy')}</Link>
      </p>
    </Page>
  );
}

/** Where to get the app. Until the server has said what is set (a page the deploy or Django drew says it at once), the
 *  place is held, so nothing appears and moves. */
function Get() {
  const { t } = useTranslation('phone');
  const r = useRegistration();
  const app = r.data?.app;
  const stores = (['play', 'ios'] as const).filter((s) => app?.[s]);
  let body: ReactNode = null;
  if (!r.data) body = null;
  else if (stores.length) {
    body = (
      <div className="ph-stores">
        {stores.map((s) => (
          <a key={s} href={app![s]} target="_blank" rel="noopener noreferrer" className={buttonClass('primary', 'ph-go')}>{t(`store.${s}`)}</a>
        ))}
      </div>
    );
  } else if (app?.testers) {
    body = (
      <>
        <a href={app.testers} target="_blank" rel="noopener noreferrer" className={buttonClass('primary', 'ph-go')}>{t('testers.go')}</a>
        <p className="ph-where">{t('testers.where')}</p>
        <p className="ph-kept">{t('testers.kept')}</p>
      </>
    );
  } else body = <p className="ph-soon">{t('soon')}</p>;
  return (
    <section className="ph-get" aria-labelledby="ph-get" aria-busy={!r.data || undefined}>
      <h2 id="ph-get">{t('get')}</h2>
      {body}
    </section>
  );
}

/** A sentence with one link, its words between <calc> and </calc> in the locale; the words alone with no address. */
function linked(sentence: string, to: string | null): ReactNode {
  const [before, inside, after] = sentence.split(/<\/?calc>/);
  return inside === undefined ? sentence : to ? <>{before}<Link to={to}>{inside}</Link>{after}</> : `${before}${inside}${after}`;
}

/** The app's icon as the stores show it: the site's horseshoe arch on the violet, the estate divided inside it in the
 *  family's rose (AP24: no flag, no emblem, no scales). Its own colours, the same by day and night, as an icon is. */
function Icon({ label }: { label: string }) {
  return (
    <svg className="ph-icon" viewBox="0 0 100 100" role="img" aria-label={label}>
      <defs>
        <clipPath id="ph-tile"><rect width="100" height="100" rx="23" /></clipPath>
        <clipPath id="ph-arch"><path d="M25 90V50.61A28 28 0 1 1 75 50.61V90Z" /></clipPath>
      </defs>
      <g clipPath="url(#ph-tile)">
        <rect width="100" height="100" fill="#5B3A9E" />
        {/* The app's icon as the app's own icon script draws it: five bands across the arch's head. */}
        <g transform="translate(12.5 12.5) scale(0.75)">
          <g clipPath="url(#ph-arch)">
            <rect x="22" y="8" width="13.65" height="84" fill="#C2417A" />
            <rect x="35.6" y="8" width="11.95" height="84" fill="#E39DBB" />
            <rect x="47.5" y="8" width="11.25" height="84" fill="#F4F2EE" />
            <rect x="58.7" y="8" width="8.85" height="84" fill="#7B2D56" />
            <rect x="67.5" y="8" width="10.5" height="84" fill="#F2CFDE" />
          </g>
        </g>
      </g>
    </svg>
  );
}
