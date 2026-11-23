'use strict';
// Pack size and per-person monthly planning allowance use grams, ml, or pieces.
// Allowances are editable shopping examples, not dietary targets.
const foods = [
  ['rice','Rice','బియ్యం','Grains','g',1000,65,2000/3],
  ['oats','Rolled oats','ఓట్స్','Grains','g',500,90,150],
  ['atta','Whole wheat atta','గోధుమ పిండి','Grains','g',1000,52,350,'wheat'],
  ['dal','Toor dal','కందిపప్పు','Pulses','g',500,85,200],
  ['chana','Chickpeas','శనగలు','Pulses','g',500,60,150],
  ['spinach','Spinach','పాలకూర','Produce','g',250,20,150],
  ['carrot','Carrots','క్యారెట్లు','Produce','g',500,35,200],
  ['oil','Sunflower oil','పొద్దుతిరుగుడు నూనె','Cooking staples','ml',500,72,150],
  ['curd','Curd','పెరుగు','Dairy','g',500,40,200,'milk'],
  ['eggs','Eggs','గుడ్లు','Eggs','pcs',6,42,2,'egg']
].map(([id,name,te,aisle,unit,pack,price,allowance,allergen])=>({id,name,te,aisle,unit,pack,price,allowance,allergen}));
const $ = id => document.getElementById(id);
const money = paise => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(paise/100);
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const householdId = localStorage.getItem('householdId');
const storageKey = 'groceries-v1-'+householdId;
let state = JSON.parse(localStorage.getItem(storageKey) || '{"rows":{},"pending":{}}');
const save = () => localStorage.setItem(storageKey,JSON.stringify(state));
const get = key => Object.hasOwn(state.pending,key) ? state.pending[key].value : state.rows[key]?.[1];
const keys = () => Object.keys({...state.rows,...state.pending});
let active='Household', syncing=false, blocked=false, expired=false;
const date=new Date();
$('month').value = date.getFullYear()+'-'+String(date.getMonth()+1).padStart(2,'0');
const month=()=>$('month').value;
const profile=()=>get('profile') || {size:3,budget:12000,diet:'Vegetarian',allergies:[],habit:'Cook at home'};
const planKey=()=>'plan/'+month();
const monthlyBudget=()=>get('budget/'+month()) ?? profile().budget;
const purchaseKey=id=>'trip/'+month()+'/'+id;
const purchase=id=>get(purchaseKey(id)) || {count:0,price:null};
function stock(f){
  const buys=keys().filter(k=>k.startsWith('trip/') && k.endsWith('/'+f.id)).reduce((sum,k)=>sum+(get(k)?.count||0)*f.pack,0);
  const used=keys().filter(k=>k.startsWith('diary-use/')).reduce((sum,k)=>sum+(get(k)?.[f.id]||0),0);
  return (get('stock/'+f.id)?.offset||0)+buys-used;
}
function write(key,value){
  const existing=state.pending[key];
  state.pending[key]={base:existing?.base ?? state.rows[key]?.[0] ?? 0,value};
  save();sync();
}
async function sync(){
  if(syncing || !householdId)return;
  syncing=true;
  const headers={'Content-Type':'application/json'};
  try{
    for(const key of Object.keys(state.pending)){
      const change=state.pending[key];
      if(change.conflict)continue;
      const res=await fetch('/api',{method:'POST',headers,body:JSON.stringify({key,...change})});
      if(res.status===403)expired=true;
      if(!res.ok && res.status!==409)throw Error('sync');
      const row=await res.json();
      state.rows[key]=row;
      if(res.status===409){state.pending[key].conflict=true;}
      else if(state.pending[key]===change){delete state.pending[key];}
      else {state.pending[key].base=row[0];}
      save();
    }
    const res=await fetch('/api',{headers});
    if(res.status===403)expired=true;
    if(!res.ok)throw Error('sync');
    const rows=await res.json();
    const changed=JSON.stringify(rows)!==JSON.stringify(state.rows);
    state.rows=rows;save();blocked=false;expired=false;
    if(changed && !document.activeElement?.matches('input,select'))render();
  }catch{blocked=true;}
  finally{syncing=false;status();}
  if(!blocked && Object.values(state.pending).some(v=>!v.conflict))queueMicrotask(sync);
}
function status(){
  const pending=Object.keys(state.pending);
  $('status').textContent=expired?'Session ended · reopen the private household link':!householdId?'Open the household link to sync':blocked||!navigator.onLine?'Offline · saved on device':pending.length?'Saved on device · sync pending':'Synced';
  $('conflicts').innerHTML=pending.filter(k=>state.pending[k].conflict).map(k=>`<div class="warn">Two devices edited ${escapeHtml(k)}. Your edit: ${escapeHtml(JSON.stringify(get(k)))}. Synced edit: ${escapeHtml(JSON.stringify(state.rows[k][1]))}. <button data-local="${escapeHtml(k)}">Use mine</button> <button data-remote="${escapeHtml(k)}">Use synced</button></div>`).join('');
}
$('conflicts').onclick=e=>{
  const k=e.target.dataset.local || e.target.dataset.remote;if(!k)return;
  if(e.target.dataset.local){state.pending[k]={base:state.rows[k]?.[0] ?? 0,value:get(k)};}else delete state.pending[k];
  save();render();sync();
};
const statusEl=$('status');
if(statusEl){
  if(statusEl.style)statusEl.style.cursor='pointer';
  statusEl.title='Click to update or reconnect household link';
  statusEl.onclick=async()=>{
    const link=prompt('Enter your household invitation link or token:',location.href);
    if(!link)return;
    const token=link.includes('#')?link.split('#')[1].trim():link.trim();
    if(!token)return;
    try{
      const res=await fetch('/api/session',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'}});
      if(!res.ok)throw Error();
      const data=await res.json();
      localStorage.setItem('householdId',data.household);
      householdId=data.household;
      expired=false;blocked=false;
      status();sync();
      alert('Connected to household successfully!');
    }catch{
      alert('Invalid household invitation link or token.');
    }
  };
}
function eligible(f,p){
  return !(p.allergies.includes(f.allergen) || (p.diet!=='Omnivore' && f.id==='eggs') || (p.diet==='Vegan' && f.id==='curd'));
}
function generate(){
  const p=profile(),old=get(planKey()),lines={};
  if(get('budget/'+month())===undefined)write('budget/'+month(),p.budget);
  for(const f of foods.filter(f=>eligible(f,p))){
    const needed=Math.max(0,Math.round(f.allowance*p.size*(p.habit==='Eat vegetables daily' && f.aisle==='Produce'?1.5:1))-stock(f));
    const edited=old?.lines[f.id]?.edited;
    lines[f.id]={needed,count:edited?old.lines[f.id].count:purchase(f.id).count+Math.ceil(needed/f.pack),edited:!!edited};
  }
  const estimate=total(lines);
  write(planKey(),{lines,original:old?.original ?? estimate});active='Plan';render();
}
function total(lines){return foods.reduce((sum,f)=>sum+(lines[f.id]?.count||0)*f.price*100,0);}
const input=(label,id,value,attrs='')=>`<label>${label}<input id="${id}" value="${escapeHtml(value)}" ${attrs}></label>`;
const choice=(label,id,options,value)=>`<label>${label}<select id="${id}">${options.map(x=>`<option ${x===value?'selected':''}>${x}</option>`).join('')}</select></label>`;
const foodIcons={rice:'🌾',atta:'🍞',dal:'🥣',chana:'🧆',peanuts:'🥜',oil:'🫒',curd:'🥛',eggs:'🥚',spinach:'🥬',banana:'🍌'};
const tabIcons={Household:'🏠',Pantry:'📦',Plan:'📋',Shopping:'🛒',Review:'📊',Reports:'📄',Nutrition:'♡'};
const foodName=f=>`<span class="food-icon">${foodIcons[f.id]||'🛒'}</span> <strong>${f.name}</strong><small lang="te">${f.te}</small>`;

const defaultFamily = {
  'member-ravi': { id: 'member-ravi', name: 'Ravi (Father)', age: 52, sex: 'Male', kg: 74, cm: 172, activity: 1.55, stayDays: 30, mode: 'Estimate maintenance', kcal: 2150, deficit: 0, eligible: true, conditions: ['bp', 'cholesterol'], excluded: [] },
  'member-priya': { id: 'member-priya', name: 'Priya (Mother)', age: 48, sex: 'Female', kg: 62, cm: 158, activity: 1.55, stayDays: 30, mode: 'Estimate maintenance', kcal: 1820, deficit: 0, eligible: true, conditions: ['sugar', 'hemoglobin'], excluded: [] },
  'member-aakash': { id: 'member-aakash', name: 'Aakash (Son)', age: 24, sex: 'Male', kg: 82, cm: 178, activity: 1.725, stayDays: 20, mode: 'Estimate maintenance', kcal: 2450, deficit: 400, eligible: true, conditions: ['weight_loss'], excluded: [] },
  'member-kamala': { id: 'member-kamala', name: 'Kamala (Grandmother / Guest)', age: 74, sex: 'Female', kg: 55, cm: 152, activity: 1.2, stayDays: 15, mode: 'Estimate maintenance', kcal: 1550, deficit: 0, eligible: true, conditions: ['bp', 'sugar'], excluded: [] }
};

function computeMemberTargets(m) {
  const male = m.sex === 'Male';
  const bmr = 10 * m.kg + 6.25 * m.cm - 5 * m.age + (male ? 5 : -161);
  const act = m.activity || 1.55;
  const tdee = Math.round(bmr * act);
  const baseline = m.mode === 'My maintenance calories' ? m.kcal : tdee;
  const deficit = m.deficit || 0;
  const energy = m.mode === 'My final calorie target' ? m.kcal : Math.max(1500, baseline - deficit);
  const conds = m.conditions || [];
  
  let prot = conds.includes('weight_loss') ? Math.round(1.1 * m.kg) : Math.round(0.8 * m.kg);
  let carb = Math.round((conds.includes('sugar') || conds.includes('weight_loss') ? energy * 0.40 : energy * 0.45) / 4);
  let fat = Math.round((conds.includes('cholesterol') ? energy * 0.18 : energy * 0.20) / 9);
  let fiber = conds.includes('sugar') ? 38 : (conds.includes('cholesterol') ? 35 : (conds.includes('weight_loss') ? 32 : (male ? (m.age > 50 ? 30 : 38) : (m.age > 50 ? 21 : 25))));
  let sod = conds.includes('bp') ? 1500 : 2000;
  let pot = conds.includes('bp') ? 3800 : (male ? 3400 : 2600);
  let iron = conds.includes('hemoglobin') ? 29 : (male ? 19 : 29);
  
  return { energy, deficit, baseline, prot, carb, fat, fiber, sod, pot, iron };
}

function household(){
  const p=JSON.parse(localStorage.getItem(storageKey+'-draft/'+month()) || 'null') || {...profile(),budget:monthlyBudget()};
  let members=JSON.parse(localStorage.getItem(storageKey+'-family-members')||'null');
  if(!members||!Object.keys(members).length){
    members=defaultFamily;
    try{
      localStorage.setItem(storageKey+'-family-members',JSON.stringify(defaultFamily));
      localStorage.setItem(storageKey+'/personal-nutrition/people',JSON.stringify(defaultFamily));
    }catch(_){}
  }
  const memberEntries=Object.entries(members);
  const totalStayDays=memberEntries.reduce((acc,[,m])=>acc+(m.stayDays||30),0);
  const effectiveSize=memberEntries.length?(totalStayDays/30).toFixed(1):p.size;
  const conditionLabels={weight_loss:'📉 Weight Loss',bp:'🩺 BP',sugar:'🩸 Sugar',cholesterol:'🫀 Cholesterol',hemoglobin:'🩸 Hemoglobin'};
  const memberCards=memberEntries.map(([mId,m])=>{
    const avatar=m.sex==='Male'?(m.age>50?'👴':'👨‍💼'):(m.age>50?'👵':'👩‍💼');
    const tags=(m.conditions||[]).map(c=>`<span class="condition-badge ${c}">${conditionLabels[c]||c}</span>`).join('');
    const t=computeMemberTargets(m);
    return `<div class="member-card">
      <div>
        <div class="member-header">
          <div class="member-avatar">${avatar}</div>
          <div class="member-info">
            <h4>${escapeHtml(m.name)}</h4>
            <p>${m.age} yrs · ${m.sex} · ${m.kg}kg (${m.cm}cm)</p>
          </div>
          <button type="button" class="btn-icon-del" data-del-member="${mId}" title="Remove member">✕</button>
        </div>
        <div style="margin:0.65rem 0;">
          <span class="stay-pill">🗓️ ${m.stayDays||30} days stay this month (${Math.round((m.stayDays||30)/30*100)}%)</span>
        </div>
        ${tags?`<div class="condition-tags">${tags}</div>`:'<div style="font-size:0.75rem; color:var(--text-muted); margin:0.3rem 0;">No chronic conditions reported</div>'}
        <div class="member-clinical-box">
          <div class="member-clinical-title">🩺 Estimated Daily Requirements</div>
          <div class="member-clinical-grid">
            <div class="clinical-mini-tile">
              <span class="m-val" style="color:var(--cyan-text);">${t.energy}</span>
              <span class="m-lbl">kcal</span>
              <small>${t.deficit>0?'-'+t.deficit+' def':'balance'}</small>
            </div>
            <div class="clinical-mini-tile">
              <span class="m-val">${t.prot}g</span>
              <span class="m-lbl">Protein</span>
              <small>${m.conditions?.includes('weight_loss')?'1.1g/kg ⚡':'RDA'}</small>
            </div>
            <div class="clinical-mini-tile">
              <span class="m-val" style="color:var(--mint-text);">${t.fiber}g</span>
              <span class="m-lbl">Fiber</span>
              <small>${m.conditions?.includes('sugar')?'Glycemic 🩸':'Ref'}</small>
            </div>
            <div class="clinical-mini-tile">
              <span class="m-val" style="color:${m.conditions?.includes('bp')?'var(--peach-text)':'inherit'};">≤${t.sod}mg</span>
              <span class="m-lbl">Sodium</span>
              <small>${m.conditions?.includes('bp')?'DASH 🩺':'Max'}</small>
            </div>
            <div class="clinical-mini-tile">
              <span class="m-val">${t.pot}mg</span>
              <span class="m-lbl">Potassium</span>
              <small>${m.conditions?.includes('bp')?'Cardio 🫀':'Ref'}</small>
            </div>
            <div class="clinical-mini-tile">
              <span class="m-val" style="color:${m.conditions?.includes('hemoglobin')?'var(--rose-text)':'inherit'};">${t.iron}mg</span>
              <span class="m-lbl">Iron</span>
              <small>${m.conditions?.includes('hemoglobin')?'Hb Boost 🩸':'Ref'}</small>
            </div>
          </div>
        </div>
      </div>
      <div>
        <button type="button" class="btn-dark-pill" data-edit-member="${mId}">Diagnostic & Customise</button>
      </div>
    </div>`;
  }).join('');
  return `<h2>Plan for your household</h2><form id="profileForm" class="card"><div class="grid">${input('Household size','size',p.size,'type="number" min="1" max="99" required')}${input('Monthly budget (₹)','budget',p.budget,'type="number" min="0" max="9999999" step=".01" required')}${choice('Diet','diet',['Vegetarian','Vegan','Omnivore'],p.diet)}${choice('Healthy habit','habit',['Cook at home','Eat vegetables daily'],p.habit)}</div><fieldset><legend>Catalog allergen filters</legend>${['milk','wheat','egg'].map(a=>`<label class="check"><input type="checkbox" name="allergy" value="${a}" ${p.allergies.includes(a)?'checked':''}>${a}</label>`).join('')}<small>Check product packaging for ingredients and cross-contact.</small></fieldset><button class="primary">Save household</button></form><div class="card" style="margin-top:1.5rem;"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.75rem;"><div><h3 style="margin:0;">Family Members & Monthly Customization</h3><p style="margin:0.2rem 0 0; color:var(--text-muted); font-size:0.85rem;">Customized daily calories, planned deficit, stay duration, and health conditions (BP, Sugar, Cholesterol, Hemoglobin, Weight Loss). <strong>${memberEntries.length} member(s) configured · Effective stay size: ${effectiveSize} person-months.</strong></p></div><button type="button" class="btn-dark-pill" data-tab="Nutrition" style="width:auto; margin-top:0; font-size:0.85rem; padding:0.45rem 1.15rem;">+ Customize Member</button></div><div class="member-grid">${memberCards}</div></div>`;
}
function pantry(){
  return `<h2>Pantry stock</h2><p>Enter the amount on hand, including any purchases. Enter zero when an item runs out.</p><div class="grocery-grid">${foods.map(f=>{
    const units=f.unit==='g'?['g','kg']:f.unit==='ml'?['ml','L']:['pcs'];
    const rec=get('stock/'+f.id),unit=rec?.unit||f.unit;
    return `<form class="grocery-card" data-stock="${f.id}"><div class="grocery-header"><div class="grocery-title">${foodName(f)}</div><span class="stock-pill">On hand: <strong>${escapeHtml(stock(f))} ${f.unit}</strong></span></div><div class="actions">${input('Quantity','qty-'+f.id,stock(f)/(unit==='kg'||unit==='L'?1000:1),`type="number" min="0" max="999999" step="${f.unit==='pcs'?'1':'.001'}" required`)}${choice('Unit','unit-'+f.id,units,unit)}<button>Save</button></div></form>`;
  }).join('')}</div><div style="margin-top:1.5rem"><button class="primary" id="generate">Generate monthly list</button></div>`;
}
function plan(){
  const plan=get(planKey());if(!plan)return `<h2>Monthly plan</h2><div class="card"><p>No plan generated yet.</p><button class="primary" id="generate">Generate monthly list</button></div>`;
  const sum=total(plan.lines),budget=Math.round(monthlyBudget()*100);
  return `<h2>Monthly plan</h2><div class="plan-hero-card"><div class="stat-label">Estimated Monthly Total</div><div class="stat">${money(sum)}</div><p>Illustrative prices · adjust packs to fit your household budget.</p>${sum>budget?`<p class="warn">Over budget by ${money(sum-budget)}. Review pack quantities below.</p>`:''}</div><div class="grocery-grid">${foods.filter(f=>plan.lines[f.id]).map(f=>{
    const l=plan.lines[f.id];
    return `<div class="grocery-card"><div class="grocery-header"><div class="grocery-title">${foodName(f)}</div><span class="need-badge">Need: ${escapeHtml(l.needed)} ${f.unit}</span></div><p class="pack-meta">${f.pack} ${f.unit}/pack at ${money(f.price*100)}</p><div class="actions">${input('Planned packs','plan-'+f.id,l.count,`type="number" min="0" max="9999" step="1" data-plan="${f.id}" required`)}<strong class="item-subtotal">${money(l.count*f.price*100)}</strong></div></div>`;
  }).join('')}</div><div style="margin-top:1.5rem"><button id="generate">Regenerate with current preferences</button></div>`;
}
function monthlyPurchases(){return foods.filter(f=>purchase(f.id).count>0);}
function spend(){return monthlyPurchases().reduce((sum,f)=>sum+purchase(f.id).count*(purchase(f.id).price??0),0);}
function shopping(){
  const plan=get(planKey());if(!plan)return '<h2>Shopping list</h2><div class="card"><p>Generate your list in Plan to start shopping.</p></div>';
  const items=foods.filter(f=>plan.lines[f.id]?.count || purchase(f.id).count);
  return `<h2>Shopping list</h2><div class="shopping-hero"><div class="stat-label">Known Basket Total</div><div class="stat">${money(spend())}</div><p>Check off bought items and enter the actual price per pack.</p></div>${[...new Set(items.map(f=>f.aisle))].map(aisle=>`<section class="aisle-card"><div class="aisle-header"><h3>${aisle}</h3><span class="aisle-count">${items.filter(f=>f.aisle===aisle).length} items</span></div><div class="grocery-grid">${items.filter(f=>f.aisle===aisle).map(f=>{
    const p=purchase(f.id),planned=plan.lines[f.id]?.count||0;
    return `<div class="grocery-card"><label class="check"><input type="checkbox" aria-label="Buy all ${f.name}" data-check="${f.id}" ${planned>0 && p.count>=planned?'checked':''}><div class="grocery-title">${foodName(f)}<small>${escapeHtml(planned)} planned · ${f.pack} ${f.unit}/pack</small></div></label><div class="actions">${input('Packs bought','bought-'+f.id,p.count,`type="number" min="0" max="9999" required data-buy="${f.id}"`)}${input('₹ per pack','price-'+f.id,p.price===null?'':p.price/100,`type="number" min="0" max="999999" step=".01" data-price="${f.id}"`)}</div></div>`;
  }).join('')}</div></section>`).join('')}`;
}
function review(){
  const plan=get(planKey()),items=monthlyPurchases(),missing=items.filter(f=>purchase(f.id).price===null);
  const stats=[['Original estimate',money(plan?.original||0)],['Actual spend with known prices',money(spend())],['Remaining budget'+(missing.length?' (provisional)':''),money(Math.round(monthlyBudget()*100)-spend())]];
  return `<h2>Trip review</h2><div class="grid">${stats.map(([l,v])=>`<div class="card stat-tile"><div class="stat-label">${l}</div><div class="stat">${v}</div></div>`).join('')}</div>${missing.length?`<p class="warn">Price missing for ${missing.map(f=>f.name).join(', ')}.</p>`:''}<h3>Purchased</h3><div class="card">${items.map(f=>`<div class="row"><div><strong>${f.name} · ${escapeHtml(purchase(f.id).count)} pack(s)</strong><small>${purchase(f.id).price===null?'Price missing':money(purchase(f.id).count*purchase(f.id).price)}</small></div></div>`).join('')||'<p>No purchases yet.</p>'}</div><h3>Still on the list</h3><div class="card">${foods.filter(f=>(plan?.lines[f.id]?.count||0)>purchase(f.id).count).map(f=>`<div class="row"><div><strong>${f.name}</strong></div><small>${plan.lines[f.id].count-purchase(f.id).count} pack(s) remaining</small></div>`).join('')||'<p>No outstanding packs.</p>'}</div><div style="margin-top:1.5rem"><button class="primary" data-tab="Shopping">Correct a purchase</button></div>`;
}
function reports(){
  const record=JSON.parse(localStorage.getItem(storageKey+'-report') || 'null');
  return `<h2>Optional report review</h2><p>Import a JSON extract on this device. Review each entry against its source text. The grocery plan works independently.</p><div class="card"><label class="check"><input id="consent" type="checkbox">Allow local storage of this report extract</label><label>Choose JSON extract <input id="reportFile" type="file" accept=".json,application/json" disabled></label><p id="reportError" role="alert"></p></div>${record?`<div class="card"><p>Report date · ${escapeHtml(record.date)}</p>${record.entries.map((x,i)=>`<div class="row"><div><strong>${escapeHtml(x.name)} · ${escapeHtml(x.value)} ${escapeHtml(x.unit)}</strong><small>Source: ${escapeHtml(x.source)}</small></div><button data-confirm="${i}" ${x.confirmed?'disabled':''}>${x.confirmed?'Confirmed':'Confirm entry'}</button></div>`).join('')}<button id="deleteReport">Delete extract</button></div>`:''}`;
}
document.addEventListener('change',async e=>{
  if(e.target.id==='consent')$('reportFile').disabled=!e.target.checked;
  if(e.target.id!=='reportFile' || !$('consent').checked)return;
  try{
    const file=e.target.files[0];
    if(!file || file.size>65536)throw Error();
    const r=JSON.parse(await file.text());
    if(!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||!Array.isArray(r.entries)||!r.entries.length||r.entries.length>100)throw Error();
    const entries=r.entries.map(x=>{
      if(!['name','value','unit','source'].every(k=>typeof x[k]==='string' && x[k].trim()))throw Error();
      if(x.name.length>100||x.value.length>100||x.unit.length>50||x.source.length>500)throw Error();
      return {name:x.name.trim(),value:x.value.trim(),unit:x.unit.trim(),source:x.source.trim(),confirmed:false};
    });
    localStorage.setItem(storageKey+'-report',JSON.stringify({date:r.date,entries}));render();
  }catch{$('reportError').textContent='Choose a JSON extract under 64 KB with date and entries in the README format.';}
});
document.addEventListener('click',e=>{
  const key=storageKey+'-report';
  if(e.target.id==='deleteReport'){localStorage.removeItem(key);render();}
  if(e.target.dataset.confirm!==undefined){
    const idx=Number(e.target.dataset.confirm);
    const r=JSON.parse(localStorage.getItem(key)||'null');
    if(r && Array.isArray(r.entries) && r.entries[idx]){
      r.entries[idx].confirmed=true;
      localStorage.setItem(key,JSON.stringify(r));render();
    }
  }
});
const tabs={Household:household,Pantry:pantry,Plan:plan,Shopping:shopping,Review:review,Reports:reports};
function render(){
  const nav=$('nav');
  if(nav)nav.innerHTML=Object.keys(tabs).map(t=>`<button data-tab="${t}" aria-current="${active===t}"><span class="tab-circle-icon">${tabIcons[t]||'•'}</span> ${t}</button>`).join('');
  const screen=$('screen');
  if(screen&&tabs[active])screen.innerHTML=tabs[active]();
  try{
    const bottomNav=document.querySelectorAll('.bottom-nav-item');
    if(bottomNav&&bottomNav.forEach){
      bottomNav.forEach(b=>{
        if(b.dataset&&b.dataset.tab){
          if(b.dataset.tab===active&&b.classList&&b.classList.add)b.classList.add('active');
          else if(b.classList&&b.classList.remove)b.classList.remove('active');
        }
      });
    }
  }catch(_){}
  status();
}
document.addEventListener('click',e=>{
  if(e.target.dataset&&e.target.dataset.tab){active=e.target.dataset.tab;render();}
  const bNav=e.target.closest?e.target.closest('.bottom-nav-item'):null;
  if(bNav&&bNav.dataset&&bNav.dataset.tab){active=bNav.dataset.tab;render();}
  if(e.target.id==='heroAddMemberBtn'){
    try{localStorage.removeItem(storageKey+'/personal-nutrition/selected');}catch(_){}
    active='Nutrition';render();
  }
  if(e.target.dataset&&e.target.dataset.editMember){
    const id=e.target.dataset.editMember;
    try{localStorage.setItem(storageKey+'/personal-nutrition/selected',id);}catch(_){}
    active='Nutrition';render();
  }
  if(e.target.dataset&&e.target.dataset.delMember){
    const id=e.target.dataset.delMember;
    try{
      const mems=JSON.parse(localStorage.getItem(storageKey+'-family-members')||'{}');
      delete mems[id];
      localStorage.setItem(storageKey+'-family-members',JSON.stringify(mems));
      localStorage.setItem(storageKey+'/personal-nutrition/people',JSON.stringify(mems));
    }catch(_){}
    render();
  }
  if(e.target.id==='generate')generate();
});
document.addEventListener('input',e=>{
  if(e.target.closest('#profileForm')){
    localStorage.setItem(storageKey+'-draft/'+month(),JSON.stringify({size:$('size').value,budget:$('budget').value,diet:$('diet').value,habit:$('habit').value,allergies:[...document.querySelectorAll('[name=allergy]:checked')].map(el=>el.value)}));
  }
});
document.addEventListener('submit',e=>{
  e.preventDefault();
  if(e.target.id==='profileForm'){localStorage.removeItem(storageKey+'-draft/'+month());write('budget/'+month(),+$('budget').value);write('profile',{size:+$('size').value,budget:+$('budget').value,diet:$('diet').value,habit:$('habit').value,allergies:[...document.querySelectorAll('[name=allergy]:checked')].map(el=>el.value)});active='Pantry';}
  if(e.target.dataset.stock){
    const id=e.target.dataset.stock,f=foods.find(f=>f.id===id),unit=$('unit-'+id).value,entered=+$('qty-'+id).value;
    const amount=Math.round(entered*(unit==='kg'||unit==='L'?1000:1));
    write('stock/'+id,{entered,unit,offset:(get('stock/'+id)?.offset||0)+amount-stock(f)});
  }
  render();
});
document.addEventListener('change',e=>{
  const el=e.target,d=el.dataset;
  if(!el.reportValidity())return;
  if(el.id==='month'){render();return;}
  if(d.plan){
    const p=structuredClone(get(planKey()));p.lines[d.plan].count=+el.value;p.lines[d.plan].edited=true;write(planKey(),p);
  }else if(d.buy||d.price||d.check){
    const id=d.buy||d.price||d.check,p={...purchase(id)};
    if(d.buy)p.count=+el.value;
    if(d.price)p.price=el.value===''?null:Math.round(+el.value*100);
    if(d.check)p.count=el.checked?get(planKey()).lines[id].count:0;
    write(purchaseKey(id),p);
  }else return;
  render();
});
window.addEventListener('online',sync);window.addEventListener('offline',status);
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js');
render();sync();setInterval(sync,15000);
