import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const N=runInNewContext(readFileSync('web/nutrition.js','utf8')+';Nutrition');
const p={age:35,kg:70,cm:170,sex:'Female',activity:1.55,eligible:true,mode:'Estimate maintenance',deficit:250,vegetarian:true};
const t=N.targets(p);
assert.equal(t.maintenance,2211);
assert.equal(t.energy,1961);
assert.equal(t.goals[1],56);
assert.equal(t.goals[5],320);
assert.equal(t.bmi.toFixed(1),'24.2');
const manual=N.targets({...p,mode:'My maintenance calories',kcal:2100});
assert.equal(manual.energy,1850);
assert.equal(N.targets({...p,mode:'My final calorie target',kcal:1900}).energy,1900);
for(const change of [{kg:45},{age:17},{eligible:false},{deficit:750}])assert.throws(()=>N.targets({...p,...change}));
assert.equal(N.dates('2028-02-23','Month').length,29);
assert.equal(N.dates('2026-11-23','Month').length,30);
assert.equal(N.dates('2027-01-01','Week')[0],'2026-12-28');
const grams=N.suggest(t,[]),all=N.totals(grams);
assert.ok(all[0]<=t.energy && all[0]>t.energy-50);
assert.ok(all[1]>=t.goals[1]&&all[4]>=t.goals[4]&&all[5]>=t.goals[5]);
assert.ok(!('01116' in N.suggest(t,['01116'])));
assert.deepEqual(Object.keys(N.suggest(t,N.foods.map(f=>f.id))),[]);
assert.equal(N.totals({'20445':200})[0],260);

// Clinical health conditions & stay duration tests
const clinicalPerson = {
  age: 45, kg: 70, cm: 170, sex: 'Male', activity: 1.55, eligible: true,
  mode: 'Estimate maintenance', deficit: 300, stayDays: 18,
  conditions: ['weight_loss', 'bp', 'sugar', 'cholesterol', 'hemoglobin']
};
const ct = N.targets(clinicalPerson);
assert.equal(ct.stayDays, 18);
assert.equal(ct.goals[1], 77); // 1.1 * 70 for weight loss
assert.ok(ct.goals[4] >= 38); // Fiber for sugar/diabetes
assert.ok(ct.goals[5] >= 420); // Magnesium for BP
assert.ok(ct.goals[6] >= 1200); // Calcium for BP
assert.ok(ct.goals[7] >= 29); // Iron for hemoglobin/anemia
assert.ok(ct.goals[8] >= 3800); // Potassium for BP

console.log('Synthetic profile:',JSON.stringify({target:t.energy,grams,totals:all.map(v=>Number(v.toFixed(1)))}));
console.log('Clinical conditions & stay duration tests passed!');
