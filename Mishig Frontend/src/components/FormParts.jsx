import {DEMO} from '../utils/services.js';
export function PageHead({t,navigate,title}){return <><button className="back-button" onClick={()=>navigate('home')}>‹ {t('backHome')}</button><h1 id="page-title">{t(title)}</h1></>}
export function Notice({t}){return DEMO?null:<p className="notice">{t('liveNotice')}</p>}
export function Status({t,status}){return status?<p role="status" className={'status '+(['error','invalidFiles','invalidId','invalidProfile','wrongCode'].includes(status)?'error':'')}>{t(status)}</p>:null}
export function Consent({t,checked,onChange}){return DEMO?null:<label className="check"><input required type="checkbox" checked={checked} onChange={e=>onChange(e.target.checked)}/>{t('confirmSend')}</label>}
