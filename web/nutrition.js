'use strict';
const Nutrition = (() => {
  // Rounded generic USDA Standard Reference values per 100 g edible portion, in metric order below.
  const metrics = [
    ['Energy','kcal'],['Protein','g'],['Carbohydrate','g'],['Fat','g'],['Fiber','g'],
    ['Magnesium','mg'],['Calcium','mg'],['Iron','mg'],['Potassium','mg']
  ];
  // NDB code, food as weighed, starting portion, largest suggested daily portion, nutrient vector.
  const foods = [
    ['20445','White rice, cooked (unenriched)',150,350,[130,2.69,28.17,.28,.4,12,10,.2,35]],
    ['16070','Lentils, boiled',120,280,[116,9.02,20.13,.38,7.9,36,19,3.33,369]],
    ['11458','Spinach, boiled and drained',75,150,[23,2.97,3.75,.26,2.4,87,136,3.57,466]],
    ['11125','Carrots, boiled and drained',75,200,[35,.76,8.22,.18,3,10,30,.34,235]],
    ['11091','Broccoli, boiled and drained',75,200,[35,2.38,7.18,.41,3.3,21,40,.67,293]],
    ['16057','Chickpeas, boiled',75,200,[164,8.86,27.42,2.59,7.6,48,49,2.89,291]],
    ['01116','Plain whole-milk yogurt',150,350,[61,3.47,4.66,3.25,0,12,121,.05,155]],
    ['09040','Banana, peeled',100,200,[89,1.09,22.84,.33,2.6,27,5,.26,358]],
    ['12061','Almonds, raw',15,45,[579,21.15,21.55,49.93,12.5,270,269,3.71,733]],
    ['08120','Rolled oats, dry',40,100,[379,13.15,67.7,6.52,10.1,138,52,4.25,362]],
    ['04060','Sunflower oil',10,30,[884,0,0,100,0,0,0,.03,0]]
  ].map(([id,name,start,max,n])=>({id,name,start,max,n}));
  function targets(p){
    const male=p.sex==='Male', bmi=p.kg/(p.cm/100)**2;
    if (![p.age,p.kg,p.cm,p.activity].every(Number.isFinite)||p.age<19||p.age>100||p.cm<100||p.cm>250||p.kg<30||p.kg>300||!p.eligible)throw Error('Use this planner for eligible adults aged 19–100. For individual clinical needs, use a clinician-guided plan.');
    const rest=10*p.kg+6.25*p.cm-5*p.age+(male?5:-161);
    const maintenance=Math.round(rest*p.activity);
    const baseline=p.mode==='My maintenance calories'?p.kcal:maintenance;
    const energy=p.mode==='My final calorie target'?p.kcal:baseline-p.deficit;
    const gap=p.mode==='My final calorie target'?maintenance-energy:p.deficit;
    if(!Number.isFinite(energy)||!Number.isFinite(gap)||energy<1500||energy>5000||gap>500||(gap>0 && bmi<18.5))
      throw Error('This planner supports 1,500–5,000 kcal/day and deficits up to 500 kcal/day. A deficit is unavailable at BMI below 18.5. Check the inputs or ask a dietitian for an individual target.');
    const conds = p.conditions || [];
    const hasBP = conds.includes('bp') || p.has_bp === true;
    const hasSugar = conds.includes('sugar') || p.has_sugar === true;
    const hasCholesterol = conds.includes('cholesterol') || p.has_cholesterol === true;
    const hasHemoglobin = conds.includes('hemoglobin') || p.has_hemoglobin === true;
    const hasWeightLoss = conds.includes('weight_loss') || p.weight_loss === true;

    let protGoal = .8 * p.kg;
    if (hasWeightLoss) protGoal = Math.max(protGoal, 1.1 * p.kg);

    let carbGoal = (hasSugar || hasWeightLoss) ? energy * .40 / 4 : energy * .45 / 4;
    let fatGoal = hasCholesterol ? Math.min(energy * .18 / 9, energy * .20 / 9) : energy * .20 / 9;

    let fiberGoal = male ? (p.age > 50 ? 30 : 38) : (p.age > 50 ? 21 : 25);
    if (hasSugar) fiberGoal = Math.max(fiberGoal, 38);
    if (hasCholesterol) fiberGoal = Math.max(fiberGoal, 35);
    if (hasWeightLoss) fiberGoal = Math.max(fiberGoal, 32);

    let magGoal = male ? (p.age > 30 ? 420 : 400) : (p.age > 30 ? 320 : 310);
    if (hasBP) magGoal = Math.max(magGoal, 420);

    let calGoal = p.age > 70 || (!male && p.age > 50) ? 1200 : 1000;
    if (hasBP) calGoal = Math.max(calGoal, 1200);

    let ironGoal = (!male && p.age <= 50 ? 18 : 8) * (p.vegetarian ? 1.8 : 1);
    if (hasHemoglobin) ironGoal = Math.max(ironGoal, 29);

    let potGoal = male ? 3400 : 2600;
    if (hasBP) potGoal = Math.max(potGoal, 3800);

    return {
      bmi, maintenance, baseline, gap, energy,
      stayDays: p.stayDays || 30,
      conditions: conds,
      goals: [energy, protGoal, carbGoal, fatGoal, fiberGoal, magGoal, calGoal, ironGoal, potGoal]
    };
  }
  function totals(portions){
    return metrics.map((_,i)=>foods.reduce((s,f)=>s+(portions[f.id]||0)*f.n[i]/100,0));
  }
  function suggest(t,excluded){
    const allowed=foods.filter(f=>!excluded.includes(f.id));
    const grams=Object.fromEntries(allowed.map(f=>[f.id,f.start]));
    const weight=[0,2,.5,.75,1.5,1.5,1,1,1];
    for(let step=0;step<500;step++){
      const sum=totals(grams);
      let best=null,bestScore=-1;
      for(const f of allowed){
        const add=f.id==='04060'?2:f.id==='12061'?5:10, kcal=add*f.n[0]/100;
        if(grams[f.id]+add>f.max||sum[0]+kcal>t.energy)continue;
        const benefit=t.goals.reduce((score,goal,i)=>score+weight[i]*Math.min(Math.max(0,goal-sum[i]),add*f.n[i]/100)/goal,0);
        // As fiber rises above the daily reference, favor lower-fiber portions.
        const extraFiber=Math.max(0,sum[4]+add*f.n[4]/100-Math.max(38,t.goals[4]*1.2))-Math.max(0,sum[4]-Math.max(38,t.goals[4]*1.2));
        const score=(benefit-extraFiber/t.goals[4])/kcal+0.000001*(1-grams[f.id]/f.max);
        if(score>bestScore){bestScore=score;best=[f.id,add];}
      }
      if(!best)break;
      grams[best[0]]+=best[1];
    }
    return grams;
  }
  function dates(day,period){
    const d=new Date(day+'T12:00:00Z');
    if(period==='Week')d.setUTCDate(d.getUTCDate()-(d.getUTCDay()+6)%7);
    if(period==='Month')d.setUTCDate(1);
    const n=period==='Day'?1:period==='Week'?7:new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate();
    return Array.from({length:n},()=>{const key=d.toISOString().slice(0,10);d.setUTCDate(d.getUTCDate()+1);return key;});
  }
  return {metrics,foods,targets,totals,suggest,dates};
})();
