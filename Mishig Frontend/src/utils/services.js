import {apiRequest} from './api.js';
// Both integrations are opt-in, for synthetic demonstration data only.
export const DEMO = import.meta.env.VITE_DEMO_MODE !== 'false';
export const AI_DEMO = import.meta.env.VITE_AI_MODE !== 'backend';
const paths={record:'/l1/record',open:'/l1/open',append:'/l1/append',deleteRecord:'/l1/delete',requestCode:'/l2/verify/start',verify:'/l2/verify/confirm',support:'/l2/request'};
export function service(name,body,signal,token){
 if(name==='chat'){
  if(AI_DEMO)throw new Error('AI demo mode');
  return apiRequest('/api/chat',{method:'POST',body,signal,backend:'ai'});
 }
 if(DEMO||!paths[name])throw new Error('Service not configured');
 return apiRequest(paths[name],{method:'POST',body,signal,token});
}
