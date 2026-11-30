import i18n from '@/shared/locales/i18n';
import ar from './phone.ar.json';
import fr from './phone.fr.json';

/** The words of /app, in both languages: they load with the page, never with the first load. Use them as
 *  useTranslation('phone'). */
export const NS = 'phone';
if (!i18n.hasResourceBundle('ar', NS)) {
  i18n.addResourceBundle('ar', NS, ar);
  i18n.addResourceBundle('fr', NS, fr);
}
