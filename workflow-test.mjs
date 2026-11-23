// Exercise the shipped client handlers with isolated browser-state adapters and a real SQLite API.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createContext,runInContext} from 'node:vm';
import {once} from 'node:events';
import {setTimeout as wait} from 'node:timers/promises';
const tmp=mkdtempSync(join(tmpdir(),'healthy-'));
const pythonCmd=process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const http=spawn(pythonCmd,['server.py'],{env:{...process.env,PORT:'0',GROCERY_DB:join(tmp,'test.db')}});
try {
  const url=new URL(String((await once(http.stdout,'data'))[0]).trim().split(' ')[1]);
  const login=await fetch(url.origin+'/api/session',{method:'POST',headers:{Authorization:'Bearer '+url.hash.slice(1)}});
  assert.equal(login.status,200);
  const cookie=login.headers.get('set-cookie').split(';')[0];
  const {household}=await login.json();
  // Exercise the real upgrade bootstrap, including legacy offline queues and local reports.
  const oldPrefix='groceries-v1-'+url.hash.slice(1);
  const oldDiary='diary-settings/'+url.hash.slice(1)+'/member';
  const entries={currentHousehold:url.hash.slice(1),[oldPrefix]:'offline queue',[oldPrefix+'-report']:'local report',[oldDiary]:'profile'};
  const storage=new Proxy(entries,{get(object,key){
    if(key==='getItem')return k=>object[k]??null;
    if(key==='setItem')return (k,v)=>{object[k]=v;};
    if(key==='removeItem')return k=>{delete object[k];};
    return object[key];
  }});
  const scripts=[];
  const ctx=createContext({location:{hash:url.hash,pathname:'/'},history:{replaceState(){}},localStorage:storage,
    fetch:(path,options)=>fetch(url.origin+path,options),document:{createElement:()=>({}),
      head:{append(script){scripts.push(script.src);script.onload();}}}});
  await runInContext(readFileSync('web/access.js','utf8'),ctx);
  assert.equal(entries['groceries-v1-'+household],'offline queue');
  assert.equal(entries['groceries-v1-'+household+'-report'],'local report');
  assert.equal(entries['diary-settings/'+household+'/member'],'profile');
  assert.ok(!Object.keys(entries).some(key=>key.includes(url.hash.slice(1))));
  assert.ok(!Object.hasOwn(entries,'currentHousehold'));
  assert.deepEqual(scripts,['/nutrition.js','/app.js','/nutrition-ui.js']);
  const script=readFileSync('web/app.js','utf8');
  function client(store=new Map(),online=true){
    store.set('householdId',household);
    const listeners={},els=new Map(),net={onLine:online};
    const element=id=>{if(!els.has(id))els.set(id,{id,value:'',innerHTML:''});return els.get(id);};
    const ctx=createContext({navigator:net,location:{hash:url.hash,pathname:'/'},history:{replaceState(){}},
      document:{getElementById:element,addEventListener:(k,f)=>(listeners[k]??=[]).push(f),querySelectorAll:()=>[]},
      window:{addEventListener(){}},localStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},
      queueMicrotask,setInterval(){},structuredClone,fetch:(path,opts)=>net.onLine?fetch(url.origin+path,{...opts,headers:{...opts.headers,Cookie:cookie,Origin:url.origin}}):Promise.reject(Error('offline'))});
    runInContext(script,ctx);
    const run=code=>runInContext(code,ctx);
    async function idle(){for(let i=0;i<200 && run('syncing');i++)await wait(10);assert.equal(run('syncing'),false);}
    async function event(kind,target){for(const f of listeners[kind])await f({target,preventDefault(){}});await idle();}
    return {run,idle,store,net,element,event,change:(dataset,value)=>event('change',{dataset,value,reportValidity:()=>true}),sync:async()=>{await run('sync()');await idle();}};
  }
  let a=client();await a.idle();
  for(const [k,v] of Object.entries({size:'3',budget:'12000',diet:'Vegetarian',habit:'Cook at home'}))a.element(k).value=v;
  await a.event('submit',{id:'profileForm',dataset:{}});
  a.element('qty-rice').value='750';a.element('unit-rice').value='g';
  await a.event('submit',{dataset:{stock:'rice'}});
  a.run('generate()');await a.idle();
  assert.equal(a.run("get(planKey()).lines.rice.needed"),1250);
  assert.equal(a.run("get(planKey()).original"),81600);
  await a.change({plan:'oats'},'2');a.run('generate()');await a.idle();
  assert.equal(a.run('total(get(planKey()).lines)'),90600);
  a.net.onLine=false;
  await a.change({buy:'rice'},'1');assert.match(a.run('review()'),/Price missing for Rice/);
  await a.change({price:'rice'},'0');assert.doesNotMatch(a.run('review()'),/Price missing/);
  await a.change({price:'rice'},'70');
  a=client(a.store,false);await a.idle();assert.equal(a.run('spend()'),7000);
  a.net.onLine=true;await a.sync();await a.sync();
  await a.change({price:'rice'},'68');
  const b=client();await b.idle();
  for(const c of [a,b]){
    assert.equal(c.run('stock(foods[0])'),1750);assert.equal(c.run('spend()'),6800);
    assert.match(c.run('review()'),/₹11,932.00/);assert.match(c.run('review()'),/Rice · 1 pack/);
  }
  a.net.onLine=false;await a.change({price:'rice'},'65');await b.change({price:'rice'},'66');
  a.net.onLine=true;await a.sync();assert.equal(a.run('state.pending[purchaseKey("rice")].conflict'),true);
  a.run("$('conflicts').onclick({target:{dataset:{remote:purchaseKey('rice')}}})");await a.idle();assert.equal(a.run('spend()'),6600);
  await a.event('change',{id:'reportFile',dataset:{},reportValidity:()=>true,files:[]});
  a.element('consent').checked=true;
  await a.event('change',{id:'reportFile',dataset:{},reportValidity:()=>true,files:[{size:120,text:async()=>JSON.stringify({date:'2026-11-01',entries:[{name:'Sample',value:'1',unit:'u',source:'Sample 1 u'}]})}]});
  assert.match(a.run('reports()'),/Confirm entry/);
  await a.event('click',{dataset:{confirm:'0'}});assert.match(a.run('reports()'),/Confirmed/);
  await a.event('click',{id:'deleteReport',dataset:{}});assert.doesNotMatch(a.run('reports()'),/Sample 1 u/);
  assert.equal(a.run('total(get(planKey()).lines)'),90600);
  console.log('PASS · Original ₹816, edited ₹906, spend ₹68, remaining ₹11,932, rice 1750 g. Reopen, retries, conflict resolution and report lifecycle passed.');
} finally {http.kill();await once(http,'exit');rmSync(tmp,{recursive:true,force:true});}
