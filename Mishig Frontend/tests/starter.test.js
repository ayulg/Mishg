import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { quickExit, registerExitCleanup, installExitRestoreGuard, NEUTRAL_URL } from '../src/utils/quickExit.js';

test('all three languages have matching nonempty translation keys', () => {
  const dictionary = JSON.parse(readFileSync(new URL('../shared/fixed_text.json', import.meta.url), 'utf8'));
  for (const locale of ['am','en','om']) {
    assert.deepEqual(Object.keys(dictionary[locale]).sort(), Object.keys(dictionary.en).sort());
    assert.ok(Object.values(dictionary[locale]).every(v => typeof v === 'string' && v.trim()));
  }
});

test('exit hides content, runs cleanup, clears DOM and replaces current URL; restored page exits again', () => {
  const events = [];
  globalThis.document = { body: { style: {}, replaceChildren() { events.push('clear'); } }, title: 'Mishig' };
  let restore;
  globalThis.window = { location: { replace(url) { assert.equal(url, NEUTRAL_URL); events.push('redirect'); } }, addEventListener(name, fn) { assert.equal(name, 'pageshow'); restore = fn; } };
  registerExitCleanup(() => { assert.equal(document.body.style.visibility, 'hidden'); events.push('cleanup'); throw Error('test failure'); });
  registerExitCleanup(() => events.push('cleanup2'));
  installExitRestoreGuard();
  quickExit();
  assert.equal(document.title, 'Search');
  assert.deepEqual(events, ['cleanup','cleanup2','clear','redirect']);
  quickExit();
  assert.equal(events.length, 4);
  restore();
  assert.deepEqual(events.slice(4), ['clear','redirect']);
});

test('sample triage questions have stable IDs and all three languages', () => {
  const questions=JSON.parse(readFileSync(new URL('../triage/questions.json',import.meta.url),'utf8'));
  assert.ok(questions.length>0);
  assert.equal(new Set(questions.map(q=>q.id)).size,questions.length);
  for(const q of questions){
    assert.ok(q.options.length>1);
    assert.equal(new Set(q.options.map(o=>o.value)).size,q.options.length);
    for(const lang of ['en','am','om']){assert.ok(q.label[lang]);for(const o of q.options)assert.ok(o.label[lang]);}
  }
});

test('cover is the initial page and demo is the default',()=>{
  const app=readFileSync(new URL('../src/App.jsx',import.meta.url),'utf8');
  const services=readFileSync(new URL('../src/utils/services.js',import.meta.url),'utf8');
  assert.match(app,/useState\('cover'\)/);
  assert.match(services,/VITE_DEMO_MODE !== 'false'/);
});

import {validProfile,validFaydaId,supportPayload,MAX_ID_BYTES} from '../src/utils/profile.js';
test('L2 profile requires name, phone and email but no Fayda ID',()=>{
 const p={name:'Demo User',phone:'+251 911 000 000',email:'demo@example.com'};
 assert.ok(validProfile(p));for(const k of ['name','phone','email'])assert.equal(validProfile({...p,[k]:''}),false);
 assert.equal(validProfile({...p,phone:'abc'}),false);
 assert.equal(validProfile({...p,email:'wrong'}),false);
});
test('L2 Fayda ID file type and size restrictions',()=>{
 assert.ok(validFaydaId({type:'image/jpeg',size:1}));assert.ok(validFaydaId({type:'application/pdf',size:MAX_ID_BYTES}));assert.equal(validFaydaId({type:'image/svg+xml',size:1}),false);assert.equal(validFaydaId({type:'image/png',size:MAX_ID_BYTES+1}),false);
});
test('L2 support payload omits absent Fayda ID and includes selected file',()=>{
 const p={name:' Demo User ',phone:'+251 911 000 000',email:'demo@example.com'};
 const data=supportPayload(p,null,{q:'yes'},'','en');assert.equal(data.get('fullName'),'Demo User');assert.equal(data.get('phone'),'+251911000000');assert.equal(data.has('faydaId'),false);assert.equal(data.get('answers'),'{"q":"yes"}');
 const file=new File(['demo'],'sample.pdf',{type:'application/pdf'});assert.equal(supportPayload(p,file,{},'','en').get('faydaId').name,'sample.pdf');
});
