import {registerExitCleanup} from './quickExit.js';
// Fictional data only. Never persists across reloads or sends data over the network.
const records = new Map();
const requests = new Map();
function randomCode(bytes) {
  return Array.from(globalThis.crypto.getRandomValues(new Uint8Array(bytes)), b => b.toString(16).padStart(2,'0')).join('').toUpperCase();
}
function copy(record) { return {...record, entries:record.entries.map(e=>({...e, files:[...e.files]}))}; }
export function createRecord(text,files=[]) {
  const id='R-'+randomCode(6), secret=randomCode(16);
  const record={id,secret,entries:[{kind:'incident',text,files:[...files],at:new Date().toISOString()}]};
  records.set(id,record);return copy(record);
}
export function getRecord(id,secret) {
  const r=records.get(id.trim().toUpperCase());
  return r && r.secret===secret.trim().toUpperCase()?copy(r):null;
}
export function addEntry(id,secret,kind,text,files=[]) {
  const r=records.get(id.trim().toUpperCase());
  if(!r||r.secret!==secret.trim().toUpperCase()||!['incident','retaliation','evidence'].includes(kind))return null;
  if(kind==='evidence'?!files.length:!text.trim())return null;
  r.entries.push({kind,text,files:[...files],at:new Date().toISOString()});return copy(r);
}
export function deleteRecord(id,secret) {return Boolean(getRecord(id,secret))&&records.delete(id.trim().toUpperCase());}
export function createRequest(service) {
  const id='S-'+randomCode(6), secret=randomCode(16);
  const r={id,secret,service,status:'referralSent',at:new Date().toISOString()};requests.set(id,r);return {...r};
}
export function getRequest(id,secret) {const r=requests.get(id.trim().toUpperCase());return r&&r.secret===secret.trim().toUpperCase()?{...r}:null;}
export function advanceRequest(id,secret) {const r=getRequest(id,secret);if(!r)return null;const next={referralSent:'referralAccepted',referralAccepted:'referralCompleted',referralCompleted:'referralCompleted'};r.status=next[r.status];requests.set(r.id,r);return {...r};}
export function clearDemoCases(){records.clear();requests.clear();}
registerExitCleanup(clearDemoCases);
