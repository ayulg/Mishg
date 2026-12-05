import {useEffect,useRef,useState} from 'react';
import {registerExitCleanup} from './quickExit.js';
export default function useRequest(){
 const active=useRef(null);const [busy,setBusy]=useState(false);
 useEffect(()=>{const cancel=()=>{active.current?.abort();active.current=null;};const unregister=registerExitCleanup(cancel);return()=>{cancel();unregister();};},[]);
 async function run(fn,onSuccess,onError){if(active.current)return;const c=new AbortController();active.current=c;setBusy(true);try{const result=await fn(c.signal);if(!c.signal.aborted)onSuccess(result);}catch(e){if(!c.signal.aborted)onError(e);}finally{if(!c.signal.aborted){active.current=null;setBusy(false);}}}
 return {busy,run};
}
