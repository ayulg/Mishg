import {useEffect,useRef,useState} from 'react';
import {PageHead} from '../components/FormParts.jsx';
import {AI_DEMO,service} from '../utils/services.js';
import {apiRequest} from '../utils/api.js';
import {registerExitCleanup} from '../utils/quickExit.js';
import {assistantText,topics,demoAnswer} from '../utils/assistantGuide.js';
import '../assistant.css';

export default function Chatbot({t,navigate,language='en'}) {
 const w=assistantText[language]||assistantText.en;
 const [messages,setMessages]=useState([]),[draft,setDraft]=useState('');
 const [shareChat,setShareChat]=useState(false);
 const [status,setStatus]=useState(''),[busy,setBusy]=useState(false);
 const [recording,setRecording]=useState(false),[starting,setStarting]=useState(false);
 const [audio,setAudio]=useState(null),[consent,setConsent]=useState(false);
 const active=useRef(null), recorder=useRef(null), stream=useRef(null), timer=useRef(null);
 const objectUrl=useRef(null), generation=useRef(0), mounted=useRef(false), pendingMic=useRef(false);
 const counter=useRef(0), bottom=useRef(null), audioPlayer=useRef(null);
 const voicePath=import.meta.env.VITE_TRANSCRIBE_PATH;
 const canTranscribe=!AI_DEMO&&Boolean(voicePath);
 const stopTracks=()=>{stream.current?.getTracks().forEach(track=>track.stop());stream.current=null;};
 function releaseAudio(){audioPlayer.current?.pause();if(objectUrl.current)URL.revokeObjectURL(objectUrl.current);objectUrl.current=null;}
 function cancelAll(){
  generation.current++; pendingMic.current=false; active.current?.abort();active.current=null;clearTimeout(timer.current);
  const r=recorder.current;recorder.current=null;
  if(r){r.ondataavailable=null;r.onstop=null;r.onerror=null;if(r.state!=='inactive')try{r.stop();}catch{}}
  stopTracks();releaseAudio();window.speechSynthesis?.cancel();
 }
 useEffect(()=>{mounted.current=true;const unregister=registerExitCleanup(cancelAll);return()=>{mounted.current=false;cancelAll();unregister();};},[]);
 useEffect(()=>{bottom.current?.scrollIntoView({block:'nearest'});},[messages,busy]);
 function reset(){cancelAll();setMessages([]);setDraft('');setShareChat(false);setAudio(null);setConsent(false);setRecording(false);setStarting(false);setBusy(false);setStatus('');}
 function discard(){releaseAudio();setAudio(null);setConsent(false);setStatus('');}
 async function startRecording(){
  if(pendingMic.current||recorder.current||active.current)return;
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){setStatus('micError');return;}
  discard();window.speechSynthesis?.cancel();setStatus('');setStarting(true);pendingMic.current=true;
  const gen=generation.current;let s;
  try{
   s=await navigator.mediaDevices.getUserMedia({audio:true});
   if(!mounted.current||generation.current!==gen){s.getTracks().forEach(track=>track.stop());return;}
   stream.current=s;const r=new MediaRecorder(s);recorder.current=r;const parts=[];let bytes=0;
   r.ondataavailable=e=>{if(e.data.size){parts.push(e.data);bytes+=e.data.size;if(bytes>5*1024*1024&&r.state==='recording')r.stop();}};
   r.onstop=()=>{
    clearTimeout(timer.current);stopTracks();recorder.current=null;
    if(!mounted.current||generation.current!==gen)return;
    setRecording(false);const blob=new Blob(parts,{type:r.mimeType||parts[0]?.type||'audio/webm'});
    if(!blob.size||blob.size>5*1024*1024){setStatus('error');return;}
    const url=URL.createObjectURL(blob);objectUrl.current=url;setAudio({blob,url});setStatus('recordingReady');
   };
   r.onerror=()=>{if(generation.current!==gen)return;cancelAll();setRecording(false);setStarting(false);setStatus('micError');};
   r.start(1000);setRecording(true);timer.current=setTimeout(()=>{if(r.state==='recording')r.stop();},60000);
  }catch{if(generation.current===gen){stopTracks();recorder.current=null;setRecording(false);setStatus('micError');}}
  finally{if(mounted.current&&generation.current===gen){pendingMic.current=false;setStarting(false);}}
 }
 function stopRecording(){const r=recorder.current;if(r?.state==='recording')r.stop();}
 async function request(fn,success){
  if(active.current)return;const c=new AbortController();active.current=c;setBusy(true);setStatus('');
  try{const result=await fn(c.signal);if(mounted.current&&!c.signal.aborted)success(result);}
  catch{if(mounted.current&&!c.signal.aborted)setStatus('error');}
  finally{if(active.current===c){active.current=null;if(mounted.current)setBusy(false);}}
 }
 function add(role,text,route=null,meta={}){setMessages(previous=>[...previous,{id:++counter.current,role,text,route,language,...meta}].slice(-40));}
 function send(text,topic=null){
  const value=text.trim().slice(0,1000);if(!value||busy||active.current||recording||starting||(!AI_DEMO&&!shareChat))return;
  setDraft('');setStatus('');add('user',value);
  if(AI_DEMO){const answer=topic?{text:w[topic[1]],route:topic[2]}:demoAnswer(value,language);add('assistant',answer.text,answer.route);return;}
  request(signal=>service('chat',{message:value,language},signal),result=>{if(typeof result?.answer!=='string'||!result.answer.trim())throw new Error('Empty reply');add('assistant',result.answer.slice(0,8000),result.safety_flag?'emergency':null,{language:result.answer_language||language,sources:Array.isArray(result.sources)?result.sources:[],disclaimer:result.disclaimer,safety:result.safety_flag,provider:result.used_ai_provider});});
 }
 function transcribe(){
  if(!canTranscribe||!audio||!consent||busy)return;
  const form=new FormData();const type=audio.blob.type;
  const ext=type.includes('mp4')?'m4a':type.includes('ogg')?'ogg':'webm';
  form.append('audio',audio.blob,`question.${ext}`);form.append('language',language);
  request(signal=>apiRequest(voicePath,{method:'POST',body:form,signal,backend:'ai'}),result=>{
   if(typeof result?.text!=='string'||!result.text.trim())throw new Error('No transcript');
   setDraft(result.text.slice(0,1000));discard();
  });
 }
 function speak(text,lang){
  const engine=window.speechSynthesis;const voice=engine?.getVoices().find(v=>v.localService&&v.lang.toLowerCase().split('-')[0]===lang);
  if(!voice||!window.SpeechSynthesisUtterance){setStatus('noVoice');return;}
  engine.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.voice=voice;utterance.lang=voice.lang;engine.speak(utterance);
 }
 return <section className="ma-page">
  <PageHead t={key=>key==='chatTitle'?w.title:t(key)} navigate={navigate} title="chatTitle"/>
  <p className="ma-intro">{w.intro}</p><p className="ma-notice">{w.privacy}</p><p className="ma-notice">{AI_DEMO?w.demo:w.live}</p>
  <div className="ma-layout">
   <aside className="ma-side" aria-label={w.open}>
    <button type="button" onClick={()=>navigate('psychology')}>{t('msCounsellingAction')}</button>
    <button type="button" onClick={()=>navigate('l3')}>{t('level3')}</button>
    <button type="button" className="ma-danger" onClick={()=>navigate('emergency')}>{t('emergency')}</button>
    {topics.map(topic=><button key={topic[0]} type="button" disabled={busy||recording||starting||(!AI_DEMO&&!shareChat)} onClick={()=>send(w[topic[0]],topic)}>{w[topic[0]]}</button>)}
   </aside>
   <section className="ma-chat" aria-label={w.title}>
    <div className="ma-head"><strong>{w.title}</strong><button type="button" onClick={reset}>{w.clear}</button></div>
    <div className="ma-thread" role="log" aria-live="polite" aria-relevant="additions text">
     <article className="ma-message ma-assistant"><small>{w.assistant}</small><p>{w.welcome}</p></article>
     {messages.map(m=><article key={m.id} className={`ma-message ma-${m.role}`} lang={m.language}><small>{m.role==='user'?w.you:w.assistant}</small><p>{m.text}</p>{m.safety&&<p className="notice" role="alert">{t('safetyNote')}</p>}{m.sources?.length>0&&<details><summary>{t('sourceLabel')}</summary>{m.sources.map((source,i)=><p key={i}>{/^https:\/\//i.test(source.source_url||'')?<a href={source.source_url} target="_blank" rel="noopener noreferrer">{source.source_name||source.topic}</a>:source.source_name||source.topic}</p>)}</details>}{m.disclaimer&&<small>{m.disclaimer}</small>}{m.role==='assistant'&&<div className="ma-actions">{m.route&&<button type="button" onClick={()=>navigate(m.route)}>{w.open}</button>}<button type="button" title={w.speechNotice} onClick={()=>speak(m.text,m.language)}>{w.speak}</button></div>}</article>)}
     {busy&&<p role="status">{w.busy}</p>}<div ref={bottom}/>
    </div>
    <div className="ma-compose">{!AI_DEMO&&<label className="ma-check"><input type="checkbox" checked={shareChat} onChange={e=>setShareChat(e.target.checked)}/>{t('chatSendConsent')}</label>}
     <div className="ma-actions"><button type="button" disabled={busy||starting||!!audio} className={recording?'ma-danger':'ma-mic'} onClick={recording?stopRecording:startRecording}><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8"/></svg>{recording?w.stop:w.mic}</button><button type="button" onClick={()=>window.speechSynthesis?.cancel()}>{w.mute}</button></div>
     {recording&&<p role="status">● {w.listening} (60 s max)</p>}
     {audio&&<div className="ma-audio"><p>{w.audioNotice}</p><audio ref={audioPlayer} controls preload="none" src={audio.url}/><button type="button" disabled={busy} onClick={discard}>{w.discard}</button>{canTranscribe?<><label className="ma-check"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>{w.voiceConsent}</label><button type="button" disabled={!consent||busy} onClick={transcribe}>{w.transcribe}</button></>:<p>{w.voiceDemo}</p>}</div>}
     {status&&<p role="status" className="ma-notice">{w[status]||w.error}</p>}
     <form onSubmit={e=>{e.preventDefault();send(draft);}}><textarea aria-label={w.placeholder} placeholder={w.placeholder} value={draft} onChange={e=>setDraft(e.target.value)} rows={3} maxLength={1000} autoComplete="off" spellCheck={false}/><button className="ma-send" type="submit" disabled={!draft.trim()||busy||recording||starting||(!AI_DEMO&&!shareChat)}>{w.send} <span aria-hidden="true">➤</span></button></form>
    </div>
   </section>
  </div>
 </section>;
}
