import {useState} from 'react';
import {PageHead} from '../components/FormParts.jsx';
import {DEMO} from '../utils/services.js';
export default function PsychologicalSupport({t,navigate}) {
 const [topic,setTopic]=useState('');
 const [confirmed,setConfirmed]=useState(false);
 const options=[['listen','psListen','psListenReply'],['calm','psCalm','psCalmReply'],['professional','psProfessional','psProfessionalReply']];
 return <section className="workflow support-container">
  <PageHead t={t} navigate={navigate} title="msPsychologistNav"/>
  <p className="notice">{t('msNoLoginPsych')}</p>
  <section className="panel form">
   <h2>{t('psWelcome')}</h2><p>{t('psIntro')}</p>
   {options.map(([id,label,reply])=><div key={id}><button type="button" className="choice" style={{width:'100%',whiteSpace:'normal'}} aria-expanded={topic===id} onClick={()=>setTopic(old=>old===id?'':id)}>{t(label)}</button>{topic===id&&<p className="chat-response" role="status">{t(reply)}</p>}</div>)}
   <p>{t('psLimit')}</p>
   {DEMO&&!confirmed&&<button type="button" className="chat-button" onClick={()=>setConfirmed(true)}>{t('psDemoRequest')}</button>}
   {confirmed&&<p role="status" className="notice">{t('psDemoDone')}</p>}
   <button type="button" className="choice" onClick={()=>navigate('needs')}>{t('triageOpen')}</button><button type="button" className="choice" onClick={()=>navigate('chat')}>{t('msOpenAssistant')}</button>
   <button type="button" className="choice" onClick={()=>navigate('emergency')}>{t('emergency')}</button>
  </section>
 </section>;
}
