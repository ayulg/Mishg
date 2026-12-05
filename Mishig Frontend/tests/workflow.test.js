import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createRecord,getRecord,addEntry,deleteRecord,createRequest,getRequest,advanceRequest,clearDemoCases} from '../src/utils/demoCases.js';
test('sample record requires both credentials, keeps history, and supports deletion',()=>{
 const r=createRecord('sample',[{name:'sample.pdf'}]);assert.ok(r.id&&r.secret);assert.equal(getRecord(r.id,'incorrect'),null);assert.equal(getRecord(r.id,r.secret).entries.length,1);
 assert.equal(addEntry(r.id,'wrong','retaliation','sample'),null);assert.equal(addEntry(r.id,r.secret,'retaliation','sample').entries.length,2);
 assert.equal(addEntry(r.id,r.secret,'evidence','',[{name:'second.pdf'}]).entries.length,3);assert.equal(deleteRecord(r.id,'wrong'),false);assert.equal(deleteRecord(r.id,r.secret),true);assert.equal(getRecord(r.id,r.secret),null);
});
test('sample referral progress and clearing are isolated from record history',()=>{
 const s=createRequest('legal');assert.equal(s.status,'referralSent');assert.equal(getRequest(s.id,'wrong'),null);assert.equal(advanceRequest(s.id,s.secret).status,'referralAccepted');assert.equal(advanceRequest(s.id,s.secret).status,'referralCompleted');
 const r=createRecord('sample');clearDemoCases();assert.equal(getRequest(s.id,s.secret),null);assert.equal(getRecord(r.id,r.secret),null);
});
