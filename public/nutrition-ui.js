'use strict';
(() => {
  const N=Nutrition, prefix=storageKey+'/personal-nutrition/';
  const read=(key,fallback)=>JSON.parse(localStorage.getItem(prefix+key)||'null')??fallback;
  const put=(key,value)=>localStorage.setItem(prefix+key,JSON.stringify(value));
  const getPeople=()=>read('people',null)||JSON.parse(localStorage.getItem(storageKey+'-family-members')||'null')||{};
  let people=getPeople(), person=read('selected','')||Object.keys(people)[0]||'', period='Day';
  const now=new Date();
  let day=new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,10);
  const fmt=n=>n.toLocaleString('en-IN',{maximumFractionDigits:1});
  const empty={name:'',age:'',kg:'',cm:'',sex:'Female',activity:1.2,mode:'Estimate maintenance',deficit:0,kcal:'',excluded:[],eligible:false};
  function excluded(p){
    const home=profile(),skip=new Set(p.excluded);
    if(home.diet==='Vegan'||home.allergies.includes('milk'))skip.add('01116');
    if(home.allergies.includes('wheat'))skip.add('08120');
    return [...skip];
  }
  const isVegetarian=()=>profile().diet!=='Omnivore';
  function setup(p){
    const field=(name,label,value,min,max,step=1,required=true)=>input(label,name,value,`name="${name}" type="number" min="${min}" max="${max}" step="${step}" ${required?'required':''}`);
    const conds = p.conditions || [];
    const conditionList = [
      { id: 'weight_loss', label: '📉 Weight Loss (Deficit & High Protein)' },
      { id: 'bp', label: '🩺 Blood Pressure (DASH Low Sodium ≤1500mg, High Potassium)' },
      { id: 'sugar', label: '🩸 Sugar / Diabetes (Low Added Sugar, Fiber ≥38g)' },
      { id: 'cholesterol', label: '🫀 Cholesterol / Heart Health (Low Sat Fat, Fiber ≥35g)' },
      { id: 'hemoglobin', label: '🩸 Hemoglobin / Anemia (Elevated Iron ≥29mg & Vit-C)' }
    ];
    return `<details class="card nutrition-setup" ${person?'':'open'}><summary>${person?'Edit personal targets for ' + escapeHtml(p.name):'Set up a family member'}</summary><form id="nutriSetup"><div class="grid">
      ${input('Name or nickname','nName',p.name,'maxlength="40" required')}
      ${field('nAge','Age (years)',p.age,19,100)}
      ${choice('Gender / Sex','nSex',['Female','Male'],p.sex)}
      ${field('nKg','Weight (kg)',p.kg,30,300,.1)}
      ${field('nCm','Height (cm)',p.cm,100,250,.1)}
      <label>Usual activity<select id="nActivity">${[[1.2,'Sedentary'],[1.375,'Lightly active'],[1.55,'Moderately active'],[1.725,'Very active']].map(([v,l])=>`<option value="${v}" ${v===p.activity?'selected':''}>${l}</option>`).join('')}</select></label>
      ${field('nStayDays','Days staying this month (1–31)',p.stayDays||30,1,31,1,true)}
      ${choice('Calorie calculation','nMode',['Estimate maintenance','My maintenance calories','My final calorie target'],p.mode)}
      ${field('nKcal','My calories (kcal/day)',p.kcal,1500,5500,1,false)}
      ${choice('Planned daily deficit (kcal)','nDeficit',['0','100','200','250','300','400','500'],String(p.deficit))}
    </div>
    <fieldset><legend>🩺 Health conditions & clinical target adjustments</legend>
      <div class="condition-picker">${conditionList.map(c=>`<label class="condition-chip"><input type="checkbox" name="nCondition" value="${c.id}" ${conds.includes(c.id)?'checked':''}>${c.label}</label>`).join('')}</div>
      <small>Selecting health conditions automatically customizes daily calorie deficit, protein, glycemic fiber, sodium ceiling, potassium and iron requirements.</small>
    </fieldset>
    <fieldset><legend>Foods to exclude for this person</legend><div class="foodchecks">${N.foods.map(f=>`<label class="check"><input type="checkbox" name="nExclude" value="${f.id}" ${p.excluded.includes(f.id)?'checked':''}>${f.name}</label>`).join('')}</div></fieldset>
    <label class="check"><input type="checkbox" id="nEligible" required ${p.eligible?'checked':''}>Adult, neither pregnant nor breastfeeding, with no eating disorder or prescribed therapeutic diet.</label>
    <p><small>Personal profiles and stay duration stay on this device. Household diet and allergen filters also apply.</small></p>
    <button class="primary btn-dark-pill" style="width:100%; margin-top:0.85rem;">Save & Update Requirements</button><p id="nError" role="alert"></p></form></details>`;
  }
  function modeFields(){
    if(!$('nMode'))return;
    $('nKcal').disabled=$('nMode').value==='Estimate maintenance';
    $('nKcal').required=!$('nKcal').disabled;
    $('nDeficit').disabled=$('nMode').value==='My final calorie target';
  }
  function screen(){
    people=getPeople();
    person=read('selected','')||person||Object.keys(people)[0]||'';
    const p=people[person]||empty;
    const selector=`<h2>Personal nutrition</h2><label>Person<select id="nPerson"><option value="">Add a person</option>${Object.entries(people).map(([id,item])=>`<option value="${id}" ${person===id?'selected':''}>${escapeHtml(item.name)}</option>`).join('')}</select></label>`;
    if(!people[person])return selector+setup(p);
    const t=N.targets({...p,vegetarian:isVegetarian()}),menu=N.suggest(t,excluded(p));
    const days=N.dates(day,period),logs=read('log/'+person,{}),daily=N.totals(menu);
    const recorded=days.filter(d=>Object.hasOwn(logs,d));
    const actual=recorded.reduce((a,d)=>a.map((v,i)=>v+N.totals(logs[d])[i]),N.metrics.map(()=>0));
    const discrepancy=t.energy-daily[0];
    const rows=N.metrics.map(([label,unit],i)=>{
      const scale=days.length,goal=t.goals[i]*scale, planned=daily[i]*scale;
      return `<tr><th scope="row">${label} (${unit})</th><td>${fmt(goal)}</td><td>${fmt(planned)}</td><td>${fmt(Math.max(0,goal-planned))}</td><td>${recorded.length?fmt(actual[i]):'—'}</td><td>${recorded.length?fmt(Math.max(0,goal-actual[i])):'—'}</td></tr>`;
    }).join('');
    const foods=N.foods.filter(f=>menu[f.id]);
    const log=logs[day]||{};
    const conds=p.conditions||[];
    const conditionLabels={
      weight_loss:'📉 Weight Loss',
      bp:'🩺 Blood Pressure (DASH Low Sodium ≤1500mg, Potassium ≥3800mg)',
      sugar:'🩸 Sugar / Diabetes (Low Added Sugar ≤15g, High Fiber ≥38g)',
      cholesterol:'🫀 Cholesterol / Heart Health (Low Sat Fat <7%, Fiber ≥35g)',
      hemoglobin:'🩸 Hemoglobin / Anemia (Elevated Iron ≥29mg & Vit-C)'
    };
    const activeConditionBadges=conds.map(c=>`<span class="condition-badge ${c}">${conditionLabels[c]||c}</span>`).join('');
    const clinicalSummary=`
      <div class="clinical-summary-box">
        <div class="clinical-summary-header">
          <h3>🩺 Estimated Daily Requirements for ${escapeHtml(p.name)}</h3>
          <span class="stay-pill">🗓️ Staying ${p.stayDays||30} days this month</span>
        </div>
        ${conds.length?`<div class="condition-tags" style="margin-bottom:0.85rem;">${activeConditionBadges}</div>`:'<p style="font-size:0.85rem; color:var(--text-muted); margin-bottom:0.85rem;">Standard adult reference goals. Select health conditions in profile to customize.</p>'}
        <div class="clinical-metrics-grid">
          <div class="clinical-metric-tile">
            <div class="tile-label">Energy Target</div>
            <div class="tile-value" style="color:var(--cyan-text);">${fmt(t.energy)} <span style="font-size:0.75rem">kcal</span></div>
            <div class="tile-sub">Baseline ${fmt(t.baseline)} · ${p.deficit>0?'-'+fmt(p.deficit)+' def':'No def'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Protein</div>
            <div class="tile-value">${fmt(t.goals[1])} <span style="font-size:0.75rem">g</span></div>
            <div class="tile-sub">${(t.goals[1]/p.kg).toFixed(1)} g/kg ${conds.includes('weight_loss')?'· Boosted':''}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Carbs</div>
            <div class="tile-value">${fmt(t.goals[2])} <span style="font-size:0.75rem">g</span></div>
            <div class="tile-sub">${conds.includes('sugar')?'Low-glycemic':'Complex carbs'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Healthy Fat</div>
            <div class="tile-value">${fmt(t.goals[3])} <span style="font-size:0.75rem">g</span></div>
            <div class="tile-sub">${conds.includes('cholesterol')?'<7% sat fat':'MUFA/PUFA'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Total Fiber</div>
            <div class="tile-value" style="color:var(--mint-text);">${fmt(t.goals[4])} <span style="font-size:0.75rem">g</span></div>
            <div class="tile-sub">${conds.includes('sugar')||conds.includes('cholesterol')?'High fiber target':'Daily ref'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Sodium Limit</div>
            <div class="tile-value" style="color:#b91c1c;">${conds.includes('bp')?'≤ 1,500':'≤ 2,000'} <span style="font-size:0.75rem">mg</span></div>
            <div class="tile-sub">${conds.includes('bp')?'DASH strict limit':'Daily limit'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Potassium</div>
            <div class="tile-value">${fmt(t.goals[8])} <span style="font-size:0.75rem">mg</span></div>
            <div class="tile-sub">${conds.includes('bp')?'BP Support target':'Daily ref'}</div>
          </div>
          <div class="clinical-metric-tile">
            <div class="tile-label">Iron</div>
            <div class="tile-value" style="color:#9d174d;">${fmt(t.goals[7])} <span style="font-size:0.75rem">mg</span></div>
            <div class="tile-sub">${conds.includes('hemoglobin')?'Anemia target':'Daily ref'}</div>
          </div>
        </div>
      </div>
    `;
    return selector+setup(p)+clinicalSummary+`<div class="card"><div class="grid"><div>BMI<div class="stat">${fmt(t.bmi)}</div></div><div>${p.mode==='My maintenance calories'?'Entered':'Estimated'} maintenance<div class="stat">${fmt(t.baseline)} kcal</div></div><div>Daily calorie target<div class="stat">${fmt(t.energy)} kcal</div></div></div><p>Planned difference from maintenance · ${fmt(Math.abs(t.gap))} kcal/day ${t.gap<0?'above':'below'}. Actual energy needs can differ.</p></div>
      <div class="actions">${input('Date','nDay',day,'type="date" required')}${choice('View','nPeriod',['Day','Week','Month'],period)}</div>
      <h3>Food portions for ${escapeHtml(p.name)}</h3><p>${days[0]} through ${days.at(-1)} · ${days.length} day(s). Week and month amounts repeat this day’s suggested portions. Weigh foods in the preparation state shown.</p>
      <div class="card scroll"><table><thead><tr><th>Food</th><th>Per day</th><th>Selected period</th><th>Remaining from selected day’s portion</th></tr></thead><tbody>${foods.map(f=>`<tr><th scope="row">${f.name}</th><td>${fmt(menu[f.id])} g</td><td>${fmt(menu[f.id]*days.length)} g</td><td>${Object.hasOwn(logs,day)?fmt(Math.max(0,menu[f.id]-(log[f.id]||0)))+' g':'—'}</td></tr>`).join('')}</tbody></table></div>
      ${Math.abs(discrepancy)>50?`<p class="warn">The suggested foods leave a ${fmt(Math.abs(discrepancy))} kcal daily ${discrepancy>0?'shortfall':'excess'}. Review the portions and available foods.</p>`:''}
      <h3>Nutrient coverage</h3><p>Logged on ${recorded.length} of ${days.length} days. Unlogged days are unknown. Targets use the current profile.</p>
      <div class="card scroll"><table><thead><tr><th>Nutrient</th><th>Target</th><th>Suggested</th><th>Still needed in plan</th><th>Logged</th><th>Target minus logged</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p><small>Carbohydrate and fat goals show the lower end of their adult reference ranges. Protein, fiber and mineral goals use US/Canadian adult references. All nutrition values are estimates. Other nutrients, including B12 and vitamin D, are outside this catalog.</small></p>
      <details class="card"><summary>Log food eaten on ${day}</summary><form id="nLog"><p>Enter the grams you ate for the whole day. Saving replaces this date’s entry.</p><div class="grid">${N.foods.map(f=>input(f.name+' (g)','ate-'+f.id,log[f.id]??'', 'type="number" min="0" max="5000" step=".1"')).join('')}</div><p><button type="button" id="nCopy">Fill from suggested portions</button> <button class="primary btn-dark-pill" style="width:auto;">Save food eaten</button></p></form></details>`;
  }
  tabs.Nutrition=screen;
  render();
  document.addEventListener('click',e=>{
    if(e.target.dataset.tab==='Nutrition')modeFields();
    if(e.target.id==='nCopy'){
      const p=people[person],menu=N.suggest(N.targets({...p,vegetarian:isVegetarian()}),excluded(p));
      for(const f of N.foods)$('ate-'+f.id).value=menu[f.id]??'';
    }
  });
  document.addEventListener('change',e=>{
    if(e.target.id==='nMode'){modeFields();return;}
    if(e.target.id==='nPerson'){person=e.target.value;put('selected',person);}
    else if(e.target.id==='nDay'&&e.target.value)day=e.target.value;
    else if(e.target.id==='nPeriod')period=e.target.value;
    else return;
    render();modeFields();
  });
  // Capture before the grocery form handler repaints the screen.
  document.addEventListener('submit',e=>{
    if(!['nutriSetup','nLog'].includes(e.target.id))return;
    e.preventDefault();e.stopImmediatePropagation();
    if(e.target.id==='nutriSetup'){
      const conds=[...document.querySelectorAll('[name=nCondition]:checked')].map(x=>x.value);
      const stayDays=Math.max(1,Math.min(31,+$('nStayDays')?.value||30));
      const p={name:$('nName').value.trim(),age:+$('nAge').value,kg:+$('nKg').value,cm:+$('nCm').value,sex:$('nSex').value,activity:+$('nActivity').value,
        stayDays,conditions:conds,
        mode:$('nMode').value,kcal:+$('nKcal').value,deficit:+$('nDeficit').value,eligible:$('nEligible').checked,
        excluded:[...document.querySelectorAll('[name=nExclude]:checked')].map(x=>x.value)};
      try{if(!p.name)throw Error('Enter a name or nickname.');N.targets({...p,vegetarian:isVegetarian()});}
      catch(error){$('nError').textContent=error.message;return;}
      person=person||crypto.randomUUID();people[person]=p;put('people',people);put('selected',person);
      localStorage.setItem(storageKey+'-family-members',JSON.stringify(people));
    }else{
      const logs=read('log/'+person,{}),grams={};
      for(const f of N.foods){const value=$('ate-'+f.id).value;if(value!=='')grams[f.id]=Number(value);}
      if(Object.keys(grams).length)logs[day]=grams;else delete logs[day];
      put('log/'+person,logs);
    }
    render();modeFields();
  },true);
})();
