import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
const read=p=>readFileSync(new URL('../'+p,import.meta.url),'utf8');
test('homepage dictionaries match and illustration is present',()=>{const d=JSON.parse(read('shared/homepage_text.json'));for(const lang of ['am','om'])assert.deepEqual(Object.keys(d[lang]).sort(),Object.keys(d.en).sort());assert.ok(existsSync(new URL('../public/mishig-hero.webp',import.meta.url)));});
test('assistant has distinct AI endpoint and correct response fields',()=>{const c=read('src/pages/Chatbot.jsx'),s=read('src/utils/services.js');assert.match(s,/apiRequest\('\/api\/chat'/);assert.match(c,/result\.answer/);assert.match(c,/result\.answer_language/);assert.match(c,/result\.sources/);assert.match(c,/maxLength=\{1000\}/);});
test('case and verification payloads match supplied API field names',()=>{const r=read('src/pages/LiveRecord.jsx'),l=read('src/pages/LiveLegal.jsx');assert.match(r,/form\.append\('lang',language\)/);assert.match(r,/form\.append\('files',f\)/);assert.match(r,/case_id:id\.trim\(\),access_code:secret\.trim\(\)/);assert.match(l,/verification_token:challenge/);assert.match(l,/needs:\['referral'\]/);assert.match(l,/r\.ticket/);});
test('psychological support remains open and triage has six questions',()=>{assert.match(read('src/pages/Home.jsx'),/navigate\('psychology'\)/);const cfg=JSON.parse(read('triage/ai_triage.json'));assert.equal(cfg.questions.length,6);assert.equal(cfg.questions[0].sets_level.skip,1);});
