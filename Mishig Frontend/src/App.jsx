import {useEffect,useRef,useState} from 'react';
import {defaultLanguage,translate} from './i18n.js';
import QuickExit from './components/QuickExit.jsx';
import Cover from './pages/Cover.jsx';
import Home,{About,Faq,Mark,Professionals} from './pages/Home.jsx';
import PsychologicalSupport from './pages/PsychologicalSupport.jsx';
import L1Record from './pages/L1Record.jsx';
import L2Support from './pages/L2Support.jsx';
import L3Complaint from './pages/L3Complaint.jsx';
import Chatbot from './pages/Chatbot.jsx';
import SupportNeeds from './pages/SupportNeeds.jsx';
import Emergency from './pages/Emergency.jsx';
import {quickExit} from './utils/quickExit.js';
import {DEMO,AI_DEMO} from './utils/services.js';
import homepageText from '../shared/homepage_text.json';
import './App.css';
import './responsive-update.css';
import './homepage.css';
const pages={home:Home,about:About,faq:Faq,professionals:Professionals,psychology:PsychologicalSupport,l1:L1Record,l2:L2Support,l3:L3Complaint,chat:Chatbot,emergency:Emergency,needs:SupportNeeds};
export default function App(){
 const [language,setLanguage]=useState(defaultLanguage);
 const [page,setPage]=useState('cover');
 const [contrast,setContrast]=useState(false),[large,setLarge]=useState(false);
 const mainRef=useRef(null),prev=useRef(page);
 const t=key=>homepageText[language]?.[key]??homepageText.en[key]??translate(language,key);
 useEffect(()=>{document.documentElement.lang=language;document.title='DailyFeed';},[language]);
 useEffect(()=>{if(prev.current!==page){mainRef.current?.focus({preventScroll:true});window.scrollTo(0,0);prev.current=page;}},[page]);
 useEffect(()=>{let last=0;const handler=e=>{if(e.key==='Escape'&&!e.repeat){const now=Date.now();if(last&&now-last<1200){quickExit();return;}last=now;}};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler);},[]);
 function navigate(next){setPage(next);}
 if(page==='cover')return <Cover t={t} language={language} setLanguage={setLanguage} navigate={navigate}/>;
 const Screen=pages[page]??Home;
 const links=[['home','msHome'],['about','msAbout'],['psychology','msPsychologistNav'],['l2','msLegalNav'],['chat','msAssistant'],['professionals','msProfessionals'],['faq','msFaq']];
 const nav=links.map(([route,label])=><button key={route} type="button" aria-current={page===route?'page':undefined} onClick={()=>navigate(route)}>{t(label)}</button>);
 return <div className={`app ms-app ${page==='home'?'ms-home-page':''} ${contrast?'high-contrast':''} ${large?'large-text':''}`}>
 <header className="site-header"><div className="header-inner"><button type="button" className="brand ms-brand" onClick={()=>navigate('home')} aria-label={t('backHome')}><Mark name="shield"/><span>{t('brand')} <span className="ms-am-brand" lang="am">ምሽግ</span><small>{t('msMotto')}</small></span></button><nav className="ms-nav ms-nav-desktop" aria-label={t('msNavigation')}>{nav}</nav><QuickExit t={t}/></div></header>
 <div className="shell ms-shell"><nav className="ms-nav ms-nav-mobile" aria-label={t('msNavigation')}>{nav}</nav><div className="ms-tools"><label className="ms-language"><span>{t('language')}</span><select value={language} onChange={e=>setLanguage(e.target.value)}><option value="en">English</option><option value="am">አማርኛ</option><option value="om">Afaan Oromoo</option></select></label><div className="access-tools"><button type="button" className="choice" aria-pressed={contrast} onClick={()=>setContrast(v=>!v)}>{t('contrast')}</button><button type="button" className="choice" aria-pressed={large} onClick={()=>setLarge(v=>!v)}>{t('largeText')}</button></div></div>
 <p className="demo-banner">{t(DEMO&&AI_DEMO?'demo':'integrationNotice')}</p>
 <main ref={mainRef} tabIndex={-1} aria-labelledby="page-title"><Screen key={page} t={t} language={language} navigate={navigate}/></main>
 <footer><button className="cover-return" onClick={()=>navigate('cover')}>{t('msCoverBack')}</button><p>{t('privacyNote')}</p></footer></div></div>;
}
