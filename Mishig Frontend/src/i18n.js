import fixedText from '../shared/fixed_text.json';
export const languages = [
  { code: 'am', label: 'አማርኛ' },
  { code: 'en', label: 'English' },
  { code: 'om', label: 'Afaan Oromoo' },
];
export const defaultLanguage = 'en';
export function translate(language, key) {
  return fixedText[language]?.[key] ?? fixedText.en[key] ?? key;
}
