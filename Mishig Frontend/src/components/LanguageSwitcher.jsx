import { languages } from '../i18n.js';
export default function LanguageSwitcher({ language, onChange, t }) {
  return <fieldset className="language-switcher">
    <legend>{t('language')}</legend>
    <div className="language-options">
      {languages.map(({code,label}) => <button type="button" key={code} lang={code} aria-pressed={language === code} onClick={() => onChange(code)}>{label}</button>)}
    </div>
  </fieldset>;
}
