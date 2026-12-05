import {useState} from 'react';
import {AI_DEMO} from '../utils/services.js';
export function Mark({name}) {
 const paths={shield:<><path d="M12 2 21 6v6c0 5-4 8-9 10-5-2-9-5-9-10V6z"/><path d="m8 12 3 3 5-6"/></>,lock:<><rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/></>,heart:<path d="M12 20 4 12C-2 5 7 0 12 7c5-7 14-2 8 5z"/>,scale:<><path d="M12 3v18M5 21h14M3 7h18M6 7l-4 8h8L6 7Zm12 0-4 8h8l-4-8Z"/></>,chat:<><rect x="3" y="6" width="18" height="14" rx="4"/><path d="M12 3v3M7 12h1m8 0h1M9 16h6"/></>,arrow:<path d="M4 12h15m-6-6 6 6-6 6"/>};
 return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{paths[name]||paths.shield}</svg>;
}
export function About({t,navigate}){return <section className="ms-info panel"><button className="back-button" onClick={()=>navigate('home')}>{t('backHome')}</button><h1 id="page-title">{t('msAbout')}</h1><p>{t('msAboutText')}</p><p>{t('controlNote')}</p><p>{t('privacyNote')}</p><button className="chat-button" onClick={()=>navigate('home')}>{t('msExplore')}</button></section>}
export function Faq({t,navigate}){return <section className="ms-info panel"><button className="back-button" onClick={()=>navigate('home')}>{t('backHome')}</button><h1 id="page-title">{t('msFaq')}</h1>{[['msFaqLevels','msLevelsAnswer'],['msFaqSupport','msChooseService'],['msFaqPrivacy','msPrivacyAnswer']].map(([q,a])=><details key={q}><summary>{t(q)}</summary><p>{t(a)}</p></details>)}<button className="chat-button" onClick={()=>navigate('chat')}>{t('askMishig')}</button></section>}
export function Professionals({t,navigate}) {
 const roles = [
  ['heart','msPsychologist','msPsychologistDetail','msCounsellingAction','psychology'],
  ['shield','msCaseOfficer','msCaseOfficerDetail','msOfficerAction','psychology'],
  ['scale','msLegalPartner','msLegalPartnerDetail','msLegalAction','l2']
 ];
 return <section className="ms-professionals">
  <button type="button" className="back-button" onClick={()=>navigate('home')}>{t('backHome')}</button>
  <h1 id="page-title">{t('msProfessionals')}</h1>
  <p className="ms-pro-intro">{t('msProfessionalsIntro')}</p>
  <p className="notice">{t('msProfessionalsNotice')}</p>
  <div className="ms-pro-grid">{roles.map(([icon,title,detail,action,route],i)=><article className={`ms-service ms-tone-${i+1}`} key={title}>
   <span className="ms-icon"><Mark name={icon}/></span><h2>{t(title)}</h2><p>{t(detail)}</p>
   <button type="button" className="ms-service-action" onClick={()=>navigate(route)}>{t(action)}<Mark name="arrow"/></button>
  </article>)}</div>
  <p className="ms-pro-intro">{t('msChooseService')}</p>
  <button type="button" className="ms-emergency" onClick={()=>navigate('emergency')}>{t('emergency')}</button>
 </section>;
}
export default function Home({t,navigate}){
 const [topic,setTopic]=useState(null);
 const cards=[['lock','msL1Title','msL1Detail','msL1Action'],['heart','msL2Title','msL2Detail','msL2Action'],['scale','msL3Title','msL3Detail','msL3Action']];
 return <div className="ms-home">
  <section className="ms-hero">
   <div className="ms-hero-copy"><h1 id="page-title"><span>{t('msVoice')}</span><span>{t('msChoices')}</span><span>{t('msNext')}</span></h1><p>{t('msIntro')}</p><div className="ms-actions"><a className="ms-primary" href="#service-options" onClick={e=>{e.preventDefault();document.getElementById('service-options')?.focus();document.getElementById('service-options')?.scrollIntoView({block:'start'});}}>{t('msExplore')}<Mark name="arrow"/></a><button className="ms-secondary" onClick={()=>navigate('about')}>{t('msDiscover')}</button><button type="button" className="ms-secondary" onClick={()=>navigate('psychology')}><Mark name="heart"/>{t('msCounsellingAction')}</button></div><p><small>{t('msNoLoginPsych')}</small></p></div>
   <div className="ms-art" aria-hidden="true"><img src={`${import.meta.env.BASE_URL}mishig-hero.webp`} alt="" width="705" height="297"/></div>
  </section>
  <div className="ms-service-layout">
   <section id="service-options" className="ms-services" tabIndex={-1} aria-label={t('choose')}>
    <h2 className="ms-service-heading">{t('choose')}</h2><div className="ms-card-grid">{cards.map(([icon,title,detail,action],i)=><article className={`ms-service ms-tone-${i+1}`} key={title}><div className="ms-card-top"><span className="ms-icon"><Mark name={icon}/></span><span className="ms-chip">{t('levelLabel')} {i+1}</span></div><h3>{t(title)}</h3><p>{t(detail)}</p><small>{t(i===1?'msSupportAccess':`level${i+1}Access`)}</small><button className="ms-service-action" onClick={()=>navigate(i===1?'professionals':`l${i+1}`)}>{t(action)}<Mark name="arrow"/></button></article>)}</div>
    <div className="ms-bottom"><p><Mark name="shield"/>{t('controlNote')}</p><button className="ms-emergency" onClick={()=>navigate('emergency')}>{t('emergency')} <Mark name="arrow"/></button><button type="button" className="ms-secondary ms-pro-link" onClick={()=>navigate('professionals')}><Mark name="heart"/>{t('msMeetProfessionals')}</button></div>
   </section>
   <aside className="ms-assistant" aria-label={t('askMishig')}><div className="ms-assistant-head"><Mark name="chat"/><div><strong>{t('msAssistant')}</strong><small>{t(AI_DEMO?'msDemoGuidance':'msGuidance')}</small></div></div><div className="ms-assistant-body"><p>{t('msGreeting')}</p><div className="ms-questions">{[['msFaqLevels','msLevelsAnswer'],['msFaqSupport','msChooseService'],['msFaqPrivacy','msPrivacyAnswer']].map(([q,a])=><button key={q} type="button" aria-pressed={topic===a} onClick={()=>setTopic(a)}>{t(q)}</button>)}</div>{topic&&<p className="ms-answer" role="status">{t(topic)}</p>}<button className="ms-primary" onClick={()=>navigate('chat')}>{t('msOpenAssistant')} <Mark name="arrow"/></button></div></aside>
  </div>
 </div>;
}
