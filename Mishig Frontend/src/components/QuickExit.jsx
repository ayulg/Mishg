import { quickExit } from '../utils/quickExit.js';
export default function QuickExit({ t }) {
  return <button type="button" className="exit-button" onClick={quickExit}>
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 17l5-5-5-5M15 12H3M13 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/></svg>
    {t('quickExit')}
  </button>;
}
