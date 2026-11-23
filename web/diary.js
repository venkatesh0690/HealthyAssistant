'use strict';
const el=id=>document.getElementById(id), val=id=>el(id).value;
const householdId=localStorage.getItem('householdId')||'local', prefix='diary-settings/'+householdId+'/';
const fmt=n=>n==null?'Unknown':Number(n).toLocaleString('en-IN',{maximumFractionDigits:1});
const fields=['age','kg','cm','sex','activity','mode','kcal','deficit'];
const conditionFields=['weight_loss','bp','sugar','cholesterol','hemoglobin'];
const today=new Date();today.setMinutes(today.getMinutes()-today.getTimezoneOffset());
el('day').value=today.toISOString().slice(0,10);
let editing=null, submission=crypto.randomUUID(), latest, photoUrl;
function profile(){
  const p={...Object.fromEntries(fields.map(k=>[k,val(k)])),eligible:el('eligible').checked};
  for(const c of conditionFields)if(el(c))p[c]=el(c).checked;
  return p;
}
function node(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
function renderDateStrip(){
  const strip=el('dateStrip');if(!strip)return;strip.replaceChildren();
  const current=new Date(val('day')||today.toISOString().slice(0,10));
  const dayNames=['S','M','T','W','T','F','S'];
  for(let i=-3;i<=3;i++){
    const d=new Date(current);d.setDate(current.getDate()+i);
    const iso=d.toISOString().slice(0,10);
    const pill=node('div');pill.className='date-pill'+(iso===val('day')?' active':'');
    const name=node('span',dayNames[d.getDay()]);name.className='day-name';
    const num=node('span',String(d.getDate()));num.className='day-num';
    pill.append(name,num);
    pill.onclick=async()=>{el('day').value=iso;renderDateStrip();if(val('person').trim()){try{await dashboard();}catch(e){el('message').textContent=e.message;}}};
    strip.append(pill);
  }
}
async function api(op,data={}){
  const res=await fetch('/api/diary/'+op,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({person:val('person'),day:val('day'),...data})});
  const answer=await res.json();if(!res.ok)throw Error(answer.error||'Open the household link to use the diary.');return answer;
}
function listen(id,func,event='click'){el(id).addEventListener(event,async()=>{try{el('message').textContent='';await func();}catch(e){el('message').textContent=e.message;}});}
function reset(){editing=null;submission=crypto.randomUUID();el('rows').replaceChildren();el('entry').value='';el('home').checked=false;el('water').value=0;el('time').value='';}
function row(f='',g='',note='Enter weighed grams'){
  const r=node('div');r.className='row';const food=node('input'),grams=node('input'),slider=node('input'),del=node('button','Remove');
  food.setAttribute('list','foods');food.placeholder='Food';food.value=f;grams.type='number';grams.step='.1';grams.placeholder='Grams';grams.value=g??'';
  slider.type='range';slider.min=0;slider.max=Math.max(500,g||0);slider.value=g||0;slider.setAttribute('aria-label','Adjust portion grams');slider.oninput=()=>grams.value=slider.value;grams.oninput=()=>slider.value=grams.value;
  del.onclick=()=>r.remove();r.append(food,grams,node('span','g'),slider,node('small',note),del);el('rows').append(r);
}
function items(){return [...el('rows').children].map(r=>({food:r.children[0].value.trim(),grams:r.children[1].value}));}
function member(){if(!val('person').trim())throw Error('Enter a household member nickname.');}
async function log(parts,id=submission){
  member();if(!parts.length)throw Error('Add a food first.');
  await api('log',{id,items:parts,edit:!!editing,home:el('home').checked,time:val('time'),water_ml:val('water')||0});
  reset();el('message').textContent='Meal logged.';await dashboard();
}
async function saved(){
  el('saved').replaceChildren();
  for(const [name,m] of Object.entries(await api('saved'))){
    const b=node('button','Log '+name);b.onclick=async()=>{b.disabled=true;try{await log(m.items.map(({food,grams})=>({food,grams})),crypto.randomUUID());}catch(e){el('message').textContent=e.message;}finally{b.disabled=false;}};el('saved').append(b);
  }
}
async function dashboard(){
  member();await saved();latest=await api('summary',{profile:profile()});
  localStorage.setItem(prefix+val('person'),JSON.stringify(profile()));localStorage.setItem(prefix+'last',val('person'));
  renderDateStrip();
  const root=el('dash');root.replaceChildren();
  const kcalMetric=latest.metrics.kcal;
  if(kcalMetric){
    const hero=node('div');hero.className='metric-gauge-card';
    const pct=Math.min(100,Math.round(kcalMetric.percent||0));
    hero.innerHTML=`<div class="gauge-circle" style="background: radial-gradient(circle, var(--accent-purple-surface) 58%, transparent 59%), conic-gradient(var(--accent-purple) 0% ${pct}%, #E2E8F0 ${pct}% 100%);"><span class="gauge-val">${fmt(kcalMetric.consumed)}</span><span class="gauge-label">kcal</span></div><div><h3 style="margin:0 0 0.25rem; font-size:1.25rem;">Daily Energy Intake</h3><p style="margin:0 0 0.5rem; color:var(--text-muted);">Target: <strong>${fmt(kcalMetric.target)} kcal</strong> · Remaining: <strong>${fmt(kcalMetric.remaining)} kcal</strong> (${pct}%)</p><span class="stock-pill" style="background:var(--accent-purple-surface); color:var(--accent-purple-dark); border-color:rgba(99,102,241,0.25);">${pct>=100?'Goal Reached':'Active Progress'}</span></div>`;
    root.append(hero);
  }
  const macro=node('div'),micro=node('details'),grid=node('div');macro.className=grid.className='metrics';micro.append(node('summary','Essential minerals and vitamins'),grid);
  for(const [k,r] of Object.entries(latest.metrics)){
    const limit=['sodium','added_sugar'].includes(k);const box=node('details');box.append(node('summary',k.replaceAll('_',' ')+' · '+fmt(r.consumed)+' '+r.unit));
    const bar=node('progress');bar.max=100;if(r.percent!=null)bar.value=Math.min(100,r.percent);bar.style.accentColor=limit&&r.percent>100?'#ad5527':'#36785d';
    box.append(bar,node('small',(limit?'Daily limit ':'Daily reference ')+fmt(r.target)+' '+r.unit+' · Remaining '+fmt(r.remaining)+' · '+fmt(r.percent)+'%'));
    for(const c of r.contributors)box.append(node('small',c.food+' ('+fmt(c.grams)+' g) · '+fmt(c.value)+' '+r.unit));
    (['kcal','carbs','protein','fat','fiber'].includes(k)?macro:grid).append(box);
  }
  root.append(macro,micro);
  for(const m of latest.meals){
    const d=node('details');d.append(node('summary',(m.time||'Meal')+' · '+m.items.map(i=>i.food).join(', ')+' · How this was calculated'));
    for(const i of m.items)d.append(node('p',i.food+' · '+fmt(i.grams)+' g · '+i.source+' · '+i.confidence));
    d.append(node('small','Food estimates support everyday planning. Cooking and portion sizes affect the result.'));
    const b=node('button','Edit portions');b.onclick=()=>{reset();editing=m.id;submission=m.id;m.items.forEach(i=>row(i.food,i.grams));el('home').checked=m.home;el('water').value=m.water_ml;el('time').value=m.time;el('rows').scrollIntoView();};if(!m.shared)d.append(b);
    const remove=node('button','Remove meal');remove.onclick=async()=>{if(!confirm('Remove this serving and reverse its pantry deduction?'))return;try{await api('remove',{id:m.id});await dashboard();}catch(e){el('message').textContent=e.message;}};d.append(remove);root.append(d);
  }
  const history=node('details');history.append(node('summary','7- and 30-day averages'));
  for(const k of ['fiber','calcium','magnesium','iron','b12','potassium','vitamin_d','sodium'])history.append(node('p',k+' · '+[7,30].map(n=>{let v=latest.windows[n][k];return fmt(v.mean)+' '+latest.metrics[k].unit+' ('+v.days+'/'+n+' complete days)';}).join(' · ')));
  for(const a of latest.patterns)history.append(node('p',a.nutrient+' · '+a.kind+' on '+a.days+' days'));root.append(history);
  const known=Object.fromEntries(Object.entries(latest.metrics).filter(([,r])=>r.consumed!=null).map(([k,r])=>[k,r.consumed]));
  const hints=await api('insights',{meals:latest.meals,totals:known,goals:Object.fromEntries(Object.entries(latest.metrics).map(([k,r])=>[k,r.target])),high_activity:val('activity')==='heavy'});
  const byMeal=node('details');byMeal.append(node('summary','Protein, hydration and mineral balance'));
  for(const m of hints.protein_by_meal)byMeal.append(node('p',(m.time||'Meal')+' · '+fmt(m.protein)+' g protein'+(m.grain_pulse?' · grain and pulse pairing':'')));
  for(const [k,foods] of Object.entries(hints.sources))byMeal.append(node('small',k+' sources recorded · '+(foods.join(', ')||'none identified')));
  byMeal.append(node('p','Today’s mass ratios · calcium/magnesium '+fmt(hints.calcium_magnesium_mass_ratio)+' · sodium/potassium '+fmt(hints.sodium_potassium_mass_ratio)));
  root.append(byMeal);
  for(const tip of hints.tips)root.append(node('p',tip));root.append(node('small','Logged water '+fmt(hints.water_ml)+' ml'));
  el('complete').checked=latest.complete;
}
function loadMember(){
  el('labOut').textContent='';reset();latest=null;el('dash').replaceChildren();el('saved').replaceChildren();el('shopping').textContent='';el('complete').checked=false;
  const p=JSON.parse(localStorage.getItem(prefix+val('person'))||'{}');
  for(const k of fields)el(k).value=p[k]??(k==='deficit'?0:el(k).tagName==='SELECT'?el(k).options[0].value:'');
  el('eligible').checked=!!p.eligible;
  for(const c of conditionFields)if(el(c))el(c).checked=!!p[c];
  try{
    const fam=JSON.parse(localStorage.getItem('healthyassistant-family-members')||'{}');
    const matched=Object.values(fam).find(m=>m.name&&m.name.toLowerCase()===val('person').trim().toLowerCase());
    if(matched){
      if(!p.age&&matched.age)el('age').value=matched.age;
      if(!p.kg&&matched.kg)el('kg').value=matched.kg;
      if(!p.cm&&matched.cm)el('cm').value=matched.cm;
      if(!p.sex&&matched.sex)el('sex').value=matched.sex;
      if(matched.conditions){
        for(const c of conditionFields){
          if(el(c)&&p[c]===undefined)el(c).checked=matched.conditions.includes(c);
        }
      }
    }
  }catch(_){}
}
listen('person',loadMember,'change');listen('day',()=>{reset();return dashboard();},'change');
listen('refresh',dashboard);listen('parse',async()=>{const rows=await api('parse',{text:val('entry')});el('rows').replaceChildren();rows.forEach(i=>row(i.food||i.text,i.grams,i.assumption||'Choose a matching food'));});
listen('add',()=>row());listen('log',()=>log(items()));listen('saveMeal',async()=>{member();if(!val('savedName').trim())throw Error('Name this meal first.');await api('save',{name:val('savedName'),items:items()});await saved();});
listen('complete',async()=>{member();await api('complete',{complete:el('complete').checked});await dashboard();},'change');
listen('addBase',()=>{if(val('base'))row(val('base'));});listen('addOil',()=>row('oil','','Retained oil for your portion'));listen('photo',()=>{if(photoUrl)URL.revokeObjectURL(photoUrl);const f=el('photo').files[0];if(f){photoUrl=URL.createObjectURL(f);el('picture').src=photoUrl;}},'change');
window.addEventListener('beforeunload',()=>{if(photoUrl)URL.revokeObjectURL(photoUrl);});
async function label(){return api('label',{text:val('labelText'),basis_g:val('basis'),grams:val('eaten'),generic:val('generic'),ingredients:val('ingredients')});}
listen('labelCheck',async()=>{el('labelResult').textContent=JSON.stringify(await label(),null,2);});
listen('custom',async()=>{const l=await label();const r=await api('custom',{name:val('customName'),per100:l.per100,source:'User-confirmed label'+(l.estimated.length?' · estimated '+l.estimated.join(', '):'')});row(r.food,val('eaten'));});
listen('fill',async()=>{await dashboard();const gaps=Object.fromEntries(['protein','fiber','calcium','magnesium'].map(k=>[k,latest.metrics[k].remaining||0]));const opts=await api('recommend',{gaps});el('shopping').textContent=opts.length?opts.map(x=>x.food+' · '+fmt(x.grams)+' g').join('\n'):'No matching pantry option with recorded stock and known gaps.';});
listen('recon',async()=>{const r=await api('reconcile');el('shopping').textContent=r.scope+'\n'+['kcal','protein','fiber','calcium','magnesium'].map(k=>k+' · purchased '+fmt(r.purchased[k])+' · logged at home '+fmt(r.home[k])+' · away '+fmt(r.away[k])).join('\n');});
try{
  const famList=el('familyMembers');
  if(famList){
    famList.replaceChildren();
    const fam=JSON.parse(localStorage.getItem('healthyassistant-family-members')||'{}');
    for(const m of Object.values(fam)){
      if(m.name){
        const opt=node('option');opt.value=m.name;opt.textContent=m.name+(m.age?' ('+m.age+'y)':'');
        famList.append(opt);
      }
    }
  }
}catch(_){}
el('person').value=localStorage.getItem(prefix+'last')||'';loadMember();renderDateStrip();
listen('updateLinkBtn',async()=>{
  const link=prompt('Enter your household invitation link or token:',location.href);
  if(!link)return;
  const token=link.includes('#')?link.split('#')[1].trim():link.trim();
  if(!token)return;
  try{
    const res=await fetch('/api/session',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'}});
    if(!res.ok)throw Error();
    const data=await res.json();
    localStorage.setItem('householdId',data.household);
    el('message').textContent='Household link updated successfully.';
    if(val('person').trim())dashboard();
  }catch{
    alert('Invalid household link or token. Please check and try again.');
  }
});
api('catalog').then(c=>c.foods.forEach(f=>{const opt=node('option');opt.value=f;opt.label=c.sources[f][0];el('foods').append(opt);})).catch(e=>el('message').textContent=e.message);
function lines(id){return val(id).trim().split(/\n+/).map(x=>x.trim().split(/\s+/));}
function pairs(id){return lines(id).map(words=>{const n=Number(words.pop());if(!Number.isFinite(n)||!words.length)throw Error('Enter a name and grams on each line.');return [words.join(' '),n];});}
listen('drink',async()=>{const n=await api('beverage',{cups:+val('cups'),brew:val('brew'),brew_g:+val('brewG'),milk_food:val('milk'),milk_g:+val('milkG'),sweetener:val('sweet'),sweetener_g:+val('sweetG')});for(const [id,g] of [['brew','brewG'],['milk','milkG'],['sweet','sweetG']])if(+val(g)>0)row(val(id),+val(g)*+val('cups'));el('drinkOut').textContent=['kcal','calcium','added_sugar','caffeine'].map(k=>k+' '+fmt(n[k])+({kcal:' kcal',calcium:' mg',added_sugar:' g',caffeine:' mg'}[k])).join(' · ');});
let potId=crypto.randomUUID();
function potData(){const members=pairs('potPeople').map(([person,grams])=>({person,grams}));return {name:val('potName'),id:potId,parts:Object.fromEntries(pairs('potParts')),yield_g:+val('potYield'),members,portions:members.map(m=>m.grams)};}
listen('potPreview',async()=>{const p=potData(),r=await api('pot',p);el('potResult').textContent=r.shares.map((v,i)=>p.members[i].person+' · '+fmt(v.kcal)+' kcal · '+fmt(v.protein)+' g protein · '+fmt(v.fiber)+' g fiber · '+fmt(v.calcium)+' mg calcium · '+fmt(v.magnesium)+' mg magnesium').join('\n');});
listen('potSave',async()=>{await api('share',potData());potId=crypto.randomUUID();el('potPeople').value='';el('potResult').textContent='Shares logged.';await dashboard();});
function staples(){const prices={},caps={};for(const words of lines('staples')){const cap=Number(words.pop()),price=Number(words.pop()),f=words.join(' ');if(!f||!(price>0)||!(cap>=0))throw Error('Use food, ₹/kg and grams on each line.');prices[f]=price;caps[f]=cap;}return {rupees_kg:prices,max_grams:caps,allowed:Object.keys(prices)};}
listen('kirana',async()=>{const t=await api('targets',{profile:profile()});const [y,m]=val('day').split('-').map(Number),days=new Date(y,m,0).getDate();const r=await api('kirana',{...staples(),people:[t.goals],days,budget:+val('budget')});el('planOut').textContent=Object.entries(r.buy_grams).map(([k,v])=>k+' · '+fmt(v/1000)+' kg').join('\n')+'\nBudget remaining ₹'+fmt(r.unspent)+'\nUnfilled totals: '+Object.entries(r.unfilled).map(([k,v])=>k+' '+fmt(v)).join(', ');});
listen('topup',async()=>{const s=staples(),r=await api('grocery_gaps',{...s,profile:profile(),serving_g:Object.fromEntries(s.allowed.map(k=>[k,25])),times_month:12});el('planOut').textContent=r.choices.length?r.choices.map(v=>v.food+' · '+fmt(v.monthly_buy_g)+' g for 12 × 25 g portions (alternatives)').join('\n'):'At least five complete days with known nutrient totals and a gap are needed.';});
listen('sabzi',async()=>{const r=await api('season',{season:val('season'),rupees_kg:staples().rupees_kg});el('planOut').textContent=r.map(x=>x.food+' · '+fmt(x.weekly_g)+' g/week · '+(x.rupees_kg==null?'price unentered':'₹'+fmt(x.rupees_kg)+'/kg')).join('\n');});
listen('compare',async()=>{
  member();const report=JSON.parse(localStorage.getItem('groceries-v1-'+householdId+'-report')||'null');
  if(!report)throw Error('Import and confirm the report extract on the household Reports screen first.');
  if(!confirm('Compare the report dated '+report.date+' with '+val('person')+'’s food logs?'))return;
  const data=await api('summary',{day:report.date,profile:profile()});
  const links={hba1c:['fiber','carbs'],hemoglobin:['iron','folate','b12'],ldl:['fiber','saturated'],hdl:['fat'],triglycerides:['added_sugar'],'vitamin d':['vitamin_d'],calcium:['calcium','magnesium']};
  el('labOut').textContent=report.entries.filter(x=>x.confirmed).map(x=>x.name+' · '+x.value+' '+x.unit+'\n'+(links[x.name.toLowerCase()]||[]).map(k=>{const s=data.windows[30][k];return k+' · '+fmt(s?.mean)+' '+(data.metrics[k]?.unit||'')+' ('+(s?.days||0)+'/30 days)';}).join(', ')).join('\n')+'\nFood logs and laboratory results describe different things. A clinician can interpret your report in context.';
});

listen('stockSave',async()=>{await api('stock',{food:val('stockFood'),grams:+val('stockG')});el('shopping').textContent='Pantry amount updated.';});
listen('recipeSave',async()=>{const r=await api('custom_recipe',{name:val('potName'),parts:Object.fromEntries(pairs('potParts')),yield_g:+val('potYield')});row(r.food,'','Enter your cooked serving grams');});
