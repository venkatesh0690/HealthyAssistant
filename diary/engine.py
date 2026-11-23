import math
import re
from fractions import Fraction
from .catalog import ALIASES, BASE, COMBOS, REC, UNITS

def number(value, low=0, high=1e8):
    if isinstance(value,bool): raise ValueError('Expected a number')
    value=float(value)
    if not math.isfinite(value) or not low<=value<=high: raise ValueError(f'Enter a number from {low} to {high}')
    return value

def scale(values,grams):
    factor=number(grams)/100
    return {k:v*factor for k,v in values.items() if v is not None}

def combine(items):
    """Only complete nutrient totals are used for goals."""
    if not items: return {}
    return {k:sum(item[k] for item in items) for k in UNITS if all(k in item for item in items)}

def cook(parts, profiles, cooked_g, retention=None):
    total=[]
    for f,grams in parts.items():
        if number(grams)==0: continue
        item=scale(profiles[f],grams)
        for k,rate in (retention or {}).get(f,{}).items():
            if k in item: item[k]*=number(rate,0,1)
        total.append(item)
    return scale(combine(total),10000/number(cooked_g,.001))

def split_pot(values, yield_g, portions):
    yield_g=number(yield_g,.001)
    portions=[number(g) for g in portions]
    if sum(portions)>yield_g+1e-8: raise ValueError('Portions exceed measured cooked yield')
    return [scale(values,g) for g in portions]

def targets(p):
    sex=p['sex']
    if sex not in ('Female','Male') or p.get('eligible') is not True: raise ValueError('Confirm eligible adult profile')
    age=number(p['age'],19,100)
    kg=number(p['kg'],30,300)
    cm=number(p['cm'],100,250)
    act=['sedentary','moderate','heavy'].index(p['activity'])
    male=sex=='Male'
    bmr=10*kg+6.25*cm-5*age+(5 if male else -161)
    tdee=round(bmr*[1.2,1.55,1.725][act])
    ref=([2110,2710,3470] if male else [1660,2130,2720])[act]
    if p.get('mode','equation') not in ['equation','reference','manual']: raise ValueError('Unknown energy mode')
    baseline={'equation':tdee,'reference':ref,'manual':p.get('kcal')}.get(p.get('mode','equation'))
    gap=number(p.get('deficit',0),0,500)
    energy=number(baseline,1)-gap
    if energy<1500 or energy>5000 or (gap and kg/(cm/100)**2<18.5): raise ValueError('Energy goal outside supported planning range')
    conds = p.get('conditions') or []
    has_bp = 'bp' in conds or p.get('has_bp') is True or p.get('bp') is True
    has_sugar = 'sugar' in conds or p.get('has_sugar') is True or p.get('sugar') is True
    has_cholesterol = 'cholesterol' in conds or p.get('has_cholesterol') is True or p.get('cholesterol') is True
    has_hemoglobin = 'hemoglobin' in conds or p.get('has_hemoglobin') is True or p.get('hemoglobin') is True
    has_weight_loss = 'weight_loss' in conds or p.get('weight_loss') is True

    prot = 1.1 * kg if has_weight_loss else .83 * kg
    carb = energy * .45 / 4 if (has_sugar or has_weight_loss) else energy * .5 / 4
    fat = energy * .20 / 9 if has_cholesterol else energy * .25 / 9
    fib = max(38, energy * 14 / 1000) if has_sugar else (max(35, energy * 14 / 1000) if has_cholesterol else (max(32, energy * 14 / 1000) if has_weight_loss else energy * 14 / 1000))
    sod = 1500 if has_bp else 2000
    pot = 4000 if has_bp else 3510
    mag = max(420, 440 if male else 370) if has_bp else (440 if male else 370)
    iron = 29 if has_hemoglobin else (19 if male else 29)
    vit_c = 100 if has_hemoglobin else (80 if male else 65)
    sugar = 15 if has_sugar else energy * .1 / 4

    goals=dict(kcal=energy,protein=prot,carbs=carb,fat=fat,fiber=fib,
calcium=1000,magnesium=mag,iron=iron,zinc=17 if male else 13,folate=300 if male else 220,vitamin_a=1000 if male else 840,vitamin_c=vit_c,vitamin_d=15,b12=2.2,potassium=pot,sodium=sod,added_sugar=sugar)
    return dict(bmr=bmr,tdee=tdee,reference_kcal=ref,bmi=kg/(cm/100)**2,goals=goals,ceilings=['sodium','added_sugar'],stay_days=p.get('stay_days', 30))

def parse(text, profiles, imported_aliases=None,calibrations=None):
    result=[]
    units='small katori|medium katori|large katori|medium bowl|tablespoon|teaspoon|katori|bowl|ladle|karchi|cup|glass|tumbler|handful|fistful|slice|piece|tbsp|tsp|grams|gram|g'
    for phrase in re.split(r'\s*(?:,|;|\band\b|\baur\b)\s*',text.lower().strip()):
        if not phrase: continue
        if phrase in COMBOS:
            result.extend(dict(food=f,grams=g,assumption='Editable thali component') for f,g in COMBOS[phrase]); continue
        phrase=re.sub(r'^(ek|oka|one)\b','1',phrase)
        m=re.fullmatch(r'(?:(\d+/\d+|\d+(?:\.\d+)?)\s*)?(?:('+units+r')s?\b\s*(?:of )?)?\s*(.+)',phrase)
        if not m: result.append(dict(text=phrase,grams=None)); continue
        qty,unit,name=m.groups()
        vague=re.match(r'^(thoda|konchem|some)\s+',name)
        if vague: name=name[vague.end():]
        food=(imported_aliases or {}).get(name,ALIASES.get(name,name))
        if food not in profiles: result.append(dict(text=phrase,grams=None)); continue
        grams=(calibrations or {}).get((food,unit or 'piece'),measure(food,unit or 'piece')) if not vague else None
        result.append(dict(food=food,grams=None if grams is None else grams*number(float(Fraction(qty or '1'))),assumption='Weigh or enter grams' if grams is None else 'Estimated household measure' if unit not in ('g','grams','gram') else 'Entered grams'))
    return result

def measure(food,unit):
    if unit in ('g','gram','grams'): return 1
    if unit=='piece': return REC[food][2] if food in REC else {'almond':1.2,'egg':50,'guava':100}.get(food)
    if unit=='slice': return {'paneer':25,'guava':15,'tomato':20}.get(food)
    if unit in ('fistful','handful'): return {'steamed rice':75,'almond':28,'peanut':28,'roasted chana':30}.get(food)
    volume={'small katori':100,'medium katori':150,'large katori':200,'katori':150,'bowl':150,'medium bowl':150,'cup':240,'tumbler':200,'glass':200,'ladle':60,'karchi':60,'tablespoon':15,'tbsp':15,'teaspoon':5,'tsp':5}.get(unit)
    density={'steamed rice':.66,'oil':.92,'ghee':.91,'milk':1.03,'sugar':.84,'salt':1.2,'atta':.53,'rice':.8,'oats':.34,'spinach':.13,'curd':1.02,'peanut chutney':1,'mango pickle':1.05}.get(food)
    if density is None and food in REC: density=1 if food in ('chai','filter coffee','buttermilk','sambar','rasam','pappu','dal tadka','kadhi','raita','ragi ambali') else .8
    return volume*density if volume and density else None

def breakdown(n,gi=None):
    available=n.get('available_carbs')
    if available is None and 'carbs' in n and 'fiber' in n: available=max(0,n['carbs']-n['fiber'])
    return dict(net_carbs=available,added_sugar_energy_pct=400*n['added_sugar']/n['kcal'] if n.get('kcal') and 'added_sugar' in n else None,estimated_gl=available*number(gi,0,100)/100 if available is not None and gi is not None else None)

def label(text,basis_g):
    """Single confirmed numeric column. Reject ambiguous multi-column panels."""
    aliases={'energy':'kcal','carbohydrate':'carbs','carbohydrates':'carbs','total fat':'fat','dietary fibre':'fiber','dietary fiber':'fiber','total sugars':'sugar','added sugars':'added_sugar','vitamin b12':'b12','saturated fat':'saturated'}
    out={}
    for line in text.lower().splitlines():
        m=re.fullmatch(r'\s*([a-z_ ]+?)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(kcal|kj|mg|mcg|[µμ]g|g)\s*',line)
        if not m:
            if re.search(r'\d.*(?:kcal|mg|g).*\d',line): raise ValueError('Select one amount column and remove percentages')
            continue
        name,val,unit=m.groups()
        k=aliases.get(name,name.replace(' ','_'))
        if k in UNITS:
            if k in out: raise ValueError('Choose one label column')
            out[k]=convert(val,unit,UNITS[k])*100/number(basis_g,.001)
    if not out: raise ValueError('Confirm one line per nutrient, e.g. Protein 6 g')
    return out

def convert(value,unit,target):
    unit=unit.lower().replace('µ','mc').replace('μ','mc').replace('ug','mcg')
    if unit==target: return number(value)
    if (unit,target)==('kj','kcal'): return number(value)/4.184
    factors={'g':1,'mg':.001,'mcg':.000001}
    if unit not in factors or target not in factors: raise ValueError('Incompatible units')
    return number(value)*factors[unit]/factors[target]

def impute(label_values,generic):
    result=dict(label_values)
    estimated=[]
    for k in ('fiber','calcium','magnesium','iron'):
        if k not in result and k in generic: result[k]=generic[k]; estimated.append(k)
    return result,estimated

# USDA Release 6 codes 3005, 3006 and 0541. Apply only to the named group and preparation.
RETENTION={
    'greens boiled drained':dict(calcium=.95,iron=.95,magnesium=.95,potassium=.85,vitamin_c=.55,folate=.60),
    'greens broth eaten':dict(calcium=1,iron=1,magnesium=1,potassium=1,vitamin_c=.70,folate=.75),
    'legumes long boiled drained':dict(calcium=.85,iron=.75,magnesium=.70,potassium=.65,vitamin_c=.65,folate=.30)
}
RETENTION.update({
    'roots steamed':dict(calcium=1,iron=1,magnesium=1,potassium=1,vitamin_c=.75,folate=.8),
    'beef roasted':dict(calcium=.90,iron=1,magnesium=.85,potassium=.80,vitamin_c=.80,folate=.95)
})
